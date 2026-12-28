from django.contrib import admin

from habits.models import Habit, HabitLog, Reward, SubTask, SubtaskCompletion


@admin.register(Habit)
class HabitAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "section", "mode", "repeat_type", "streak", "next_due_date", "is_active")
    list_select_related = ("user",)
    list_filter = ("section", "mode", "repeat_type", "is_core", "is_active")
    search_fields = ("title", "user__username", "user__email")
    ordering = ("-created_at",)


@admin.register(SubTask)
class SubTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "habit", "order")
    list_select_related = ("habit",)
    ordering = ("habit", "order")


@admin.register(HabitLog)
class HabitLogAdmin(admin.ModelAdmin):
    list_display = ("habit", "date", "status", "value", "created_at")
    list_select_related = ("habit",)
    list_filter = ("status",)
    date_hierarchy = "date"


@admin.register(SubtaskCompletion)
class SubtaskCompletionAdmin(admin.ModelAdmin):
    list_display = ("subtask", "date", "created_at")
    list_select_related = ("subtask",)


@admin.register(Reward)
class RewardAdmin(admin.ModelAdmin):
    list_display = ("title", "habit", "is_unlocked", "unlocked_at")
    list_select_related = ("habit",)
    readonly_fields = ("unlocked_at",)
