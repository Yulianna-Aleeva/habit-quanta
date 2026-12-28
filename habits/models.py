from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


def _parse_int_mask(mask: str, min_val: int, max_val: int, field_label: str) -> list[int]:
    parts = [item.strip() for item in mask.split(",") if item.strip()]
    if not parts:
        raise ValidationError(f"Поле «{field_label}» не должно быть пустым.")
    values: list[int] = []
    for part in parts:
        if not (part.isascii() and part.isdigit()):
            raise ValidationError(f"Некорректное значение в поле «{field_label}»: {part}.")
        num = int(part)
        if not (min_val <= num <= max_val):
            raise ValidationError(f"Значения в поле «{field_label}» должны быть от {min_val} до {max_val}.")
        values.append(num)
    if len(values) != len(set(values)):
        raise ValidationError(f"В поле «{field_label}» обнаружены повторяющиеся значения.")
    return values


class Habit(models.Model):
    class Section(models.TextChoices):
        IMPULSE = "impulse", "Импульс"
        REACTOR = "reactor", "Реактор"
        RESONANCE = "resonance", "Резонанс"

    class Mode(models.TextChoices):
        NONE = "none", "Без режима"
        CHAIN = "chain", "Цепная реакция"
        PRECESSION = "precession", "Прецессия"
        HALF_LIFE = "half_life", "Период полураспада"
        BOILING = "boiling", "Точка кипения"

    class RepeatType(models.TextChoices):
        FROM_COMPLETION = "from_completion", "Через N от выполнения"
        CYCLIC = "cyclic", "Циклический (по расписанию)"
        WEEKDAYS = "weekdays", "По дням недели"
        MONTH_DAYS = "month_days", "По числам месяца"
        QUOTA = "quota", "Квота (N раз за период)"

    class TimeUnit(models.TextChoices):
        HOURS = "hours", "Часы"
        DAYS = "days", "Дни"
        WEEKS = "weeks", "Недели"
        MONTHS = "months", "Месяцы"
        YEARS = "years", "Годы"

    class QuotaUnit(models.TextChoices):
        DAY = "day", "День"
        WEEK = "week", "Неделя"
        MONTH = "month", "Месяц"
        YEAR = "year", "Год"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="habits",
        verbose_name="Пользователь",
    )
    title = models.CharField(max_length=150, verbose_name="Название")
    section = models.CharField(
        max_length=12,
        choices=Section.choices,
        default=Section.REACTOR,
        verbose_name="Раздел",
    )
    mode = models.CharField(
        max_length=16,
        choices=Mode.choices,
        default=Mode.NONE,
        verbose_name="Физический режим",
    )

    is_fluctuation = models.BooleanField(default=True, verbose_name="Флуктуация")
    is_core = models.BooleanField(default=False, verbose_name="Ядро")
    is_inertia = models.BooleanField(default=False, verbose_name="Инерция")
    is_quantum_leap = models.BooleanField(default=False, verbose_name="Квантовый скачок")

    repeat_type = models.CharField(
        max_length=18,
        choices=RepeatType.choices,
        default=RepeatType.CYCLIC,
        verbose_name="Тип повтора",
    )
    repeat_interval = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text="Для from_completion и cyclic — периодичность; для quota — количество раз за период.",
        verbose_name="Интервал или квота",
    )
    repeat_unit = models.CharField(
        max_length=8,
        choices=TimeUnit.choices,
        blank=True,
        default=TimeUnit.DAYS,
        verbose_name="Единица интервала",
    )
    quota_unit = models.CharField(
        max_length=8,
        choices=QuotaUnit.choices,
        blank=True,
        default="",
        verbose_name="Период квоты",
    )
    weekdays_mask = models.CharField(
        max_length=31,
        blank=True,
        default="",
        help_text="Номера дней недели по ISO (date.isoweekday): 1 = понедельник … 7 = воскресенье, через запятую.",
        verbose_name="Дни недели",
    )
    month_days_mask = models.CharField(
        max_length=92,
        blank=True,
        default="",
        help_text="Числа месяца от 1 до 31 через запятую.",
        verbose_name="Числа месяца",
    )
    anchor_time = models.TimeField(null=True, blank=True, verbose_name="Время отсчёта")

    quiet_start = models.TimeField(null=True, blank=True, verbose_name="Начало тишины")
    quiet_end = models.TimeField(null=True, blank=True, verbose_name="Конец тишины")
    rest_days = models.PositiveSmallIntegerField(default=0, verbose_name="Пауза отдыха (дни)")
    period_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        verbose_name="Длительность цикла (дни)",
    )

    measure_unit = models.CharField(max_length=32, blank=True, default="", verbose_name="Единица измерения")
    target_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        verbose_name="Целевое значение",
    )

    streak = models.PositiveIntegerField(default=0, verbose_name="Текущая серия")
    next_due_date = models.DateField(null=True, blank=True, verbose_name="Следующая дата")
    is_active = models.BooleanField(default=True, verbose_name="Активна")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создана")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлена")

    class Meta:
        verbose_name = "Привычка"
        verbose_name_plural = "Привычки"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.title} ({self.get_section_display()})"

    def clean(self) -> None:
        super().clean()

        if self.mode == self.Mode.BOILING and self.is_fluctuation:
            raise ValidationError("В режиме «Точка кипения» подрежим «Флуктуация» запрещён.")

        if self.mode == self.Mode.PRECESSION and not self.is_fluctuation:
            raise ValidationError("В режиме «Прецессия» подрежим «Флуктуация» должен быть включён.")

        if (self.mode in (self.Mode.HALF_LIFE, self.Mode.BOILING) or self.is_quantum_leap) and not self.period_days:
            raise ValidationError("Для выбранного режима или «Квантового скачка» укажите длительность цикла.")

        if self.repeat_type == self.RepeatType.QUOTA:
            if not self.quota_unit:
                raise ValidationError("Для типа повтора «Квота» необходимо указать период квоты.")
            if self.quota_unit == self.QuotaUnit.DAY and self.repeat_interval > 1:
                raise ValidationError("Для дневной квоты в текущей версии допустимо значение 1.")
        else:
            self.quota_unit = ""

        if self.repeat_type == self.RepeatType.WEEKDAYS:
            _parse_int_mask(self.weekdays_mask, 1, 7, "Дни недели")
        else:
            self.weekdays_mask = ""

        if self.repeat_type == self.RepeatType.MONTH_DAYS:
            _parse_int_mask(self.month_days_mask, 1, 31, "Числа месяца")
        else:
            self.month_days_mask = ""

        if self.repeat_type in (self.RepeatType.FROM_COMPLETION, self.RepeatType.CYCLIC):
            if not self.repeat_unit:
                raise ValidationError("Необходимо указать единицу интервала.")
            if self.repeat_unit == self.TimeUnit.HOURS:
                raise ValidationError("Почасовые повторы будут доступны в следующей версии.")
        else:
            self.repeat_unit = ""

        if self.repeat_type == self.RepeatType.FROM_COMPLETION:
            self.anchor_time = None

        if bool(self.quiet_start) != bool(self.quiet_end):
            raise ValidationError("Необходимо указать и начало, и конец окна тишины.")

        if self.quiet_start and self.quiet_end and self.quiet_start == self.quiet_end:
            raise ValidationError("Начало и конец окна тишины не могут совпадать.")

        if not self.measure_unit.strip():
            self.measure_unit = ""
            self.target_value = None


