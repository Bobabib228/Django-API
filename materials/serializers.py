from rest_framework import serializers

from .models import Course, Lesson
from .validators import validate_description_links, validate_youtube_url


class CourseSubscriptionSerializer(serializers.Serializer):
    course_id = serializers.IntegerField(min_value=1)


class CourseSubscriptionResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    is_subscribed = serializers.BooleanField()


class CourseCheckoutResponseSerializer(serializers.Serializer):
    checkout_url = serializers.URLField()


class LessonSerializer(serializers.ModelSerializer):
    def validate_course(self, course):
        if self.instance is None:
            owner_id = self.context["request"].user.pk
        elif self.instance.course_id == course.pk:
            return course
        else:
            owner_id = self.instance.owner_id
        if course.owner_id != owner_id:
            raise serializers.ValidationError("Курс и урок должны иметь одного владельца.")
        return course

    class Meta:
        model = Lesson
        fields = "__all__"
        read_only_fields = ("owner",)
        extra_kwargs = {
            "video_url": {"validators": [validate_youtube_url]},
            "description": {"validators": [validate_description_links]},
        }


class CourseSerializer(serializers.ModelSerializer):
    lessons_count = serializers.SerializerMethodField()
    lessons = LessonSerializer(many=True, read_only=True)
    is_subscribed = serializers.SerializerMethodField()

    def get_lessons_count(self, obj) -> int:
        return obj.lessons.count()

    def get_is_subscribed(self, obj) -> bool:
        if hasattr(obj, "has_subscription"):
            return obj.has_subscription
        request = self.context.get("request")
        return bool(
            request and request.user.is_authenticated
            and obj.subscriptions.filter(user=request.user).exists()
        )

    class Meta:
        model = Course
        fields = "__all__"
        read_only_fields = ("owner", "price_in_cents")
        extra_kwargs = {"description": {"validators": [validate_description_links]}}
