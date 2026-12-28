from django.urls import path

from users.web_views import (
    gate_lock_view,
    gate_verify_view,
    impulse_verify_view,
    login_view,
    logout_view,
    profile_view,
)

app_name = "users-web"

urlpatterns = [
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("gates/", gate_verify_view, name="gate-verify"),
    path("gates/lock/", gate_lock_view, name="gate-lock"),
    path("impulse/unlock/", impulse_verify_view, name="impulse-verify"),
    path("profile/", profile_view, name="profile"),
]
