from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMessage

from .models import Course


@shared_task(ignore_result=True)
def send_course_update_email(course_id):
    course = Course.objects.filter(pk=course_id).first()
    if course is None:
        return
    recipients = list(
        course.subscriptions.filter(user__is_active=True)
        .exclude(user__email="")
        .values_list("user__email", flat=True)
    )
    if recipients:
        EmailMessage(
            subject="Обновление курса",
            body=f"Материалы курса «{course.name}» обновились.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            bcc=recipients,
        ).send()
