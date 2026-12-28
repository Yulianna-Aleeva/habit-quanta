import calendar
from datetime import date, datetime, time, timedelta

from habits.models import Habit


def _add_months(base_date: date, months: int) -> date:
    total_months = base_date.year * 12 + (base_date.month - 1) + months
    year = total_months // 12
    month = total_months % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(base_date.day, last_day))


def _step_interval(base_date: date, interval: int, unit: str) -> date:
    if unit == Habit.TimeUnit.DAYS:
        return base_date + timedelta(days=interval)
    if unit == Habit.TimeUnit.WEEKS:
        return base_date + timedelta(weeks=interval)
    if unit == Habit.TimeUnit.MONTHS:
        return _add_months(base_date, interval)
    if unit == Habit.TimeUnit.YEARS:
        return _add_months(base_date, interval * 12)
    raise ValueError(f"Неподдерживаемая единица интервала: {unit}")


def _parse_mask_set(mask: str) -> set[int]:
    return {int(part.strip()) for part in mask.split(",") if part.strip()}


def _next_weekday(after_date: date, mask: str) -> date:
    allowed = _parse_mask_set(mask)
    for offset in range(1, 8):
        candidate = after_date + timedelta(days=offset)
        if candidate.isoweekday() in allowed:
            return candidate
    raise ValueError("Пустая маска дней недели.")


def _next_month_day(after_date: date, mask: str) -> date:
    allowed = _parse_mask_set(mask)
    if not allowed:
        raise ValueError("Пустая маска чисел месяца.")
    candidate = after_date + timedelta(days=1)
    for _ in range(1461):
        if candidate.day in allowed:
            return candidate
        candidate += timedelta(days=1)
    raise ValueError("Не удалось найти ближайшую дату по маске месяца.")


def _next_quota_period_start(after_date: date, quota_unit: str) -> date:
    if quota_unit == Habit.QuotaUnit.DAY:
        return after_date + timedelta(days=1)
    if quota_unit == Habit.QuotaUnit.WEEK:
        days_until_monday = 8 - after_date.isoweekday()
        return after_date + timedelta(days=days_until_monday)
    if quota_unit == Habit.QuotaUnit.MONTH:
        first_of_month = after_date.replace(day=1)
        return _add_months(first_of_month, 1)
    if quota_unit == Habit.QuotaUnit.YEAR:
        return date(after_date.year + 1, 1, 1)
    raise ValueError(f"Неподдерживаемый период квоты: {quota_unit}")


def apply_quiet_window(dt: datetime, quiet_start: time | None, quiet_end: time | None) -> datetime:
    if quiet_start is None or quiet_end is None:
        return dt

    current_time = dt.timetz().replace(tzinfo=None)

    if quiet_start < quiet_end:
        if quiet_start <= current_time < quiet_end:
            return dt.replace(hour=quiet_end.hour, minute=quiet_end.minute, second=0, microsecond=0)
        return dt

    if current_time >= quiet_start or current_time < quiet_end:
        target_date = dt.date() + timedelta(days=1) if current_time >= quiet_start else dt.date()
        return datetime.combine(target_date, quiet_end, tzinfo=dt.tzinfo)

    return dt


def calculate_next_due_date(habit: Habit, action_date: date) -> date:
    rest = timedelta(days=habit.rest_days)

    if habit.repeat_type == Habit.RepeatType.FROM_COMPLETION:
        return _step_interval(action_date, habit.repeat_interval, habit.repeat_unit) + rest

    if habit.repeat_type == Habit.RepeatType.CYCLIC:
        anchor = habit.next_due_date or action_date
        next_date = _step_interval(anchor, habit.repeat_interval, habit.repeat_unit)
        while next_date <= action_date:
            next_date = _step_interval(next_date, habit.repeat_interval, habit.repeat_unit)
        return next_date

    if habit.repeat_type == Habit.RepeatType.WEEKDAYS:
        return _next_weekday(action_date, habit.weekdays_mask)

    if habit.repeat_type == Habit.RepeatType.MONTH_DAYS:
        return _next_month_day(action_date, habit.month_days_mask)

    if habit.repeat_type == Habit.RepeatType.QUOTA:
        return _next_quota_period_start(action_date, habit.quota_unit) + rest

    raise ValueError(f"Неизвестный тип повтора: {habit.repeat_type}")


def is_scheduled_for_date(habit: Habit, target_date: date) -> bool:
    if not habit.is_active:
        return False

    if habit.repeat_type == Habit.RepeatType.FROM_COMPLETION:
        return habit.next_due_date == target_date

    if habit.repeat_type == Habit.RepeatType.QUOTA:
        return habit.next_due_date is None or target_date < habit.next_due_date

    if habit.repeat_type == Habit.RepeatType.WEEKDAYS:
        return target_date.isoweekday() in _parse_mask_set(habit.weekdays_mask)

    if habit.repeat_type == Habit.RepeatType.MONTH_DAYS:
        return target_date.day in _parse_mask_set(habit.month_days_mask)

    if habit.repeat_type == Habit.RepeatType.CYCLIC:
        return habit.next_due_date == target_date

    return False


def compute_initial_due_date(habit: Habit, created_date: date) -> date | None:
    if habit.repeat_type == Habit.RepeatType.FROM_COMPLETION:
        return None

    if habit.repeat_type == Habit.RepeatType.CYCLIC:
        return created_date

    if habit.repeat_type in (Habit.RepeatType.WEEKDAYS, Habit.RepeatType.MONTH_DAYS):
        if is_scheduled_for_date(habit, created_date):
            return created_date
        return calculate_next_due_date(habit, created_date)

    if habit.repeat_type == Habit.RepeatType.QUOTA:
        return calculate_next_due_date(habit, created_date)

    raise ValueError(f"Неизвестный тип повтора: {habit.repeat_type}")
