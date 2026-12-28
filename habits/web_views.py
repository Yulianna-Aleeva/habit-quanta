from decimal import Decimal, InvalidOperation
from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from coach.advisor import build_daily_advice
from habits.models import Habit, HabitLog, Reward, SubTask, SubtaskCompletion
from habits.modes import calculate_cycle_progress
from habits.modes.fluctuation import can_apply_fluctuation
from habits.repeats import is_scheduled_for_date
from habits.serializers import HabitSerializer, RewardSerializer, SubTaskSerializer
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


def _push_serializer_errors(request: HttpRequest, errors: dict[str, Any]) -> None:
    for field_errors in errors.values():
        if isinstance(field_errors, list):
            for err in field_errors:
                messages.error(request, str(err))
        else:
            messages.error(request, str(field_errors))


def _extract_habit_payload(request: HttpRequest) -> dict[str, Any]:
    target_raw = request.POST.get("target_value", "").strip().replace(",", ".")
    period_raw = request.POST.get("period_days", "").strip()
    interval_raw = request.POST.get("repeat_interval", "1").strip()
    rest_raw = request.POST.get("rest_days", "0").strip()

    return {
        "title": request.POST.get("title", "").strip(),
        "section": request.POST.get("section", Habit.Section.REACTOR),
        "mode": request.POST.get("mode", Habit.Mode.NONE),
        "is_fluctuation": request.POST.get("is_fluctuation") == "on",
        "is_core": request.POST.get("is_core") == "on",
        "is_quantum_leap": request.POST.get("is_quantum_leap") == "on",
        "repeat_type": request.POST.get("repeat_type", Habit.RepeatType.CYCLIC),
        "repeat_interval": interval_raw or 1,
        "repeat_unit": request.POST.get("repeat_unit", Habit.TimeUnit.DAYS),
        "quota_unit": request.POST.get("quota_unit", ""),
        "weekdays_mask": request.POST.get("weekdays_mask", "").strip(),
        "month_days_mask": request.POST.get("month_days_mask", "").strip(),
        "rest_days": rest_raw or 0,
        "period_days": period_raw if period_raw != "" else None,
        "measure_unit": request.POST.get("measure_unit", "").strip(),
        "target_value": target_raw if target_raw != "" else None,
    }


@gate_required
def habit_create_view(request: HttpRequest) -> HttpResponse:
    default_section = request.GET.get("section", Habit.Section.REACTOR)
    if default_section not in Habit.Section.values:
        default_section = Habit.Section.REACTOR

    if request.method == "POST":
        payload = _extract_habit_payload(request)
        reward_title = request.POST.get("reward_title", "").strip()

        serializer = HabitSerializer(data=payload)
        if not serializer.is_valid():
            _push_serializer_errors(request, serializer.errors)
            return redirect(f"{reverse('habits-web:habit-create')}?section={payload['section']}")

        with transaction.atomic():
            habit = serializer.save(user=request.user)
            if reward_title:
                reward_serializer = RewardSerializer(
                    data={"habit": habit.id, "title": reward_title},
                    context={"request": request},
                )
                if not reward_serializer.is_valid():
                    _push_serializer_errors(request, reward_serializer.errors)
                    transaction.set_rollback(True)
                    return redirect(f"{reverse('habits-web:habit-create')}?section={habit.section}")
                reward_serializer.save()

        messages.success(request, f"Привычка «{habit.title}» создана.")
        return _redirect_to_section(habit.section)

    return render(
        request,
        "habits/habit_form.html",
        {
            "active_section": default_section,
            "is_edit": False,
            "habit": None,
            "selected_section": default_section,
            "sections": Habit.Section.choices,
            "modes": Habit.Mode.choices,
            "repeat_types": Habit.RepeatType.choices,
            "time_units": Habit.TimeUnit.choices,
            "quota_units": Habit.QuotaUnit.choices,
        },
    )


@gate_required
def habit_edit_view(request: HttpRequest, habit_id: int) -> HttpResponse:
    habit = get_object_or_404(
        Habit.objects.select_related("reward").prefetch_related("subtasks"),
        pk=habit_id,
        user=request.user,
    )

    if request.method == "POST":
        action = request.POST.get("action", "update_habit")

        if action == "archive_habit":
            habit.is_active = False
            habit.save(update_fields=["is_active", "updated_at"])
            messages.success(request, f"Привычка «{habit.title}» перенесена в архив.")
            return _redirect_to_section(habit.section)

        if action == "add_subtask":
            title = request.POST.get("subtask_title", "").strip()
            next_order = habit.subtasks.count() + 1
            subtask_serializer = SubTaskSerializer(
                data={"habit": habit.id, "title": title, "order": next_order},
                context={"request": request},
            )
            if subtask_serializer.is_valid():
                subtask_serializer.save()
                messages.success(request, "Пункт чеклиста добавлен.")
            else:
                _push_serializer_errors(request, subtask_serializer.errors)
            return redirect("habits-web:habit-edit", habit_id=habit.id)

        if action == "delete_subtask":
            subtask_id = request.POST.get("subtask_id")
            subtask = get_object_or_404(SubTask, pk=subtask_id, habit=habit)
            subtask.delete()
            messages.success(request, "Пункт чеклиста удалён.")
            return redirect("habits-web:habit-edit", habit_id=habit.id)

        if action == "save_reward":
            reward_title = request.POST.get("reward_title", "").strip()
            existing_reward = Reward.objects.filter(habit=habit).first()
            if existing_reward is not None:
                reward_serializer = RewardSerializer(
                    existing_reward,
                    data={"title": reward_title},
                    partial=True,
                    context={"request": request},
                )
            else:
                reward_serializer = RewardSerializer(
                    data={"habit": habit.id, "title": reward_title},
                    context={"request": request},
                )
            if reward_serializer.is_valid():
                reward_serializer.save()
                messages.success(request, "Награда сохранена.")
            else:
                _push_serializer_errors(request, reward_serializer.errors)
            return redirect("habits-web:habit-edit", habit_id=habit.id)

        if action == "delete_reward":
            Reward.objects.filter(habit=habit).delete()
            messages.success(request, "Награда удалена.")
            return redirect("habits-web:habit-edit", habit_id=habit.id)

        payload = _extract_habit_payload(request)
        serializer = HabitSerializer(habit, data=payload, partial=True)
        if serializer.is_valid():
            updated_habit = serializer.save()
            messages.success(request, f"Привычка «{updated_habit.title}» обновлена.")
            return _redirect_to_section(updated_habit.section)

        _push_serializer_errors(request, serializer.errors)
        return redirect("habits-web:habit-edit", habit_id=habit.id)

    return render(
        request,
        "habits/habit_form.html",
        {
            "active_section": habit.section,
            "is_edit": True,
            "habit": habit,
            "selected_section": habit.section,
            "sections": Habit.Section.choices,
            "modes": Habit.Mode.choices,
            "repeat_types": Habit.RepeatType.choices,
            "time_units": Habit.TimeUnit.choices,
            "quota_units": Habit.QuotaUnit.choices,
        },
    )
