from datetime import datetime, timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractBaseUser
from django.db import IntegrityError
from django.db.models import Case, DateTimeField, F, IntegerField, Q, Value, When
from django.utils import timezone

from users.models import PinLock


class PinLockedError(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        minutes = max(1, (retry_after + 59) // 60)
        super().__init__(f"Слишком много попыток. Повторите через {minutes} мин.")


def hash_pin(raw_pin: str) -> str:
    return make_password(raw_pin) if raw_pin else ""


def _get_or_create_pin_lock(user: AbstractBaseUser, scope: str) -> PinLock:
    try:
        lock, _ = PinLock.objects.get_or_create(user=user, scope=scope)
        return lock
    except IntegrityError:
        return PinLock.objects.get(user=user, scope=scope)


def _raise_if_locked(lock: PinLock, now: datetime) -> None:
    if lock.locked_until and lock.locked_until > now:
        retry_after = max(1, int((lock.locked_until - now).total_seconds()))
        raise PinLockedError(retry_after=retry_after)


def verify_scoped_pin(user: AbstractBaseUser, scope: str, raw_pin: str, pin_hash: str) -> bool:
    if not pin_hash:
        return True

    lock = _get_or_create_pin_lock(user, scope)
    now = timezone.now()
    _raise_if_locked(lock, now)

    if check_password(raw_pin, pin_hash):
        PinLock.objects.filter(pk=lock.pk).update(failed_attempts=0, locked_until=None)
        return True

    updated = PinLock.objects.filter(
        Q(locked_until__isnull=True) | Q(locked_until__lte=now),
        pk=lock.pk,
    ).update(
        locked_until=Case(
            When(failed_attempts=4, then=Value(now + timedelta(minutes=5))),
            When(failed_attempts=5, then=Value(now + timedelta(minutes=10))),
            When(failed_attempts=6, then=Value(now + timedelta(minutes=15))),
            When(failed_attempts__gte=7, then=Value(now + timedelta(minutes=30))),
            default=Value(None),
            output_field=DateTimeField(null=True),
        ),
        failed_attempts=Case(
            When(failed_attempts__gte=7, then=Value(0)),
            default=F("failed_attempts") + 1,
            output_field=IntegerField(),
        ),
    )

    if updated == 0:
        lock.refresh_from_db(fields=["locked_until"])
        _raise_if_locked(lock, now)

    return False


def reset_pin_locks_by_password(user: AbstractBaseUser, raw_password: str) -> bool:
    if not user.check_password(raw_password):
        return False
    PinLock.objects.filter(user=user).update(failed_attempts=0, locked_until=None)
    return True
