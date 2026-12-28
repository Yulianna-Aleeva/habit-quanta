from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from django.test import TestCase

from habits.models import Habit
from habits.repeats import apply_quiet_window, calculate_next_due_date, is_scheduled_for_date
from habits.tests.factories import create_habit

MOSCOW_TZ = ZoneInfo("Europe/Moscow")


class RepeatsCalculationTests(TestCase):
    def test_from_completion_adds_interval_and_rest_days(self) -> None:
        habit = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.FROM_COMPLETION,
            repeat_interval=3,
            repeat_unit=Habit.TimeUnit.DAYS,
            rest_days=2,
        )
        with self.assertNumQueries(0):
            result = calculate_next_due_date(habit, date(2026, 5, 10))
        self.assertEqual(result, date(2026, 5, 15))

    def test_cyclic_rolls_forward_past_missed_dates_without_rest_days(self) -> None:
        habit = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.CYCLIC,
            repeat_interval=3,
            repeat_unit=Habit.TimeUnit.DAYS,
            next_due_date=date(2026, 5, 1),
            rest_days=5,
        )
        with self.assertNumQueries(0):
            result = calculate_next_due_date(habit, date(2026, 5, 8))
        self.assertEqual(result, date(2026, 5, 10))

    def test_weekdays_finds_strictly_next_iso_day_without_rest_days(self) -> None:
        habit = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.WEEKDAYS,
            weekdays_mask="1,3,5",
            rest_days=4,
        )
        with self.assertNumQueries(0):
            result = calculate_next_due_date(habit, date(2026, 5, 4))
        self.assertEqual(result, date(2026, 5, 6))

    def test_month_days_handles_february_leap_and_short_months(self) -> None:
        habit_30 = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.MONTH_DAYS,
            month_days_mask="30",
        )
        habit_29 = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.MONTH_DAYS,
            month_days_mask="29",
        )
        habit_31 = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.MONTH_DAYS,
            month_days_mask="31",
        )
        with self.assertNumQueries(0):
            self.assertEqual(calculate_next_due_date(habit_30, date(2026, 1, 31)), date(2026, 3, 30))
            self.assertEqual(calculate_next_due_date(habit_29, date(2024, 2, 1)), date(2024, 2, 29))
            self.assertEqual(calculate_next_due_date(habit_29, date(2026, 2, 1)), date(2026, 3, 29))
            self.assertEqual(calculate_next_due_date(habit_31, date(2026, 4, 1)), date(2026, 5, 31))

    def test_quota_returns_next_period_start_plus_rest_days(self) -> None:
        habit_week = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.QUOTA,
            repeat_interval=3,
            quota_unit=Habit.QuotaUnit.WEEK,
            rest_days=1,
        )
        habit_month = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.QUOTA,
            repeat_interval=5,
            quota_unit=Habit.QuotaUnit.MONTH,
        )
        habit_year = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.QUOTA,
            repeat_interval=10,
            quota_unit=Habit.QuotaUnit.YEAR,
        )
        with self.assertNumQueries(0):
            self.assertEqual(calculate_next_due_date(habit_week, date(2026, 5, 6)), date(2026, 5, 12))
            self.assertEqual(calculate_next_due_date(habit_month, date(2026, 5, 15)), date(2026, 6, 1))
            self.assertEqual(calculate_next_due_date(habit_year, date(2026, 5, 15)), date(2027, 1, 1))


class QuietWindowAndScheduleTests(TestCase):
    def test_apply_quiet_window_none_and_daytime_boundaries(self) -> None:
        dt_inside = datetime(2026, 5, 10, 13, 0, tzinfo=MOSCOW_TZ)
        dt_end = datetime(2026, 5, 10, 15, 0, tzinfo=MOSCOW_TZ)

        with self.assertNumQueries(0):
            self.assertEqual(apply_quiet_window(dt_inside, None, None), dt_inside)
            self.assertEqual(
                apply_quiet_window(dt_inside, time(13, 0), time(15, 0)),
                datetime(2026, 5, 10, 15, 0, tzinfo=MOSCOW_TZ),
            )
            self.assertEqual(apply_quiet_window(dt_end, time(13, 0), time(15, 0)), dt_end)

    def test_apply_quiet_window_overnight_shift(self) -> None:
        dt_evening = datetime(2026, 5, 10, 23, 15, tzinfo=MOSCOW_TZ)
        dt_morning = datetime(2026, 5, 11, 4, 30, tzinfo=MOSCOW_TZ)

        with self.assertNumQueries(0):
            self.assertEqual(
                apply_quiet_window(dt_evening, time(22, 0), time(6, 0)),
                datetime(2026, 5, 11, 6, 0, tzinfo=MOSCOW_TZ),
            )
            self.assertEqual(
                apply_quiet_window(dt_morning, time(22, 0), time(6, 0)),
                datetime(2026, 5, 11, 6, 0, tzinfo=MOSCOW_TZ),
            )

    def test_is_scheduled_for_date_all_types_and_inactive(self) -> None:
        target = date(2026, 5, 6)
        inactive = create_habit(commit=False, is_active=False, next_due_date=target)
        cyclic = create_habit(commit=False, repeat_type=Habit.RepeatType.CYCLIC, next_due_date=target)
        from_comp = create_habit(commit=False, repeat_type=Habit.RepeatType.FROM_COMPLETION, next_due_date=target)
        weekdays = create_habit(commit=False, repeat_type=Habit.RepeatType.WEEKDAYS, weekdays_mask="3")
        month_days = create_habit(commit=False, repeat_type=Habit.RepeatType.MONTH_DAYS, month_days_mask="6")
        quota = create_habit(
            commit=False,
            repeat_type=Habit.RepeatType.QUOTA,
            repeat_interval=2,
            quota_unit=Habit.QuotaUnit.WEEK,
            next_due_date=date(2026, 5, 11),
        )

        with self.assertNumQueries(0):
            self.assertFalse(is_scheduled_for_date(inactive, target))
            self.assertTrue(is_scheduled_for_date(cyclic, target))
            self.assertTrue(is_scheduled_for_date(from_comp, target))
            self.assertTrue(is_scheduled_for_date(weekdays, target))
            self.assertTrue(is_scheduled_for_date(month_days, target))
            self.assertTrue(is_scheduled_for_date(quota, target))
