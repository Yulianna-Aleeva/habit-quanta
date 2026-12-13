from config import PALETTE
from models import Habit, HabitLog

INERTIA_PHRASES = (
    "Ритм уже держит тебя сам — просто коснись следующего шага.",
    "Чистая инерция: движение стало привычным и лёгким.",
    "Второй круг идёт как по маслу — золотая отметка твоя.",
)

def is_inertia_active(habit: Habit, logs: list[HabitLog], cycle_length: int) -> bool:
    if not habit.inertia_enabled:
        return False
    required = max(1, cycle_length)
    done_count = sum(1 for item in logs if item.status == "done")
    return done_count >= required and all(item.status == "done" for item in logs[:required])

def pick_inertia_phrase(index: int) -> str:
    return INERTIA_PHRASES[index % len(INERTIA_PHRASES)]

def inertia_accent_color() -> str:
    return PALETTE["accent"]
