from django.contrib import admin

from users.models import PinLock, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "gender", "impulse_visible")
    list_select_related = ("user",)
    search_fields = ("user__username", "user__email")
    exclude = ("gate_pin_hash", "impulse_pin_hash")


@admin.register(PinLock)
class PinLockAdmin(admin.ModelAdmin):
    list_display = ("user", "scope", "failed_attempts", "locked_until")
    list_select_related = ("user",)
    list_filter = ("scope",)
    ordering = ("-failed_attempts",)
