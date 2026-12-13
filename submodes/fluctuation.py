from config import PALETTE
from models import Habit, HabitLog

def is_fluctuation_allowed(mode: str) -> bool:
    return mode != "boiling_point"

def apply_fluctuation_defaults(habit: Habit) -> Habit:
    if not is_fluctuation_allowed(habit.mode):
        habit.fluctuation_enabled = False
    elif habit.mode == "precession":
        habit.fluctuation_enabled = True
    return habit

def count_preserved_streak(habit: Habit, logs: list[HabitLog], reset_on_deviation: bool = False) -> int:
    streak = 0
    for item in logs:
        if item.status == "done":
            streak += 1
        elif item.status == "fluctuation":
            if not habit.fluctuation_enabled or reset_on_deviation:
                streak = 0
        else:
            streak = 0
    return streak

def fluctuation_card_color() -> str:
    return PALETTE["fluctuation"]
