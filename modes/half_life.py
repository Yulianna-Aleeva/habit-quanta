from datetime import date
from typing import Optional

from models import Habit, HabitLog


def remaining_count(habit: Habit, logs: list[HabitLog]) -> Optional[int]:
    if habit.countdown_start_count is None:
        return None
    completed = sum(1 for item in logs if item.status == "done")
    return max(0, habit.countdown_start_count - completed)


def remaining_days(habit: Habit, today: date) -> Optional[int]:
    if habit.countdown_target_date is None:
        return None
    return max(0, (habit.countdown_target_date - today).days)


def counts_toward_half_life(habit: Habit, status: str) -> bool:
    if status == "fluctuation":
        return False
    if status == "done":
        return True
    return not habit.fluctuation_enabled
