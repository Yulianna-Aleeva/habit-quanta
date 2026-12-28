from functools import wraps
from typing import Any, Callable

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from users.models import PinLock, UserProfile
from users.security import PinLockedError, reset_pin_locks_by_password, verify_scoped_pin
from users.serializers import UserProfileSerializer


def gate_required(view_func: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    @login_required
    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if profile.gate_pin_hash and not request.session.get("gate_unlocked"):
            return redirect("users-web:gate-verify")
        return view_func(request, *args, **kwargs)

    return _wrapped


def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("habits-web:dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            profile, _ = UserProfile.objects.get_or_create(user=user)
            if profile.gate_pin_hash:
                return redirect("users-web:gate-verify")
            return redirect("habits-web:dashboard")
        messages.error(request, "Неверный логин или пароль.")
        return redirect("users-web:login")

    return render(request, "users/login.html")


def logout_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        logout(request)
    return redirect("users-web:login")


@login_required
def gate_verify_view(request: HttpRequest) -> HttpResponse:
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not profile.gate_pin_hash or request.session.get("gate_unlocked"):
        return redirect("habits-web:dashboard")

    if request.method == "POST":
        raw_pin = request.POST.get("pin", "")
        if len(raw_pin) != 4 or not (raw_pin.isascii() and raw_pin.isdigit()):
            messages.error(request, "PIN-код должен состоять ровно из 4 цифр.")
            return redirect("users-web:gate-verify")

        try:
            is_valid = verify_scoped_pin(
                user=request.user,
                scope=PinLock.Scope.GATE,
                raw_pin=raw_pin,
                pin_hash=profile.gate_pin_hash,
            )
        except PinLockedError as exc:
            messages.error(request, str(exc))
            return redirect("users-web:gate-verify")

        if is_valid:
            request.session["gate_unlocked"] = True
            return redirect("habits-web:dashboard")

        messages.error(request, "Неверный PIN-код Врат.")
        return redirect("users-web:gate-verify")

    return render(request, "users/pin_gate.html")


@login_required
def gate_lock_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        request.session.pop("gate_unlocked", None)
        request.session.pop("impulse_unlocked", None)
    return redirect("users-web:gate-verify")


@gate_required
def impulse_verify_view(request: HttpRequest) -> HttpResponse:
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not profile.impulse_pin_hash or request.session.get("impulse_unlocked"):
        return redirect("/?section=impulse")

    if request.method == "POST":
        raw_pin = request.POST.get("pin", "")
        if len(raw_pin) != 4 or not (raw_pin.isascii() and raw_pin.isdigit()):
            messages.error(request, "PIN-код должен состоять ровно из 4 цифр.")
            return redirect("users-web:impulse-verify")

        try:
            is_valid = verify_scoped_pin(
                user=request.user,
                scope=PinLock.Scope.IMPULSE,
                raw_pin=raw_pin,
                pin_hash=profile.impulse_pin_hash,
            )
        except PinLockedError as exc:
            messages.error(request, str(exc))
            return redirect("users-web:impulse-verify")

        if is_valid:
            request.session["impulse_unlocked"] = True
            return redirect("/?section=impulse")

        messages.error(request, "Неверный PIN-код раздела «Импульс».")
        return redirect("users-web:impulse-verify")

    return render(request, "users/pin_impulse.html")


@gate_required
def profile_view(request: HttpRequest) -> HttpResponse:
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        action = request.POST.get("action", "update_profile")

        if action == "reset_locks":
            raw_password = request.POST.get("password", "")
            if reset_pin_locks_by_password(request.user, raw_password):
                messages.success(request, "Блокировки PIN-кодов успешно сняты.")
            else:
                messages.error(request, "Неверный пароль аккаунта.")
            return redirect("users-web:profile")

        payload: dict[str, Any] = {
            "gender": request.POST.get("gender", profile.gender),
            "impulse_visible": request.POST.get("impulse_visible") == "on",
        }
        gate_pin = request.POST.get("gate_pin", "")
        impulse_pin = request.POST.get("impulse_pin", "")
        if gate_pin != "" or request.POST.get("clear_gate_pin") == "on":
            payload["gate_pin"] = "" if request.POST.get("clear_gate_pin") == "on" else gate_pin
        if impulse_pin != "" or request.POST.get("clear_impulse_pin") == "on":
            payload["impulse_pin"] = "" if request.POST.get("clear_impulse_pin") == "on" else impulse_pin

        serializer = UserProfileSerializer(profile, data=payload, partial=True)
        if serializer.is_valid():
            serializer.save()
            if "gate_pin" in payload:
                if payload["gate_pin"]:
                    request.session["gate_unlocked"] = True
                else:
                    request.session.pop("gate_unlocked", None)
            if "impulse_pin" in payload:
                if payload["impulse_pin"]:
                    request.session["impulse_unlocked"] = True
                else:
                    request.session.pop("impulse_unlocked", None)
            messages.success(request, "Настройки профиля сохранены.")
        else:
            for field_errors in serializer.errors.values():
                for err in field_errors:
                    messages.error(request, str(err))
        return redirect("users-web:profile")

    serializer = UserProfileSerializer(profile)
    return render(
        request,
        "users/profile.html",
        {
            "active_section": "profile",
            "profile": profile,
            "profile_data": serializer.data,
        },
    )
