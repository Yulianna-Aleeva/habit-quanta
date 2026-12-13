from datetime import time

from models import Habit


def _step_sort_key(habit: Habit) -> tuple[int, time, float]:
    has_time = 0 if habit.scheduled_time is not None else 1
    step_time = habit.scheduled_time or time.max
    return (has_time, step_time, habit.created_at.timestamp())


def get_chain_steps(habits: list[Habit], parent_id: int) -> list[Habit]:
    steps = [item for item in habits if item.chain_parent_id == parent_id]
    return sorted(steps, key=_step_sort_key)


def get_available_steps(
    habits: list[Habit],
    parent_id: int,
    completed_ids: set[int],
    order_mode: str,
) -> list[Habit]:
    pending = [
        step
        for step in get_chain_steps(habits, parent_id)
        if step.id not in completed_ids
    ]
    if order_mode == "sequential":
        return pending[:1]
    return pending
