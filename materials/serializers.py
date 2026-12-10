from rest_framework import serializers

from .models import Course, Lesson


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


class CourseSerializer(serializers.ModelSerializer):
    lessons_count = serializers.SerializerMethodField()
    lessons = LessonSerializer(many=True, read_only=True)

    def get_lessons_count(self, obj):
        return obj.lessons.count()

    class Meta:
        model = Course
        fields = "__all__"
        read_only_fields = ("owner",)
