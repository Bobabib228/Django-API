from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Course(models.Model):
    price_in_cents = models.PositiveIntegerField(
        null=True, blank=True, validators=[MinValueValidator(50)],
        verbose_name="Цена в центах США",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses",
        verbose_name="Владелец",
    )
    name = models.CharField(
        max_length=150,
        verbose_name="Название курса",
    )
    preview = models.ImageField(
        upload_to="materials/courses/",
        blank=True,
        null=True,
        verbose_name="Превью",
    )
    description = models.TextField(
        verbose_name="Описание",
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Курс"
        verbose_name_plural = "Курсы"


class CourseUpdate(models.Model):
    course = models.OneToOneField(Course, on_delete=models.CASCADE)
    last_updated_at = models.DateTimeField()


class CourseSubscription(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="course_subscriptions",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="subscriptions",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "course"), name="unique_course_subscription"),
        ]


class Lesson(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lessons",
        verbose_name="Владелец",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="lessons",
        verbose_name="Курс",
    )
    name = models.CharField(
        max_length=150,
        verbose_name="Название урока",
    )
    description = models.TextField(
        verbose_name="Описание",
    )
    preview = models.ImageField(
        upload_to="materials/lessons/",
        blank=True,
        null=True,
        verbose_name="Превью",
    )
    video_url = models.URLField(
        max_length=500,
        verbose_name="Ссылка на видео",
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Урок"
        verbose_name_plural = "Уроки"


