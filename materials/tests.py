from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Course, CourseSubscription, Lesson


class MaterialAPITests(APITestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user("owner@example.com")
        self.other = users.create_user("other@example.com")
        self.moderator = users.create_user("moderator@example.com")
        self.moderator.groups.add(Group.objects.get(name="Модераторы"))
        self.course = Course.objects.create(name="Курс", owner=self.owner)
        self.payload = {
            "course": self.course.pk,
            "name": "Урок",
            "description": "Описание",
            "video_url": "https://www.youtube.com/watch?v=example",
        }
        self.lesson = Lesson.objects.create(owner=self.owner, **{
            key: value for key, value in self.payload.items() if key != "course"
        }, course=self.course)
        self.lesson_list = reverse("lesson-list-create")
        self.lesson_detail = reverse("lesson-detail", args=[self.lesson.pk])
        self.course_detail = reverse("course-detail", args=[self.course.pk])
        self.subscription = reverse("course-subscription")

    def test_owner_can_create_read_update_and_delete_lesson(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(self.lesson_list, self.payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["owner"], self.owner.pk)
        page = self.client.get(self.lesson_list, {"page_size": 1})
        self.assertEqual(page.data["count"], 2)
        self.assertEqual(len(page.data["results"]), 1)
        self.assertIsNotNone(page.data["next"])
        self.assertEqual(self.client.get(self.lesson_detail).status_code, 200)
        self.assertEqual(self.client.put(self.lesson_detail, {**self.payload, "name": "Обновлён"}).status_code, 200)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.name, "Обновлён")
        self.assertEqual(self.client.delete(self.lesson_detail).status_code, 204)
        self.assertFalse(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_other_user_cannot_access_foreign_lesson(self):
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(self.lesson_list).data["results"], [])
        self.assertEqual(self.client.get(self.lesson_detail).status_code, 404)
        self.assertEqual(self.client.patch(self.lesson_detail, {"name": "Изменён"}).status_code, 404)
        self.assertEqual(self.client.delete(self.lesson_detail).status_code, 404)
        self.assertEqual(self.client.post(self.lesson_list, self.payload).status_code, 400)

    def test_moderator_can_read_and_edit_but_cannot_create_or_delete_lesson(self):
        self.client.force_authenticate(self.moderator)
        self.assertEqual(self.client.get(self.lesson_detail).status_code, 200)
        self.assertEqual(self.client.patch(self.lesson_detail, {"name": "Изменён"}).status_code, 200)
        self.assertEqual(self.client.post(self.lesson_list, self.payload).status_code, 403)
        self.assertEqual(self.client.delete(self.lesson_detail).status_code, 403)

    def test_lesson_rejects_external_video_and_description_links(self):
        self.client.force_authenticate(self.owner)
        for field, url in (
            ("video_url", "https://youtube.com.example.org/video"),
            ("description", "Ссылка на сторонний сайт example.org/lesson"),
        ):
            with self.subTest(field=field):
                result = self.client.post(self.lesson_list, {**self.payload, field: url})
                self.assertEqual(result.status_code, 400)
                self.assertIn(field, result.data)

    def test_subscription_toggles_for_current_user_and_appears_in_course(self):
        CourseSubscription.objects.create(user=self.other, course=self.course)
        self.client.force_authenticate(self.owner)
        self.assertFalse(self.client.get(self.course_detail).data["is_subscribed"])
        body = {"course_id": self.course.pk, "user": self.other.pk}
        added = self.client.post(self.subscription, body)
        self.assertEqual(added.status_code, 200)
        self.assertTrue(added.data["is_subscribed"])
        listing = self.client.get(reverse("course-list"))
        self.assertTrue(listing.data["results"][0]["is_subscribed"])
        self.assertTrue(self.client.get(self.course_detail).data["is_subscribed"])
        removed = self.client.post(self.subscription, body)
        self.assertEqual(removed.status_code, 200)
        self.assertFalse(removed.data["is_subscribed"])
        self.assertFalse(self.client.get(self.course_detail).data["is_subscribed"])
        self.assertTrue(CourseSubscription.objects.filter(user=self.other, course=self.course).exists())

    def test_subscription_accepts_moderator_and_rejects_invalid_courses(self):
        self.client.force_authenticate(self.moderator)
        self.assertTrue(self.client.post(self.subscription, {"course_id": self.course.pk}).data["is_subscribed"])
        self.assertEqual(self.client.post(self.subscription, {"course_id": self.course.pk + 100}).status_code, 404)
        self.assertEqual(self.client.post(self.subscription, {"course_id": "invalid"}).status_code, 400)

    def test_anonymous_cannot_access_lessons_or_subscribe(self):
        self.assertEqual(self.client.get(self.lesson_list).status_code, 401)
        self.assertEqual(self.client.post(self.subscription, {"course_id": self.course.pk}).status_code, 401)
