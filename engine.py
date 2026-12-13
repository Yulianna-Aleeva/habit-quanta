from datetime import datetime, time
from typing import Optional

from assistant import build_priority_message
from config import PALETTE
from models import Habit, HabitLog, UserProfile
from modes.boiling_point import configure_boiling_point, unlocked_milestones
from modes.chain_reaction import get_available_steps
from modes.half_life import counts_toward_half_life
from modes.impulse import is_visible_in_calendar
from modes.precession import configure_precession
from recurrence import next_occurrence
from security import verify_pin
from storage import Storage
from submodes.fluctuation import apply_fluctuation_defaults, count_preserved_streak
from submodes.inertia import is_inertia_active
from submodes.quantum_leap import is_quantum_leap

def _time_sort_key(habit: Habit) -> tuple[time, float]:
    return (habit.scheduled_time or time.max, habit.created_at.timestamp())

class HabitEngine:
    def __init__(self, storage: Optional[Storage] = None) -> None:
        self.storage = storage or Storage()

    def check_app_pin(self, pin: str) -> bool:
        profile = self.storage.load_profile()
        return verify_pin(pin, profile.app_pin_hash)

    def create_habit(self, habit: Habit) -> int:
        if habit.mode == "precession":
            configure_precession(habit)
        elif habit.mode == "boiling_point":
            configure_boiling_point(habit)
        apply_fluctuation_defaults(habit)
        return self.storage.save_habit(habit)

    def record_action(
        self,
        habit: Habit,
        status: str,
        value: float = 1.0,
        moment: Optional[datetime] = None,
    ) -> Optional[datetime]:
        if habit.id is None:
            raise ValueError("Привычка должна быть сохранена перед отметкой")
        timestamp = moment or datetime.now()
        self.storage.add_log(
            HabitLog(
                id=None,
                habit_id=habit.id,
                logged_at=timestamp,
                status=status,
                value=value,
            )
        )
        if habit.mode == "half_life" and not counts_toward_half_life(habit, status):
            return None
        return next_occurrence(timestamp, habit.recurrence, habit.created_at.date())

    def build_calendar_feed(
        self,
        profile: Optional[UserProfile] = None,
    ) -> list[Habit]:
        active_profile = profile or self.storage.load_profile()
        visible = [item for item in self.storage.list_habits() if is_visible_in_calendar(item)]
        timed = sorted(
            [item for item in visible if item.scheduled_time is not None],
            key=_time_sort_key,
        )
        all_day = sorted(
            [item for item in visible if item.scheduled_time is None],
            key=lambda item: item.created_at.timestamp(),
        )
        if active_profile.all_day_mode == "top":
            return all_day + timed
        if active_profile.all_day_mode == "bottom":
            return timed + all_day
        limit = max(0, active_profile.all_day_limit)
        return all_day[:limit] + timed + all_day[limit:]

    def card_color(self, status: str, quantum_leap: bool = False) -> str:
        if quantum_leap:
            return PALETTE["quantum_leap"]
        if status == "fluctuation":
            return PALETTE["fluctuation"]
        if status == "done":
            return PALETTE["completed"]
        return PALETTE["card"]

    def summarize_state(
        self,
        cycle_length: int = 7,
        elapsed_ratio: float = 1.0,
        step_index: int = 0,
    ) -> dict[str, object]:
        habits = self.storage.list_habits()
        habit_ids = [item.id for item in habits if item.id is not None]
        logs_map = self.storage.list_logs_for_habits(habit_ids)
        completed_ids: set[int] = set()
        inertia_ids: set[int] = set()
        quantum_leap_ids: set[int] = set()
        streaks: dict[int, int] = {}
        milestones_map: dict[int, list[object]] = {}
        for habit in habits:
            if habit.id is None:
                continue
            logs = logs_map.get(habit.id, [])
            done_total = sum(item.value for item in logs if item.status == "done")
            if done_total >= habit.target_value and habit.target_value > 0:
                completed_ids.add(habit.id)
            if is_inertia_active(habit, logs, cycle_length):
                inertia_ids.add(habit.id)
            if is_quantum_leap(habit, done_total, elapsed_ratio):
                quantum_leap_ids.add(habit.id)
            streaks[habit.id] = count_preserved_streak(habit, logs)
            if habit.mode == "boiling_point":
                milestones_map[habit.id] = unlocked_milestones(habit, done_total)
        message = build_priority_message(
            habits,
            completed_ids,
            quantum_leap_ids,
            inertia_ids,
            step_index=step_index,
        )
        return {
            "completed_ids": completed_ids,
            "inertia_ids": inertia_ids,
            "quantum_leap_ids": quantum_leap_ids,
            "streaks": streaks,
            "milestones": milestones_map,
            "assistant_message": message,
        }

    def available_chain_steps(
        self,
        parent_id: int,
        completed_ids: set[int],
        order_mode: str,
    ) -> list[Habit]:
        return get_available_steps(
            self.storage.list_habits("reactor"),
            parent_id,
            completed_ids,
            order_mode,
        )
