from decimal import Decimal, InvalidOperation
from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from coach.advisor import build_daily_advice
from habits.models import Habit, HabitLog, SubTask, SubtaskCompletion
from habits.modes import calculate_cycle_progress
from habits.modes.fluctuation import can_apply_fluctuation
from habits.repeats import is_scheduled_for_date
from habits.services import record_fluctuation, record_habit_progress, toggle_subtask_completion
from users.models import UserProfile
from users.web_views import gate_required

MODE_ICON_MAP: dict[str, str] = {
    Habit.Mode.CHAIN: "img/chain_reaction.png",
    Habit.Mode.PRECESSION: "img/precession.png",
    Habit.Mode.HALF_LIFE: "img/half_life.png",
    Habit.Mode.BOILING: "img/boiling_point.png",
}


def _redirect_to_section(section: str) -> HttpResponse:
    valid_section = section if section in Habit.Section.values else Habit.Section.REACTOR
    return redirect(f"{reverse('habits-web:dashboard')}?section={valid_section}")


@gate_required
def dashboard_view(request: HttpRequest) -> HttpResponse:
    section = request.GET.get("section", Habit.Section.REACTOR)
    if section not in Habit.Section.values:
        messages.error(request, "Такого раздела нет.")
        return _redirect_to_section(Habit.Section.REACTOR)

    if section == Habit.Section.IMPULSE:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if profile.impulse_pin_hash and not request.session.get("impulse_unlocked"):
            return redirect("users-web:impulse-verify")

    today = timezone.localdate()
    advice = build_daily_advice(request.user, today)

    habits = list(
        Habit.objects.filter(user=request.user, section=section, is_active=True)
        .select_related("reward")
        .prefetch_related("subtasks")
    )
    logs_today = {
        log.habit_id: log
        for log in HabitLog.objects.filter(habit__user=request.user, date=today)
    }
    completed_subtask_ids = set(
        SubtaskCompletion.objects.filter(
            subtask__habit__user=request.user,
            date=today,
        ).values_list("subtask_id", flat=True)
    )

    habit_cards: list[dict[str, Any]] = []
    for habit in habits:
        today_log = logs_today.get(habit.id)
        today_status = today_log.status if today_log is not None else None
        progress_percent: int | None = None
        if habit.period_days:
            raw_progress = calculate_cycle_progress(habit.streak, habit.period_days)
            progress_percent = min(100, int(raw_progress * 100))

        subtasks_data = [
            {
                "id": st.id,
                "title": st.title,
                "is_done": st.id in completed_subtask_ids,
            }
            for st in habit.subtasks.all()
        ]

        habit_cards.append(
            {
                "habit": habit,
                "icon_path": MODE_ICON_MAP.get(habit.mode),
                "is_due_today": is_scheduled_for_date(habit, today),
                "today_status": today_status,
                "today_value": today_log.value if today_log is not None else None,
                "can_fluctuate": can_apply_fluctuation(habit) and today_status != HabitLog.Status.DONE,
                "progress_percent": progress_percent,
                "subtasks": subtasks_data,
            }
        )

    return render(
        request,
        "habits/dashboard.html",
        {
            "active_section": section,
            "today": today,
            "advice": advice,
            "habit_cards": habit_cards,
        },
    )


@gate_required
def complete_habit_view(request: HttpRequest, habit_id: int) -> HttpResponse:
    habit = get_object_or_404(Habit, pk=habit_id, user=request.user)
    if request.method != "POST":
        return _redirect_to_section(habit.section)

    parsed_value: Decimal | None = None
    if habit.measure_unit:
        raw_value = request.POST.get("value", "").strip().replace(",", ".")
        try:
            parsed_value = Decimal(raw_value)
        except InvalidOperation:
            messages.error(request, "Введите корректное число.")
            return _redirect_to_section(habit.section)

    try:
        record_habit_progress(habit, timezone.localdate(), value=parsed_value)
        messages.success(request, f"Шаг «{habit.title}» засчитан.")
    except DjangoValidationError as exc:
        for msg in exc.messages:
            messages.error(request, msg)

    return _redirect_to_section(habit.section)


@gate_required
def fluctuate_habit_view(request: HttpRequest, habit_id: int) -> HttpResponse:
    habit = get_object_or_404(Habit, pk=habit_id, user=request.user)
    if request.method != "POST":
        return _redirect_to_section(habit.section)

    try:
        record_fluctuation(habit, timezone.localdate())
        messages.success(request, f"Флуктуация для «{habit.title}» зафиксирована — серия сохранена.")
    except DjangoValidationError as exc:
        for msg in exc.messages:
            messages.error(request, msg)

    return _redirect_to_section(habit.section)


@gate_required
def toggle_subtask_view(request: HttpRequest, subtask_id: int) -> HttpResponse:
    subtask = get_object_or_404(SubTask.objects.select_related("habit"), pk=subtask_id, habit__user=request.user)
    if request.method == "POST":
        toggle_subtask_completion(subtask, timezone.localdate())
    return _redirect_to_section(subtask.habit.section)
