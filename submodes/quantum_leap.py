from config import PALETTE, QUANTUM_LEAP_RATIO
from models import Habit

QUANTUM_LEAP_PHRASE = "Ты и так уже всё сделал, но и не расслабляйся!"

def is_quantum_leap(
    habit: Habit,
    completed_value: float,
    elapsed_ratio: float,
) -> bool:
    if not habit.quantum_leap_enabled or habit.target_value <= 0:
        return False
    return completed_value >= habit.target_value and elapsed_ratio <= QUANTUM_LEAP_RATIO

def quantum_leap_message(triggered: bool) -> str:
    return QUANTUM_LEAP_PHRASE if triggered else ""

def quantum_leap_card_color() -> str:
    return PALETTE["quantum_leap"]
