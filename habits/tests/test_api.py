from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from habits.models import Habit, HabitLog, Reward
from habits.tests.factories import create_habit, create_reward, create_subtask, create_user


class HabitsScopingAndCRUDAPITests(APITestCase):
    def setUp(self) -> None:
        self.user = create_user(username="owner")
        self.other_user = create_user(username="stranger")
        self.today = timezone.localdate()

        self.habits_url = reverse("habits:habit-list")
        self.subtasks_url = reverse("habits:subtask-list")
        self.rewards_url = reverse("habits:reward-list")

    def test_anonymous_requests_return_401(self) -> None:
        for url in (self.habits_url, self.subtasks_url, self.rewards_url):
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_foreign_objects_isolated_and_return_404_or_400(self) -> None:
        foreign_habit = create_habit(user=self.other_user, title="Чужая привычка")
        foreign_subtask = create_subtask(habit=foreign_habit)
        foreign_reward = create_reward(habit=foreign_habit)

        self.client.force_authenticate(user=self.user)

        list_resp = self.client.get(self.habits_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data), 0)

        for detail_url in (
                reverse("habits:habit-detail", args=[foreign_habit.pk]),
                reverse("habits:habit-complete", args=[foreign_habit.pk]),
                reverse("habits:habit-fluctuate", args=[foreign_habit.pk]),
                reverse("habits:subtask-detail", args=[foreign_subtask.pk]),
                reverse("habits:subtask-toggle", args=[foreign_subtask.pk]),
                reverse("habits:reward-detail", args=[foreign_reward.pk]),
        ):
            method = self.client.post if detail_url.endswith(
                ("/complete/", "/fluctuate/", "/toggle/")) else self.client.get
            resp = method(detail_url)
            self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

        bad_subtask = self.client.post(
            self.subtasks_url,
            {"habit": foreign_habit.pk, "title": "Взлом", "order": 1},
            format="json",
        )
        self.assertEqual(bad_subtask.status_code, status.HTTP_400_BAD_REQUEST)

        bad_reward = self.client.post(
            self.rewards_url,
            {"habit": foreign_habit.pk, "title": "Чужой приз"},
            format="json",
        )
        self.assertEqual(bad_reward.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_read_only_protection_and_section_filter(self) -> None:
        self.client.force_authenticate(user=self.user)

        cyclic_resp = self.client.post(
            self.habits_url,
            {
                "title": "Утренняя зарядка",
                "section": Habit.Section.REACTOR,
                "repeat_type": Habit.RepeatType.CYCLIC,
                "repeat_interval": 1,
                "repeat_unit": Habit.TimeUnit.DAYS,
                "streak": 99,
                "is_inertia": True,
                "next_due_date": "2099-01-01",
            },
            format="json",
        )
        self.assertEqual(cyclic_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(cyclic_resp.data["streak"], 0)
        self.assertFalse(cyclic_resp.data["is_inertia"])
        self.assertEqual(cyclic_resp.data["next_due_date"], self.today.isoformat())

        from_comp_resp = self.client.post(
            self.habits_url,
            {
                "title": "Глубокая уборка",
                "section": Habit.Section.RESONANCE,
                "repeat_type": Habit.RepeatType.FROM_COMPLETION,
                "repeat_interval": 7,
                "repeat_unit": Habit.TimeUnit.DAYS,
            },
            format="json",
        )
        self.assertEqual(from_comp_resp.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(from_comp_resp.data["next_due_date"])

        reactor_only = self.client.get(self.habits_url, {"section": Habit.Section.REACTOR})
        self.assertEqual(reactor_only.status_code, status.HTTP_200_OK)
        self.assertEqual(len(reactor_only.data), 1)
        self.assertEqual(reactor_only.data[0]["title"], "Утренняя зарядка")

        bad_section = self.client.get(self.habits_url, {"section": "unknown"})
        self.assertEqual(bad_section.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_repeat_restarts_schedule_without_resetting_streak_and_cascade_delete(self) -> None:
        self.client.force_authenticate(user=self.user)

        future_due = self.today + timedelta(days=5)
        habit = create_habit(
            user=self.user,
            repeat_type=Habit.RepeatType.FROM_COMPLETION,
            repeat_interval=5,
            repeat_unit=Habit.TimeUnit.DAYS,
            streak=4,
            next_due_date=future_due,
        )
        HabitLog.objects.create(habit=habit, date=self.today, status=HabitLog.Status.DONE)
        reward = create_reward(habit=habit)

        detail_url = reverse("habits:habit-detail", args=[habit.pk])

        title_patch = self.client.patch(detail_url, {"title": "Новое название"}, format="json")
        self.assertEqual(title_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(title_patch.data["next_due_date"], future_due.isoformat())
        self.assertEqual(title_patch.data["streak"], 4)

        repeat_patch = self.client.patch(detail_url, {"repeat_interval": 10}, format="json")
        self.assertEqual(repeat_patch.status_code, status.HTTP_200_OK)
        self.assertIsNone(repeat_patch.data["next_due_date"])
        self.assertEqual(repeat_patch.data["streak"], 4)

        delete_resp = self.client.delete(detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Reward.objects.filter(pk=reward.pk).exists())


class HabitsActionsAPITests(APITestCase):
    def setUp(self) -> None:
        self.user = create_user(username="practitioner")
        self.client.force_authenticate(user=self.user)

    def test_complete_action_decimal_conversion_validation_and_idempotency(self) -> None:
        habit = create_habit(
            user=self.user,
            measure_unit="л",
            target_value=Decimal("2.00"),
        )
        complete_url = reverse("habits:habit-complete", args=[habit.pk])

        bad_type = self.client.post(complete_url, {"value": "abc"}, format="json")
        self.assertEqual(bad_type.status_code, status.HTTP_400_BAD_REQUEST)

        under_norm = self.client.post(complete_url, {"value": "1.50"}, format="json")
        self.assertEqual(under_norm.status_code, status.HTTP_400_BAD_REQUEST)

        ok_resp = self.client.post(complete_url, {"value": "2.50"}, format="json")
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_resp.data["status"], HabitLog.Status.DONE)
        self.assertEqual(ok_resp.data["value"], "2.50")

        repeat_ok = self.client.post(complete_url, {"value": "2.50"}, format="json")
        self.assertEqual(repeat_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(repeat_ok.data["id"], ok_resp.data["id"])

    def test_fluctuate_and_subtask_toggle_actions(self) -> None:
        soft_habit = create_habit(user=self.user, is_fluctuation=True)
        fluct_resp = self.client.post(reverse("habits:habit-fluctuate", args=[soft_habit.pk]))
        self.assertEqual(fluct_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(fluct_resp.data["status"], HabitLog.Status.FLUCTUATION)

        strict_habit = create_habit(
            user=self.user,
            mode=Habit.Mode.BOILING,
            is_fluctuation=False,
            period_days=7,
        )
        forbidden_fluct = self.client.post(reverse("habits:habit-fluctuate", args=[strict_habit.pk]))
        self.assertEqual(forbidden_fluct.status_code, status.HTTP_400_BAD_REQUEST)

        subtask = create_subtask(habit=soft_habit)
        toggle_url = reverse("habits:subtask-toggle", args=[subtask.pk])

        first_toggle = self.client.post(toggle_url)
        self.assertEqual(first_toggle.status_code, status.HTTP_200_OK)
        self.assertEqual(first_toggle.data, {"completed": True})

        second_toggle = self.client.post(toggle_url)
        self.assertEqual(second_toggle.status_code, status.HTTP_200_OK)
        self.assertEqual(second_toggle.data, {"completed": False})
