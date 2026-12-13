from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Optional


@dataclass(frozen=True)
class QuietWindow:
    start: time
    end: time


@dataclass(frozen=True)
class RecurrenceRule:
    kind: str
    interval_value: int = 1
    interval_unit: str = "day"
    active_days: int = 1
    rest_days: int = 0
    weekdays: tuple[int, ...] = ()
    month_days: tuple[int, ...] = ()
    target_count: int = 1
    period_unit: str = "week"
    anchor_time: Optional[time] = None
    quiet_window: Optional[QuietWindow] = None


@dataclass(frozen=True)
class RewardMilestone:
    numerator: int
    denominator: int
    title: str
    image_paths: tuple[str, ...] = ()

    @property
    def ratio(self) -> float:
        return self.numerator / self.denominator


@dataclass
class Habit:
    id: Optional[int]
    title: str
    section: str
    mode: str
    recurrence: RecurrenceRule
    unit: str = "bool"
    target_value: float = 1.0
    scheduled_time: Optional[time] = None
    created_at: datetime = field(default_factory=datetime.now)
    is_core: bool = False
    fluctuation_enabled: bool = False
    inertia_enabled: bool = True
    quantum_leap_enabled: bool = False
    is_protected: bool = False
    show_in_calendar: bool = False
    chain_order_mode: str = "sequential"
    chain_parent_id: Optional[int] = None
    countdown_start_count: Optional[int] = None
    countdown_target_date: Optional[date] = None
    reward_title: str = ""
    reward_images: tuple[str, ...] = ()
    milestones: tuple[RewardMilestone, ...] = ()


@dataclass(frozen=True)
class HabitLog:
    id: Optional[int]
    habit_id: int
    logged_at: datetime
    status: str
    value: float = 1.0


@dataclass
class UserProfile:
    avatar_index: int = 1
    impulse_gender: str = "female"
    all_day_mode: str = "top_n"
    all_day_limit: int = 3
    app_pin_hash: Optional[str] = None
    impulse_pin_hash: Optional[str] = None
