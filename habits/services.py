from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from habits.models import Habit, HabitLog, Reward, SubTask, SubtaskCompletion
from habits.modes.boiling_point import should_unlock_boiling_point
from habits.modes.fluctuation import can_apply_fluctuation
from habits.modes.inertia import should_activate_inertia
from habits.modes.quantum_leap import should_unlock_quantum_leap
from habits.repeats import calculate_next_due_date


def _validate_today(action_date: date) -> None:
    if action_date != timezone.localdate():
        raise ValidationError("Отметку можно поставить только за сегодняшний день.")


def _validate_daily_norm(habit: Habit, value: Decimal | None) -> None:
    if not habit.measure_unit:
        if value is not None:
            raise ValidationError("У привычки нет единицы измерения — значение запрещено.")
        return

    if value is None:
        raise ValidationError(f"Укажите значение в единицах «{habit.measure_unit}».")

    if habit.target_value is not None:
        if value < habit.target_value:
            raise ValidationError(
                f"Норма дня не выполнена: {value} из {habit.target_value} {habit.measure_unit}."
            )
    elif value <= Decimal("0.00"):
        raise ValidationError(f"Значение должно быть больше 0 {habit.measure_unit}.")


def _get_quota_period_start(action_date: date, quota_unit: str) -> date:
    if quota_unit == Habit.QuotaUnit.DAY:
        return action_date
    if quota_unit == Habit.QuotaUnit.WEEK:
        return action_date - timedelta(days=action_date.weekday())
    if quota_unit == Habit.QuotaUnit.MONTH:
        return action_date.replace(day=1)
    if quota_unit == Habit.QuotaUnit.YEAR:
        return date(action_date.year, 1, 1)
    raise ValueError(f"Неподдерживаемый период квоты: {quota_unit}")


def _is_quota_period_completed(habit: Habit, action_date: date) -> bool:
    period_start = _get_quota_period_start(action_date, habit.quota_unit)
    done_count = HabitLog.objects.filter(
        habit=habit,
        status=HabitLog.Status.DONE,
        date__gte=period_start,
        date__lte=action_date,
    ).count()
    return done_count >= habit.repeat_interval


def _unlock_reward_if_ready(habit: Habit) -> None:
    reward = Reward.objects.filter(habit=habit).first()
    if reward is None or reward.is_unlocked:
        return

    should_unlock = False
    if habit.is_quantum_leap:
        should_unlock = should_unlock_quantum_leap(habit.streak, habit.period_days, reward.is_unlocked)
    elif habit.mode == Habit.Mode.BOILING:
        should_unlock = should_unlock_boiling_point(habit.streak, habit.period_days, reward.is_unlocked)

    if should_unlock:
        reward.is_unlocked = True
        reward.unlocked_at = timezone.now()
        reward.full_clean()
        reward.save(update_fields=["is_unlocked", "unlocked_at"])


def record_habit_progress(habit: Habit, action_date: date, value: Decimal | None = None) -> HabitLog:
    _validate_today(action_date)

    with transaction.atomic():
        locked_habit = Habit.objects.select_for_update().get(pk=habit.pk)
        _validate_daily_norm(locked_habit, value)

        existing_log = HabitLog.objects.filter(habit=locked_habit, date=action_date).first()
        if existing_log is not None and existing_log.status == HabitLog.Status.DONE:
            existing_log.value = value
            existing_log.full_clean()
            existing_log.save(update_fields=["value"])
            return existing_log

        if existing_log is not None:
            existing_log.status = HabitLog.Status.DONE
            existing_log.value = value
            log = existing_log
        else:
            log = HabitLog(
                habit=locked_habit,
                date=action_date,
                status=HabitLog.Status.DONE,
                value=value,
            )

        log.full_clean()
        log.save()

        should_advance = True
        if locked_habit.repeat_type == Habit.RepeatType.QUOTA:
            should_advance = _is_quota_period_completed(locked_habit, action_date)

        if should_advance:
            locked_habit.streak += 1
            locked_habit.next_due_date = calculate_next_due_date(locked_habit, action_date)
            if not locked_habit.is_inertia and should_activate_inertia(
                locked_habit.streak, locked_habit.period_days
            ):
                locked_habit.is_inertia = True
            locked_habit.full_clean()
            locked_habit.save(update_fields=["streak", "next_due_date", "is_inertia", "updated_at"])
            _unlock_reward_if_ready(locked_habit)

        return log


def record_fluctuation(habit: Habit, action_date: date) -> HabitLog:
    _validate_today(action_date)

    with transaction.atomic():
        locked_habit = Habit.objects.select_for_update().get(pk=habit.pk)
        if not can_apply_fluctuation(locked_habit):
            raise ValidationError("Для этой привычки подрежим «Флуктуация» отключён.")

        existing_log = HabitLog.objects.filter(habit=locked_habit, date=action_date).first()
        if existing_log is not None:
            if existing_log.status == HabitLog.Status.DONE:
                raise ValidationError("Нельзя заменить выполненную отметку на флуктуацию.")
            return existing_log

        log = HabitLog(
            habit=locked_habit,
            date=action_date,
            status=HabitLog.Status.FLUCTUATION,
            value=None,
        )
        log.full_clean()
        log.save()
        return log


def toggle_subtask_completion(subtask: SubTask, action_date: date) -> bool:
    _validate_today(action_date)
    deleted_count, _ = SubtaskCompletion.objects.filter(subtask=subtask, date=action_date).delete()
    if deleted_count > 0:
        return False
    completion = SubtaskCompletion(subtask=subtask, date=action_date)
    completion.full_clean()
    completion.save()
    return True