class SubTask(models.Model):
    habit = models.ForeignKey(
        Habit,
        on_delete=models.CASCADE,
        related_name="subtasks",
        verbose_name="Привычка",
    )
    title = models.CharField(max_length=150, verbose_name="Пункт чеклиста")
    order = models.PositiveSmallIntegerField(default=0, verbose_name="Порядок")

    class Meta:
        verbose_name = "Пункт чеклиста"
        verbose_name_plural = "Пункты чеклиста"
        ordering = ("order",)

    def __str__(self) -> str:
        return self.title


class HabitLog(models.Model):
    class Status(models.TextChoices):
        DONE = "done", "Выполнено"
        FLUCTUATION = "fluctuation", "Флуктуация"

    habit = models.ForeignKey(
        Habit,
        on_delete=models.CASCADE,
        related_name="logs",
        verbose_name="Привычка",
    )
    date = models.DateField(verbose_name="Дата")
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.DONE,
        verbose_name="Статус",
    )
    value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        verbose_name="Фактическое значение",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Записано")

    class Meta:
        verbose_name = "Отметка"
        verbose_name_plural = "Отметки"
        constraints = [
            models.UniqueConstraint(fields=["habit", "date"], name="unique_habit_log_date"),
        ]

    def __str__(self) -> str:
        return f"Отметка за {self.date}"

    def clean(self) -> None:
        super().clean()

        if not self.habit.measure_unit and self.value is not None:
            raise ValidationError("У привычки нет единицы измерения — значение запрещено.")

        if self.status == self.Status.FLUCTUATION and self.value is not None:
            raise ValidationError("Для флуктуации значение не указывается.")


class SubtaskCompletion(models.Model):
    subtask = models.ForeignKey(
        SubTask,
        on_delete=models.CASCADE,
        related_name="completions",
        verbose_name="Подзадача",
    )
    date = models.DateField(verbose_name="Дата")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Отмечено")

    class Meta:
        verbose_name = "Отметка подзадачи"
        verbose_name_plural = "Отметки подзадач"
        constraints = [
            models.UniqueConstraint(fields=["subtask", "date"], name="unique_subtask_completion_date"),
        ]

    def __str__(self) -> str:
        return f"Отметка подзадачи за {self.date}"


class Reward(models.Model):
    habit = models.OneToOneField(
        Habit,
        on_delete=models.CASCADE,
        related_name="reward",
        verbose_name="Привычка",
    )
    title = models.CharField(max_length=150, verbose_name="Награда")
    is_unlocked = models.BooleanField(default=False, verbose_name="Разблокирована")
    unlocked_at = models.DateTimeField(null=True, blank=True, verbose_name="Дата получения")

    class Meta:
        verbose_name = "Награда"
        verbose_name_plural = "Награды"

    def __str__(self) -> str:
        return self.title
