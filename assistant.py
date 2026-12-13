from models import Habit
from submodes.core import build_core_context, pick_core_phrase
from submodes.inertia import pick_inertia_phrase
from submodes.quantum_leap import QUANTUM_LEAP_PHRASE

def build_priority_message(
    habits: list[Habit],
    completed_ids: set[int],
    quantum_leap_ids: set[int],
    inertia_ids: set[int],
    step_index: int = 0,
) -> str:
    core_context = build_core_context(habits, completed_ids)
    pending_core = core_context["pending_core"]
    non_core_done = [
        habit
        for habit in habits
        if habit.id in completed_ids and not habit.is_core
    ]
    if pending_core and (non_core_done or quantum_leap_ids):
        focus_title = pending_core[0]
        return f"Главное сейчас — «{focus_title}». {pick_core_phrase(step_index)}"
    if pending_core:
        return pick_core_phrase(step_index)
    if quantum_leap_ids:
        return QUANTUM_LEAP_PHRASE
    if inertia_ids:
        return pick_inertia_phrase(step_index)
    return "Спокойный ритм: выбери следующий маленький квант."
