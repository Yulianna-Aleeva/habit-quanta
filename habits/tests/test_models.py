from datetime import date, time
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from habits.models import Habit, HabitLog, SubtaskCompletion
from habits.tests.factories import create_habit, create_subtask, create_user


class HabitValidationTests(TestCase):
    def setUp(self) -> None:
        self.user = create_user()

    def test_masks_reject_unicode_duplicates_and_out_of_range(self) -> None:
        invalid_cases = [
            {"repeat_type": Habit.RepeatType.WEEKDAYS, "weekdays_mask": "1,²"},
            {"repeat_type": Habit.RepeatType.WEEKDAYS, "weekdays_mask": "1,1"},
            {"repeat_type": Habit.RepeatType.WEEKDAYS, "weekdays_mask": "0,5"},
            {"repeat_type": Habit.RepeatType.WEEKDAYS, "weekdays_mask": "1,8"},
            {"repeat_type": Habit.RepeatType.MONTH_DAYS, "month_days_mask": "15,15"},
            {"repeat_type": Habit.RepeatType.MONTH_DAYS, "month_days_mask": "0,10"},
            {"repeat_type": Habit.RepeatType.MONTH_DAYS, "month_days_mask": "10,32"},
        ]
        for payload in invalid_cases:
            habit = Habit(user=self.user, title="Тест маски", **payload)
            with self.assertRaises(ValidationError):
                habit.full_clean()

    def test_mode_and_submode_mutual_exclusions(self) -> None:
        boiling_with_fluct = Habit(
            user=self.user,
            title="Кипение",
            mode=Habit.Mode.BOILING,
            period_days=14,
            is_fluctuation=True,
        )
        precession_without_fluct = Habit(
            user=self.user,
            title="Прецессия",
            mode=Habit.Mode.PRECESSION,
            is_fluctuation=False,
        )
        half_life_no_period = Habit(
            user=self.user,
            title="Полураспад",
            mode=Habit.Mode.HALF_LIFE,
            period_days=None,
        )
        quantum_no_period = Habit(
            user=self.user,
            title="Скачок",
            is_quantum_leap=True,
            period_days=None,
        )
        for habit in (boiling_with_fluct, precession_without_fluct, half_life_no_period, quantum_no_period):
            with self.assertRaises(ValidationError):
                habit.full_clean()

    def test_repeat_and_quiet_window_rules(self) -> None:
        quota_no_unit = Habit(
            user=self.user,
            title="Квота",
            repeat_type=Habit.RepeatType.QUOTA,
            quota_unit="",
        )
        quota_day_many = Habit(
            user=self.user,
            title="Дневная квота",
            repeat_type=Habit.RepeatType.QUOTA,
            quota_unit=Habit.QuotaUnit.DAY,
            repeat_interval=3,
        )
        hourly_habit = Habit(
            user=self.user,
            title="Часовая",
            repeat_type=Habit.RepeatType.CYCLIC,
            repeat_unit=Habit.TimeUnit.HOURS,
        )
        half_quiet = Habit(
            user=self.user,
            title="Тишина",
            quiet_start=time(22, 0),
            quiet_end=None,
        )
        same_quiet = Habit(
            user=self.user,
            title="Тишина",
            quiet_start=time(22, 0),
            quiet_end=time(22, 0),
        )
        for habit in (quota_no_unit, quota_day_many, hourly_habit, half_quiet, same_quiet):
            with self.assertRaises(ValidationError):
                habit.full_clean()

        overnight_valid = create_habit(
            user=self.user,
            quiet_start=time(22, 0),
            quiet_end=time(6, 0),
        )
        self.assertEqual(overnight_valid.quiet_start, time(22, 0))

    def test_auto_cleanup_of_unused_fields_persists_in_db(self) -> None:
        habit = Habit(
            user=self.user,
            title="Очистка полей",
            repeat_type=Habit.RepeatType.FROM_COMPLETION,
            repeat_interval=2,
            repeat_unit=Habit.TimeUnit.DAYS,
            quota_unit=Habit.QuotaUnit.WEEK,
            weekdays_mask="1,3",
            month_days_mask="1,15",
            anchor_time=time(9, 0),
            measure_unit="   ",
            target_value=Decimal("10.00"),
        )
        habit.full_clean()
        habit.save()

        reloaded = Habit.objects.get(pk=habit.pk)
        self.assertEqual(reloaded.quota_unit, "")
        self.assertEqual(reloaded.weekdays_mask, "")
        self.assertEqual(reloaded.month_days_mask, "")
        self.assertIsNone(reloaded.anchor_time)
        self.assertEqual(reloaded.measure_unit, "")
        self.assertIsNone(reloaded.target_value)


class HabitLogAndConstraintsTests(TestCase):
    def setUp(self) -> None:
        self.user = create_user()
        self.habit = create_habit(user=self.user, measure_unit="км", target_value=Decimal("5.00"))
        self.plain_habit = create_habit(user=self.user)

    def test_habit_log_validation_rules(self) -> None:
        log_no_unit = HabitLog(
            habit=self.plain_habit,
            date=date(2026, 5, 10),
            status=HabitLog.Status.DONE,
            value=Decimal("1.00"),
        )
        log_fluct_with_value = HabitLog(
            habit=self.habit,
            date=date(2026, 5, 10),
            status=HabitLog.Status.FLUCTUATION,
            value=Decimal("2.00"),
        )
        log_negative = HabitLog(
            habit=self.habit,
            date=date(2026, 5, 10),
            status=HabitLog.Status.DONE,
            value=Decimal("-1.00"),
        )
        for log in (log_no_unit, log_fluct_with_value, log_negative):
            with self.assertRaises(ValidationError):
                log.full_clean()

    def test_unique_constraints_raise_integrity_error(self) -> None:
        target = date(2026, 5, 10)
        HabitLog.objects.create(habit=self.plain_habit, date=target, status=HabitLog.Status.DONE)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                HabitLog.objects.create(habit=self.plain_habit, date=target, status=HabitLog.Status.DONE)

        subtask = create_subtask(habit=self.plain_habit)
        SubtaskCompletion.objects.create(subtask=subtask, date=target)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SubtaskCompletion.objects.create(subtask=subtask, date=target)
