from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CourseCheckoutAPIView,
    CourseSubscriptionAPIView,
    CourseViewSet,
    LessonListCreateAPIView,
    LessonRetrieveUpdateDestroyAPIView,
)

router = DefaultRouter()
router.register(r"courses", CourseViewSet, basename="course")

urlpatterns = [
    path("courses/<int:course_id>/checkout/", CourseCheckoutAPIView.as_view(), name="course-checkout"),
    path("subscriptions/", CourseSubscriptionAPIView.as_view(), name="course-subscription"),
    path("", include(router.urls)),
    path(
        "lessons/",
        LessonListCreateAPIView.as_view(),
        name="lesson-list-create",
    ),
    path(
        "lessons/<int:pk>/",
        LessonRetrieveUpdateDestroyAPIView.as_view(),
        name="lesson-detail",
    ),
]
