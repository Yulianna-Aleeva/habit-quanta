import math
from datetime import date
from typing import Any

from django.contrib.auth.models import AbstractBaseUser

from coach.phrases import (
    SITUATION_CALM_PRAISE,
    SITUATION_CORE_RETURN,
    SITUATION_FLUCTUATION_SUPPORT,
    SITUATION_NO_HABITS,
    SITUATION_THRESHOLD_PULSE,
    pick_daily_phrase,
)
from habits.models import Habit, HabitLog
from habits.modes.boiling_point import BOILING_POINT_THRESHOLD
from habits.modes.quantum_leap import QUANTUM_LEAP_THRESHOLD
from habits.repeats import is_scheduled_for_date


def _steps_to_threshold(habit: Habit) -> int | None:
    if habit.period_days is None or habit.period_days <= 0:
        return None
    if getattr(habit, "reward", None) is not None and habit.reward.is_unlocked:
        return None

    if habit.is_quantum_leap:
        target_steps = math.ceil(QUANTUM_LEAP_THRESHOLD * habit.period_days)
        return target_steps - habit.streak

    if habit.mode == Habit.Mode.BOILING:
        target_steps = math.ceil(BOILING_POINT_THRESHOLD * habit.period_days)
        return target_steps - habit.streak

    return None


def build_daily_advice(user: AbstractBaseUser, target_date: date) -> dict[str, Any]:
    active_habits = list(
        Habit.objects.filter(user=user, is_active=True)
        .select_related("reward")
        .prefetch_related("subtasks")
    )
    done_ids = set(
        HabitLog.objects.filter(
            habit__user=user,
            date=target_date,
            status=HabitLog.Status.DONE,
        ).values_list("habit_id", flat=True)
    )

    scheduled_habits = [h for h in active_habits if is_scheduled_for_date(h, target_date)]
    core_habits = [h for h in scheduled_habits if h.is_core]
    core_done = sum(1 for h in core_habits if h.id in done_ids)

    uncompleted_core = [h for h in core_habits if h.id not in done_ids]
    overdue_habits = [
        h
        for h in active_habits
        if h.next_due_date is not None and h.next_due_date < target_date and h.id not in done_ids
    ]
    near_threshold = [
        h
        for h in scheduled_habits
        if h.id not in done_ids and _steps_to_threshold(h) in (1, 2)
    ]

    focus_habit: Habit | None = None
    if uncompleted_core:
        focus_habit = uncompleted_core[0]
        situation = SITUATION_CORE_RETURN
    elif overdue_habits:
        focus_habit = overdue_habits[0]
        situation = SITUATION_FLUCTUATION_SUPPORT
    elif near_threshold:
        focus_habit = near_threshold[0]
        situation = SITUATION_THRESHOLD_PULSE
    elif not scheduled_habits:
        situation = SITUATION_NO_HABITS
    else:
        situation = SITUATION_CALM_PRAISE

    return {
        "situation": situation,
        "core_done": core_done,
        "core_total": len(core_habits),
        "focus_habit": focus_habit,
        "advice_text": pick_daily_phrase(situation, user.pk, target_date),
    }
