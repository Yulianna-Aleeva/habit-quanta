from models import Habit

CORE_PROMPTS = (
    "Сначала главное: маленький шаг в ключевой привычке задаёт тон всему дню.",
    "Мелкие дела подождут — вернись к опоре, которую ты выбрал как Ядро.",
    "Не нужно идеально: достаточно одного спокойного касания важной привычки.",
    "Ты уже в движении — направь часть этого импульса на главное.",
)

def filter_core_habits(habits: list[Habit]) -> list[Habit]:
    return [habit for habit in habits if habit.is_core]

def pick_core_phrase(index: int) -> str:
    return CORE_PROMPTS[index % len(CORE_PROMPTS)]

def build_core_context(habits: list[Habit], completed_ids: set[int]) -> dict[str, object]:
    core_habits = filter_core_habits(habits)
    pending_core = [habit.title for habit in core_habits if habit.id not in completed_ids]
    return {
        "core_total": len(core_habits),
        "pending_core": pending_core,
        "needs_focus": bool(pending_core),
    }
