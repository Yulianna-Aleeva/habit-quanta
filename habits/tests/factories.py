from typing import Any
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractBaseUser

from habits.models import Habit, Reward, SubTask

User = get_user_model()


def create_user(username: str = "", email: str = "", password: str = "test-password-123") -> AbstractBaseUser:
    uid = uuid4().hex[:8]
    actual_username = username or f"user_{uid}"
    actual_email = email or f"{actual_username}@example.com"
    return User.objects.create_user(username=actual_username, email=actual_email, password=password)


def create_habit(user: AbstractBaseUser | None = None, commit: bool = True, **overrides: Any) -> Habit:
    owner = user or (create_user() if commit else User(username=f"mem_{uuid4().hex[:8]}"))
    defaults: dict[str, Any] = {
        "user": owner,
        "title": "Тестовая привычка",
        "section": Habit.Section.REACTOR,
        "mode": Habit.Mode.NONE,
        "repeat_type": Habit.RepeatType.CYCLIC,
        "repeat_interval": 1,
        "repeat_unit": Habit.TimeUnit.DAYS,
    }
    defaults.update(overrides)
    habit = Habit(**defaults)
    habit.full_clean(exclude=["user"] if not commit else None)
    if commit:
        habit.save()
    return habit


def create_subtask(habit: Habit, commit: bool = True, **overrides: Any) -> SubTask:
    defaults: dict[str, Any] = {
        "habit": habit,
        "title": "Шаг чеклиста",
        "order": 1,
    }
    defaults.update(overrides)
    subtask = SubTask(**defaults)
    subtask.full_clean()
    if commit:
        subtask.save()
    return subtask


def create_reward(habit: Habit, commit: bool = True, **overrides: Any) -> Reward:
    defaults: dict[str, Any] = {
        "habit": habit,
        "title": "Заслуженная награда",
    }
    defaults.update(overrides)
    reward = Reward(**defaults)
    reward.full_clean()
    if commit:
        reward.save()
    return reward
