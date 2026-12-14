from datetime import timedelta
from functools import partial

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import Course, CourseSubscription, CourseUpdate, Lesson
from .tasks import send_course_update_email


@receiver(post_save, sender=Course)
@receiver(post_save, sender=Lesson)
def notify_course_subscribers(sender, instance, created, raw, using, **kwargs):
    if raw or (sender is Course and created):
        return
    course_id = instance.pk if sender is Course else instance.course_id
    with transaction.atomic(using=using):
        update, first_update = CourseUpdate.objects.using(using).select_for_update().get_or_create(
            course_id=course_id, defaults={"last_updated_at": timezone.now},
        )
        now = timezone.now()
        can_notify = first_update or now - update.last_updated_at > timedelta(hours=4)
        if can_notify and CourseSubscription.objects.using(using).filter(
            course_id=course_id, user__is_active=True,
        ).exists():
            transaction.on_commit(
                partial(send_course_update_email.delay, course_id),
                using=using,
                robust=True,
            )
        if not first_update:
            update.last_updated_at = now
            update.save(using=using, update_fields=["last_updated_at"])
