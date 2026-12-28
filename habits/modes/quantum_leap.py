from habits.modes import calculate_cycle_progress

QUANTUM_LEAP_THRESHOLD = 0.70


def should_unlock_quantum_leap(streak: int, period_days: int | None, is_already_unlocked: bool) -> bool:
    if is_already_unlocked or period_days is None or period_days <= 0:
        return False
    return calculate_cycle_progress(streak, period_days) >= QUANTUM_LEAP_THRESHOLD
