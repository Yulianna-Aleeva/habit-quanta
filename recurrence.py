import calendar
from datetime import date, datetime, time, timedelta
from typing import Optional

from models import QuietWindow, RecurrenceRule


def apply_quiet_window(moment: datetime, window: Optional[QuietWindow]) -> datetime:
    if window is None:
        return moment
    current = moment.time()
    if window.start == window.end:
        return moment
    if window.start < window.end:
        if window.start <= current < window.end:
            return datetime.combine(moment.date(), window.end)
        return moment
    if current >= window.start:
        return datetime.combine(moment.date() + timedelta(days=1), window.end)
    if current < window.end:
        return datetime.combine(moment.date(), window.end)
    return moment


def _step_delta(value: int, unit: str) -> timedelta:
    if unit == "hour":
        return timedelta(hours=value)
    if unit == "week":
        return timedelta(weeks=value)
    return timedelta(days=value)


def _add_months(moment: datetime, months: int) -> datetime:
    total = (moment.year * 12 + (moment.month - 1)) + months
    year, month_index = divmod(total, 12)
    month = month_index + 1
    last_day = calendar.monthrange(year, month)[1]
    return moment.replace(year=year, month=month, day=min(moment.day, last_day))


def _next_from_completion(reference: datetime, rule: RecurrenceRule) -> datetime:
    if rule.interval_unit == "month":
        candidate = _add_months(reference, rule.interval_value)
    elif rule.interval_unit == "year":
        candidate = _add_months(reference, rule.interval_value * 12)
    else:
        candidate = reference + _step_delta(rule.interval_value, rule.interval_unit)
    return apply_quiet_window(candidate, rule.quiet_window)


def _next_cyclic(reference: datetime, rule: RecurrenceRule) -> datetime:
    base_time = rule.anchor_time or reference.time()
    candidate = datetime.combine(reference.date(), base_time)
    if rule.interval_unit == "month":
        while candidate <= reference:
            candidate = _add_months(candidate, rule.interval_value)
    elif rule.interval_unit == "year":
        while candidate <= reference:
            candidate = _add_months(candidate, rule.interval_value * 12)
    else:
        step = _step_delta(rule.interval_value, rule.interval_unit)
        while candidate <= reference:
            candidate += step
    return apply_quiet_window(candidate, rule.quiet_window)


def _next_alternating(reference: datetime, rule: RecurrenceRule, start_date: date) -> datetime:
    cycle = max(1, rule.active_days + rule.rest_days)
    base_time = rule.anchor_time or time(9, 0)
    day_offset = max(0, (reference.date() - start_date).days)
    for shift in range(cycle + 1):
        target_day = start_date + timedelta(days=day_offset + shift)
        position = (day_offset + shift) % cycle
        if position < rule.active_days:
            candidate = datetime.combine(target_day, base_time)
            if candidate > reference:
                return apply_quiet_window(candidate, rule.quiet_window)
    fallback = datetime.combine(reference.date() + timedelta(days=1), base_time)
    return apply_quiet_window(fallback, rule.quiet_window)


def _next_specific_day(reference: datetime, rule: RecurrenceRule) -> datetime:
    base_time = rule.anchor_time or time(9, 0)
    for shift in range(0, 367):
        day = reference.date() + timedelta(days=shift)
        matches_weekday = bool(rule.weekdays) and day.isoweekday() in rule.weekdays
        matches_month_day = bool(rule.month_days) and day.day in rule.month_days
        if matches_weekday or matches_month_day:
            candidate = datetime.combine(day, base_time)
            if candidate > reference:
                return apply_quiet_window(candidate, rule.quiet_window)
    return apply_quiet_window(reference + timedelta(days=1), rule.quiet_window)


def next_occurrence(
    reference: datetime,
    rule: RecurrenceRule,
    start_date: Optional[date] = None,
) -> datetime:
    if rule.kind == "from_completion":
        return _next_from_completion(reference, rule)
    if rule.kind == "cyclic":
        return _next_cyclic(reference, rule)
    if rule.kind == "alternating_days":
        return _next_alternating(reference, rule, start_date or reference.date())
    if rule.kind == "specific_days":
        return _next_specific_day(reference, rule)
    return _next_from_completion(reference, rule)


def is_period_quota_met(completed_count: int, rule: RecurrenceRule) -> bool:
    return completed_count >= max(1, rule.target_count)
