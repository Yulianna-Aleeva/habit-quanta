from habits.modes import calculate_cycle_progress

BOILING_POINT_THRESHOLD = 1.00


def should_unlock_boiling_point(streak: int, period_days: int | None, is_already_unlocked: bool) -> bool:
    if is_already_unlocked or period_days is None or period_days <= 0:
        return False
    return calculate_cycle_progress(streak, period_days) >= BOILING_POINT_THRESHOLD
