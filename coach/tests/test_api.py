from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from coach.phrases import SITUATION_CALM_PRAISE, SITUATION_CORE_RETURN, SITUATION_NO_HABITS
from habits.models import HabitLog
from habits.tests.factories import create_habit, create_reward, create_subtask, create_user


class DailyCoachAPITests(APITestCase):
    def setUp(self) -> None:
        self.user = create_user(username="seeker")
        self.today = timezone.localdate()
        self.daily_url = reverse("coach:daily")

    def test_anonymous_request_returns_401(self) -> None:
        response = self.client.get(self.daily_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_default_date_and_empty_focus_habit(self) -> None:
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.daily_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(response.data.keys()),
            {"situation", "core_done", "core_total", "focus_habit", "advice_text"},
        )
        self.assertEqual(response.data["situation"], SITUATION_NO_HABITS)
        self.assertEqual(response.data["core_done"], 0)
        self.assertEqual(response.data["core_total"], 0)
        self.assertIsNone(response.data["focus_habit"])
        self.assertTrue(response.data["advice_text"].strip())

    def test_future_and_invalid_dates_return_400(self) -> None:
        self.client.force_authenticate(user=self.user)

        tomorrow = (self.today + timedelta(days=1)).isoformat()
        future_resp = self.client.get(self.daily_url, {"date": tomorrow})
        self.assertEqual(future_resp.status_code, status.HTTP_400_BAD_REQUEST)

        bad_resp = self.client.get(self.daily_url, {"date": "not-a-date"})
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_past_date_core_counters_and_no_n_plus_one_with_subtasks(self) -> None:
        past_date = self.today - timedelta(days=2)
        core_first = create_habit(user=self.user, title="Ядро 1", is_core=True, next_due_date=past_date)
        core_second = create_habit(user=self.user, title="Ядро 2", is_core=True, next_due_date=past_date)
        create_subtask(habit=core_first, title="Шаг 1", order=1)
        create_subtask(habit=core_first, title="Шаг 2", order=2)
        create_reward(habit=core_first, title="Награда Ядра")

        HabitLog.objects.create(habit=core_second, date=past_date, status=HabitLog.Status.DONE)

        self.client.force_authenticate(user=self.user)
        with self.assertNumQueries(3):
            response = self.client.get(self.daily_url, {"date": past_date.isoformat()})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["situation"], SITUATION_CORE_RETURN)
        self.assertEqual(response.data["core_done"], 1)
        self.assertEqual(response.data["core_total"], 2)
        self.assertEqual(response.data["focus_habit"]["id"], core_first.pk)
        self.assertEqual(len(response.data["focus_habit"]["subtasks"]), 2)

        HabitLog.objects.create(habit=core_first, date=past_date, status=HabitLog.Status.DONE)
        closed_resp = self.client.get(self.daily_url, {"date": past_date.isoformat()})
        self.assertEqual(closed_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(closed_resp.data["situation"], SITUATION_CALM_PRAISE)
        self.assertEqual(closed_resp.data["core_done"], 2)
        self.assertEqual(closed_resp.data["core_total"], 2)
        self.assertIsNone(closed_resp.data["focus_habit"])

