from datetime import date

from django.test import TestCase

from coach.advisor import build_daily_advice
from coach.phrases import (
    SITUATION_CALM_PRAISE,
    SITUATION_CORE_RETURN,
    SITUATION_FLUCTUATION_SUPPORT,
    SITUATION_NO_HABITS,
    SITUATION_THRESHOLD_PULSE,
)
from habits.models import Habit, HabitLog
from habits.tests.factories import create_habit, create_reward, create_user


class DailyAdvisorTests(TestCase):
    def setUp(self) -> None:
        self.user = create_user()
        self.past_date = date(2026, 5, 10)

    def test_cold_call_query_budget_and_read_only_guarantee(self) -> None:
        fresh_user = create_user()
        habit = create_habit(
            user=fresh_user,
            is_core=True,
            next_due_date=self.past_date,
            streak=3,
        )
        before_updated_at = habit.updated_at

        with self.assertNumQueries(2):
            result = build_daily_advice(fresh_user, self.past_date)

        habit.refresh_from_db()
        self.assertEqual(habit.streak, 3)
        self.assertEqual(habit.next_due_date, self.past_date)
        self.assertEqual(habit.updated_at, before_updated_at)
        self.assertEqual(result["situation"], SITUATION_CORE_RETURN)
        self.assertEqual(result["focus_habit"], habit)

    def test_empty_and_calm_praise_edge_cases(self) -> None:
        empty_advice = build_daily_advice(self.user, self.past_date)
        self.assertEqual(empty_advice["situation"], SITUATION_NO_HABITS)
        self.assertEqual(empty_advice["core_done"], 0)
        self.assertEqual(empty_advice["core_total"], 0)
        self.assertIsNone(empty_advice["focus_habit"])

        non_core = create_habit(
            user=self.user,
            is_core=False,
            next_due_date=self.past_date,
        )
        calm_advice = build_daily_advice(self.user, self.past_date)
        self.assertEqual(calm_advice["situation"], SITUATION_CALM_PRAISE)
        self.assertIsNone(calm_advice["focus_habit"])
        self.assertEqual(non_core.is_core, False)

    def test_priority_order_core_over_overdue_over_threshold(self) -> None:
        threshold_habit = create_habit(
            user=self.user,
            is_core=False,
            is_quantum_leap=True,
            period_days=10,
            streak=6,
            next_due_date=self.past_date,
        )
        overdue_near_threshold = create_habit(
            user=self.user,
            is_core=False,
            is_quantum_leap=True,
            period_days=10,
            streak=6,
            next_due_date=date(2026, 5, 8),
        )
        core_habit = create_habit(
            user=self.user,
            is_core=True,
            next_due_date=self.past_date,
        )

        advice_core = build_daily_advice(self.user, self.past_date)
        self.assertEqual(advice_core["situation"], SITUATION_CORE_RETURN)
        self.assertEqual(advice_core["focus_habit"], core_habit)

        HabitLog.objects.create(habit=core_habit, date=self.past_date, status=HabitLog.Status.DONE)
        advice_overdue = build_daily_advice(self.user, self.past_date)
        self.assertEqual(advice_overdue["situation"], SITUATION_FLUCTUATION_SUPPORT)
        self.assertEqual(advice_overdue["focus_habit"], overdue_near_threshold)

        HabitLog.objects.create(habit=overdue_near_threshold, date=self.past_date, status=HabitLog.Status.DONE)
        advice_threshold = build_daily_advice(self.user, self.past_date)
        self.assertEqual(advice_threshold["situation"], SITUATION_THRESHOLD_PULSE)
        self.assertEqual(advice_threshold["focus_habit"], threshold_habit)

    def test_fluctuation_does_not_mask_core_or_overdue(self) -> None:
        core_habit = create_habit(
            user=self.user,
            is_core=True,
            is_fluctuation=True,
            next_due_date=self.past_date,
        )
        HabitLog.objects.create(habit=core_habit, date=self.past_date, status=HabitLog.Status.FLUCTUATION)

        advice = build_daily_advice(self.user, self.past_date)
        self.assertEqual(advice["situation"], SITUATION_CORE_RETURN)
        self.assertEqual(advice["core_done"], 0)
        self.assertEqual(advice["core_total"], 1)
        self.assertEqual(advice["focus_habit"], core_habit)

    def test_threshold_unlocked_reward_quota_core_and_none_period(self) -> None:
        unlocked_habit = create_habit(
            user=self.user,
            is_quantum_leap=True,
            period_days=10,
            streak=6,
            next_due_date=self.past_date,
        )
        create_reward(habit=unlocked_habit, is_unlocked=True)

        quota_core = create_habit(
            user=self.user,
            is_core=True,
            repeat_type=Habit.RepeatType.QUOTA,
            repeat_interval=3,
            quota_unit=Habit.QuotaUnit.WEEK,
            period_days=None,
            next_due_date=date(2026, 5, 11),
        )
        HabitLog.objects.create(habit=quota_core, date=self.past_date, status=HabitLog.Status.DONE)

        advice = build_daily_advice(self.user, self.past_date)
        self.assertEqual(advice["situation"], SITUATION_CALM_PRAISE)
        self.assertEqual(advice["core_done"], 1)
        self.assertEqual(advice["core_total"], 1)
        self.assertIsNone(advice["focus_habit"])
