from django.db import transaction
from django.db.models import Exists, OuterRef, Prefetch
from django.shortcuts import get_object_or_404
from django.utils.functional import cached_property
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import (
    ListCreateAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Course, CourseSubscription, Lesson
from .paginators import MaterialPagination
from .serializers import CourseSerializer, CourseSubscriptionSerializer, LessonSerializer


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


class CourseViewSet(OwnedMaterialMixin, viewsets.ModelViewSet):
    queryset = Course.objects.order_by("pk")
    serializer_class = CourseSerializer
    pagination_class = MaterialPagination

    def get_queryset(self):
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


class LessonListCreateAPIView(OwnedMaterialMixin, ListCreateAPIView):
    queryset = Lesson.objects.order_by("pk")
    serializer_class = LessonSerializer
    pagination_class = MaterialPagination


class LessonRetrieveUpdateDestroyAPIView(OwnedMaterialMixin, RetrieveUpdateDestroyAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer


class CourseSubscriptionAPIView(APIView):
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
