from habits.modes import calculate_cycle_progress


def get_half_life_status(streak: int, period_days: int | None) -> dict[str, int | float]:
    progress = calculate_cycle_progress(streak, period_days)
    assert period_days is not None
    remaining_days = max(0, period_days - streak)
    return {
        "remaining_days": remaining_days,
        "decay_progress": progress,
    }
