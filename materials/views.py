from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Prefetch
from django.shortcuts import get_object_or_404
from django.utils.functional import cached_property
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import (
    ListCreateAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView
from stripe import StripeError

from .models import Course, CourseSubscription, Lesson
from .paginators import MaterialPagination
from .serializers import (
    CourseCheckoutResponseSerializer,
    CourseSerializer,
    CourseSubscriptionResponseSerializer,
    CourseSubscriptionSerializer,
    LessonSerializer,
)
from .stripe_checkout import create_checkout_url


class MaterialPermission(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.method not in ("POST", "DELETE") or not view.is_moderator
        )


class OwnedMaterialMixin:
    permission_classes = [MaterialPermission]

    @cached_property
    def is_moderator(self):
        return self.request.user.groups.filter(name="Модераторы").exists()

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.is_moderator:
            return queryset
        return queryset.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


@extend_schema_view(
    list=extend_schema(description="Список своих курсов. Модератор видит все курсы."),
    retrieve=extend_schema(description="Курс и статус подписки текущего пользователя."),
    create=extend_schema(description="Создать свой курс. В описании разрешены ссылки только на YouTube. Модератору запрещено."),
    update=extend_schema(description="Обновить свой курс. Модератор может обновлять любой курс."),
    partial_update=extend_schema(description="Частично обновить свой курс. Модератор может обновлять любой курс."),
    destroy=extend_schema(description="Удалить свой курс без чужих уроков. Модератору запрещено."),
)
class CourseViewSet(OwnedMaterialMixin, viewsets.ModelViewSet):
    queryset = Course.objects.order_by("pk")
    serializer_class = CourseSerializer
    pagination_class = MaterialPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        lessons = Lesson.objects.order_by("pk")
        if not self.is_moderator:
            lessons = lessons.filter(owner=self.request.user)
        subscription = CourseSubscription.objects.filter(
            course_id=OuterRef("pk"), user=self.request.user,
        )
        return (
            super().get_queryset()
            .annotate(has_subscription=Exists(subscription))
            .prefetch_related(Prefetch("lessons", queryset=lessons))
        )

    def perform_destroy(self, instance):
        if Lesson.objects.filter(course=instance).exclude(owner=self.request.user).exists():
            raise PermissionDenied("В курсе есть уроки, которые вам не принадлежат.")
        super().perform_destroy(instance)


@extend_schema_view(
    get=extend_schema(description="Список своих уроков с пагинацией. Модератор видит все уроки."),
    post=extend_schema(description="Добавить урок в свой курс. Разрешены ссылки на YouTube. Модератору запрещено."),
)
class LessonListCreateAPIView(OwnedMaterialMixin, ListCreateAPIView):
    queryset = Lesson.objects.order_by("pk")
    serializer_class = LessonSerializer
    pagination_class = MaterialPagination


@extend_schema_view(
    get=extend_schema(description="Просмотреть свой урок. Модератор может просматривать любой урок."),
    put=extend_schema(description="Заменить данные своего урока. Модератор может редактировать любой урок."),
    patch=extend_schema(description="Изменить свой урок. Модератор может редактировать любой урок."),
    delete=extend_schema(description="Удалить свой урок. Модератору запрещено."),
)
class LessonRetrieveUpdateDestroyAPIView(OwnedMaterialMixin, RetrieveUpdateDestroyAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer


class CourseSubscriptionAPIView(APIView):
    @extend_schema(
        description="Добавить или удалить подписку текущего пользователя на курс.",
        request=CourseSubscriptionSerializer,
        responses={
            200: CourseSubscriptionResponseSerializer,
            400: OpenApiResponse(description="Некорректный course_id"),
            401: OpenApiResponse(description="Необходим JWT"),
            404: OpenApiResponse(description="Курс не найден"),
        },
    )
    @transaction.atomic
    def post(self, request):
        serializer = CourseSubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        course = get_object_or_404(
            Course.objects.select_for_update(), pk=serializer.validated_data["course_id"],
        )
        subscription, created = CourseSubscription.objects.get_or_create(
            user=request.user, course=course,
        )
        if not created:
            subscription.delete()
        return Response({
            "message": "Подписка добавлена" if created else "Подписка удалена",
            "is_subscribed": created,
        })


class CourseCheckoutAPIView(APIView):
    @extend_schema(
        description="Создать ссылку Stripe Checkout для разовой оплаты курса в USD.",
        request=None,
        responses={
            201: CourseCheckoutResponseSerializer,
            400: OpenApiResponse(description="Цена курса не задана или меньше 50 центов"),
            401: OpenApiResponse(description="Необходим JWT"),
            404: OpenApiResponse(description="Курс не найден"),
            502: OpenApiResponse(description="Ошибка Stripe"),
            503: OpenApiResponse(description="Тестовая оплата не настроена"),
        },
    )
    def post(self, request, course_id):
        course = get_object_or_404(Course, pk=course_id)
        if course.price_in_cents is None or course.price_in_cents < 50:
            return Response({"detail": "Укажите цену курса от 50 центов США."}, status=400)
        if (
            not settings.STRIPE_SECRET_KEY.startswith(("sk_test_", "rk_test_"))
            or not settings.STRIPE_SUCCESS_URL
            or not settings.STRIPE_CANCEL_URL
        ):
            return Response({"detail": "Тестовая оплата Stripe не настроена."}, status=503)
        try:
            checkout_url = create_checkout_url(course, request.user)
        except StripeError:
            return Response({"detail": "Stripe не смог создать сессию оплаты."}, status=502)
        return Response({"checkout_url": checkout_url}, status=201)
