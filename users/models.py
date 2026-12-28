from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    class Gender(models.TextChoices):
        FEMALE = "female", "Женский"
        MALE = "male", "Мужской"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    gender = models.CharField(
        max_length=8,
        choices=Gender.choices,
        default=Gender.FEMALE,
        verbose_name="Пол",
    )
    gate_pin_hash = models.CharField(max_length=138, blank=True, default="", verbose_name="PIN-код приложения")
    impulse_pin_hash = models.CharField(max_length=138, blank=True, default="", verbose_name="PIN-код Импульса")
    impulse_visible = models.BooleanField(default=False, verbose_name="Показывать Импульс в календаре")


class PinLock(models.Model):
    class Scope(models.TextChoices):
        GATE = "gate", "Врата"
        IMPULSE = "impulse", "Импульс"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pin_locks",
    )
    scope = models.CharField(max_length=8, choices=Scope.choices, verbose_name="Зона защиты")
    failed_attempts = models.PositiveSmallIntegerField(default=0, verbose_name="Неудачные попытки")
    locked_until = models.DateTimeField(null=True, blank=True, verbose_name="Блокировка до")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "scope"], name="unique_user_pin_scope"),
        ]
