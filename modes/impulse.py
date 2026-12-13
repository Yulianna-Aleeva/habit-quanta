from pathlib import Path
from typing import Optional

from config import IMPULSE_BACKGROUNDS
from models import Habit, UserProfile
from security import hash_pin, verify_pin


def unlock_impulse(profile: UserProfile, pin: str) -> bool:
    return verify_pin(pin, profile.impulse_pin_hash)


def set_impulse_pin(profile: UserProfile, pin: Optional[str]) -> UserProfile:
    profile.impulse_pin_hash = hash_pin(pin) if pin is not None else None
    return profile


def get_impulse_background(profile: UserProfile) -> Path:
    return IMPULSE_BACKGROUNDS.get(profile.impulse_gender, IMPULSE_BACKGROUNDS["female"])


def is_visible_in_calendar(habit: Habit) -> bool:
    if habit.is_protected:
        return habit.show_in_calendar
    return True
