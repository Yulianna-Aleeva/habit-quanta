from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from habits.models import Habit, HabitLog, SubtaskCompletion
from habits.repeats import calculate_next_due_date
from habits.services import record_fluctuation, record_habit_progress, toggle_subtask_completion
from habits.tests.factories import create_habit, create_reward, create_subtask, create_user


class HabitProgressServiceTests(TestCase):
    def setUp(self) -> None:
        self.user = create_user()
        self.today = timezone.localdate()

    def test_plain_habit_progress_increments_streak_and_next_due_date(self) -> None:
        habit = create_habit(user=self.user, next_due_date=self.today)
        log = record_habit_progress(habit, self.today)

        habit.refresh_from_db()
        self.assertEqual(log.status, HabitLog.Status.DONE)
        self.assertEqual(habit.streak, 1)
        self.assertEqual(habit.next_due_date, self.today + timedelta(days=1))

        with self.assertRaises(ValidationError):
            record_habit_progress(habit, self.today, value=Decimal("1.00"))

    def test_measured_habit_with_and_without_target_value(self) -> None:
        with_target = create_habit(user=self.user, measure_unit="км", target_value=Decimal("5.00"))
        with self.assertRaises(ValidationError):
            record_habit_progress(with_target, self.today, value=None)
        with self.assertRaises(ValidationError):
            record_habit_progress(with_target, self.today, value=Decimal("3.00"))

        log = record_habit_progress(with_target, self.today, value=Decimal("5.50"))
        self.assertEqual(log.value, Decimal("5.50"))

        without_target = create_habit(user=self.user, measure_unit="стр", target_value=None)
        with self.assertRaises(ValidationError):
            record_habit_progress(without_target, self.today, value=Decimal("0.00"))

        open_log = record_habit_progress(without_target, self.today, value=Decimal("12.00"))
        self.assertEqual(open_log.value, Decimal("12.00"))

    def test_repeat_mark_transitions_and_norm_order(self) -> None:
        habit = create_habit(user=self.user, measure_unit="л", target_value=Decimal("2.00"))
        first_log = record_habit_progress(habit, self.today, value=Decimal("2.00"))
        habit.refresh_from_db()
        self.assertEqual(habit.streak, 1)

        with self.assertRaises(ValidationError):
            record_habit_progress(habit, self.today, value=Decimal("1.00"))

        updated_log = record_habit_progress(habit, self.today, value=Decimal("2.50"))
        habit.refresh_from_db()
        self.assertEqual(updated_log.pk, first_log.pk)
        self.assertEqual(updated_log.value, Decimal("2.50"))
        self.assertEqual(habit.streak, 1)

        with self.assertRaises(ValidationError):
            record_fluctuation(habit, self.today)

    def test_fluctuation_to_done_upgrades_status_and_increments_streak(self) -> None:
        habit = create_habit(user=self.user, is_fluctuation=True, next_due_date=self.today)
        fluct_log = record_fluctuation(habit, self.today)
        habit.refresh_from_db()
        self.assertEqual(habit.streak, 0)
        self.assertEqual(habit.next_due_date, self.today)

        done_log = record_habit_progress(habit, self.today)
        habit.refresh_from_db()
        self.assertEqual(done_log.pk, fluct_log.pk)
        self.assertEqual(done_log.status, HabitLog.Status.DONE)
        self.assertEqual(habit.streak, 1)
        self.assertEqual(habit.next_due_date, self.today + timedelta(days=1))

    def test_quota_advances_streak_and_next_due_only_when_period_completed(self) -> None:
        habit = create_habit(
            user=self.user,
            repeat_type=Habit.RepeatType.QUOTA,
            repeat_interval=2,
            quota_unit=Habit.QuotaUnit.YEAR,
            next_due_date=None,
        )
        yesterday = self.today - timedelta(days=1)
        if yesterday.year == self.today.year:
            HabitLog.objects.create(habit=habit, date=yesterday, status=HabitLog.Status.DONE)
            record_habit_progress(habit, self.today)
            habit.refresh_from_db()
            self.assertEqual(habit.streak, 1)
            self.assertEqual(habit.next_due_date, calculate_next_due_date(habit, self.today))
        else:
            record_habit_progress(habit, self.today)
            habit.refresh_from_db()
            self.assertEqual(habit.streak, 0)
            self.assertIsNone(habit.next_due_date)

        unclosed_habit = create_habit(
            user=self.user,
            repeat_type=Habit.RepeatType.QUOTA,
            repeat_interval=3,
            quota_unit=Habit.QuotaUnit.YEAR,
            next_due_date=None,
        )
        record_habit_progress(unclosed_habit, self.today)
        unclosed_habit.refresh_from_db()
        self.assertEqual(unclosed_habit.streak, 0)
        self.assertIsNone(unclosed_habit.next_due_date)


class ModesFluctuationAndSubtasksServiceTests(TestCase):
    def setUp(self) -> None:
        self.user = create_user()
        self.today = timezone.localdate()

    def test_fluctuation_idempotency_and_disabled_flag(self) -> None:
        allowed_habit = create_habit(user=self.user, is_fluctuation=True, next_due_date=self.today)
        first = record_fluctuation(allowed_habit, self.today)
        second = record_fluctuation(allowed_habit, self.today)
        allowed_habit.refresh_from_db()
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(allowed_habit.streak, 0)
        self.assertEqual(allowed_habit.next_due_date, self.today)

        disabled_habit = create_habit(user=self.user, is_fluctuation=False)
        with self.assertRaises(ValidationError):
            record_fluctuation(disabled_habit, self.today)

    def test_inertia_and_reward_unlock_idempotency(self) -> None:
        quantum_habit = create_habit(
            user=self.user,
            is_quantum_leap=True,
            period_days=10,
            streak=6,
        )
        quantum_reward = create_reward(habit=quantum_habit)

        record_habit_progress(quantum_habit, self.today)
        quantum_habit.refresh_from_db()
        quantum_reward.refresh_from_db()
        self.assertEqual(quantum_habit.streak, 7)
        self.assertTrue(quantum_reward.is_unlocked)
        first_unlocked_at = quantum_reward.unlocked_at
        self.assertIsNotNone(first_unlocked_at)

        record_habit_progress(quantum_habit, self.today)
        quantum_reward.refresh_from_db()
        self.assertEqual(quantum_reward.unlocked_at, first_unlocked_at)

        boiling_habit = create_habit(
            user=self.user,
            mode=Habit.Mode.BOILING,
            is_fluctuation=False,
            period_days=1,
        )
        boiling_reward = create_reward(habit=boiling_habit)

        record_habit_progress(boiling_habit, self.today)
        boiling_habit.refresh_from_db()
        boiling_reward.refresh_from_db()
        self.assertTrue(boiling_habit.is_inertia)
        self.assertTrue(boiling_reward.is_unlocked)

    def test_date_boundaries_and_subtask_toggle(self) -> None:
        habit = create_habit(user=self.user)
        with self.assertRaises(ValidationError):
            record_habit_progress(habit, self.today - timedelta(days=1))
        with self.assertRaises(ValidationError):
            record_habit_progress(habit, self.today + timedelta(days=1))

        subtask = create_subtask(habit=habit)
        created = toggle_subtask_completion(subtask, self.today)
        self.assertTrue(created)
        self.assertEqual(SubtaskCompletion.objects.filter(subtask=subtask, date=self.today).count(), 1)

        removed = toggle_subtask_completion(subtask, self.today)
        self.assertFalse(removed)
        self.assertEqual(SubtaskCompletion.objects.filter(subtask=subtask, date=self.today).count(), 0)
