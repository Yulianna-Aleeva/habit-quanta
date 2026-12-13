from models import Habit, RewardMilestone


def configure_boiling_point(habit: Habit) -> Habit:
    habit.section = "reactor"
    habit.mode = "boiling_point"
    habit.fluctuation_enabled = False
    return habit


def unlocked_milestones(habit: Habit, current_value: float) -> list[RewardMilestone]:
    if habit.target_value <= 0:
        return []
    return [
        milestone
        for milestone in habit.milestones
        if current_value * milestone.denominator >= habit.target_value * milestone.numerator
    ]


def is_main_reward_unlocked(habit: Habit, current_value: float) -> bool:
    return habit.target_value > 0 and current_value >= habit.target_value
