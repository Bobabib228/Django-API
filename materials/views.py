from django.db.models import Prefetch
from django.utils.functional import cached_property
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import (
    ListCreateAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.permissions import BasePermission

from .models import Course, Lesson
from .serializers import CourseSerializer, LessonSerializer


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
    queryset = Course.objects.all()
    serializer_class = CourseSerializer

    def get_queryset(self):
        lessons = Lesson.objects.order_by("pk")
        if not self.is_moderator:
            lessons = lessons.filter(owner=self.request.user)
        return super().get_queryset().prefetch_related(Prefetch("lessons", queryset=lessons))

    def perform_destroy(self, instance):
        if Lesson.objects.filter(course=instance).exclude(owner=self.request.user).exists():
            raise PermissionDenied("В курсе есть уроки, которые вам не принадлежат.")
        super().perform_destroy(instance)


class LessonListCreateAPIView(OwnedMaterialMixin, ListCreateAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer


class LessonRetrieveUpdateDestroyAPIView(OwnedMaterialMixin, RetrieveUpdateDestroyAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
