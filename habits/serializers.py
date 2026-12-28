from typing import Any

from django.utils import timezone
from rest_framework import serializers

from habits.models import Habit, HabitLog, Reward, SubTask
from habits.repeats import compute_initial_due_date

REPEAT_FIELDS = frozenset(
    {
        "repeat_type",
        "repeat_interval",
        "repeat_unit",
        "quota_unit",
        "weekdays_mask",
        "month_days_mask",
        "rest_days",
    }
)

class SubTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubTask
        fields = ("id", "habit", "title", "order")

    def validate_habit(self, value: Habit) -> Habit:
        request = self.context.get("request")
        if request is not None and value.user_id != request.user.id:
            raise serializers.ValidationError("Нельзя привязать пункт чеклиста к чужой привычке.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        instance = self.instance or SubTask()
        for attr, val in attrs.items():
            setattr(instance, attr, val)
        instance.full_clean()
        return attrs

class RewardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reward
        fields = ("id", "habit", "title", "is_unlocked", "unlocked_at")
        read_only_fields = ("is_unlocked", "unlocked_at")

    def validate_habit(self, value: Habit) -> Habit:
        request = self.context.get("request")
        if request is not None and value.user_id != request.user.id:
            raise serializers.ValidationError("Нельзя привязать награду к чужой привычке.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        instance = self.instance or Reward()
        for attr, val in attrs.items():
            setattr(instance, attr, val)
        instance.full_clean()
        return attrs

class HabitSerializer(serializers.ModelSerializer):
    subtasks = SubTaskSerializer(many=True, read_only=True)
    reward = RewardSerializer(read_only=True)

    class Meta:
        model = Habit
        fields = (
            "id",
            "title",
            "section",
            "mode",
            "is_fluctuation",
            "is_core",
            "is_inertia",
            "is_quantum_leap",
            "repeat_type",
            "repeat_interval",
            "repeat_unit",
            "quota_unit",
            "weekdays_mask",
            "month_days_mask",
            "anchor_time",
            "quiet_start",
            "quiet_end",
            "rest_days",
            "period_days",
            "measure_unit",
            "target_value",
            "streak",
            "next_due_date",
            "is_active",
            "created_at",
            "updated_at",
            "subtasks",
            "reward",
        )
        read_only_fields = (
            "is_inertia",
            "streak",
            "next_due_date",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        instance = self.instance or Habit()
        for attr, val in attrs.items():
            setattr(instance, attr, val)
        instance.full_clean(exclude=["user"])
        return attrs

    def create(self, validated_data: dict[str, Any]) -> Habit:
        habit = Habit(**validated_data)
        habit.next_due_date = compute_initial_due_date(habit, timezone.localdate())
        habit.full_clean()
        habit.save()
        return habit

    def update(self, instance: Habit, validated_data: dict[str, Any]) -> Habit:
        repeat_changed = bool(REPEAT_FIELDS & validated_data.keys())
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if repeat_changed:
            instance.next_due_date = compute_initial_due_date(instance, timezone.localdate())
        instance.full_clean()
        instance.save()
        return instance

class HabitProgressInputSerializer(serializers.Serializer):
    value = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        default=None,
    )

class HabitLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = HabitLog
        fields = ("id", "date", "status", "value")
