def should_activate_inertia(streak: int, period_days: int | None) -> bool:
    if period_days is None or period_days <= 0:
        return False
    return streak >= period_days
