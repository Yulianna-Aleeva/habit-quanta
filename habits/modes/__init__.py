def calculate_cycle_progress(streak: int, period_days: int | None) -> float:
    if period_days is None or period_days <= 0:
        raise ValueError("Длительность цикла должна быть положительным числом.")
    return streak / period_days
