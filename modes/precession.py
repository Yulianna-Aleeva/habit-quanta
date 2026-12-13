from models import Habit, HabitLog


def configure_precession(habit: Habit) -> Habit:
    habit.section = "reactor"
    habit.mode = "precession"
    habit.fluctuation_enabled = True
    return habit


def is_full_cycle_completed(logs: list[HabitLog], cycle_length: int) -> bool:
    required = max(1, cycle_length)
    recent = logs[-required:]
    return len(recent) == required and all(item.status == "done" for item in recent)
