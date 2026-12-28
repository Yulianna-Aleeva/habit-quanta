from habits.models import Habit


def can_apply_fluctuation(habit: Habit) -> bool:
    if habit.mode == Habit.Mode.BOILING:
        return False
    return habit.is_fluctuation


def evaluate_fluctuation_streak(current_streak: int, allowed: bool) -> int:
    return current_streak if allowed else 0
