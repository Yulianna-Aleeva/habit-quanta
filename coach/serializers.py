from rest_framework import serializers

from habits.serializers import HabitSerializer


class DailyAdviceSerializer(serializers.Serializer):
    situation = serializers.CharField()
    core_done = serializers.IntegerField()
    core_total = serializers.IntegerField()
    focus_habit = HabitSerializer(allow_null=True, read_only=True)
    advice_text = serializers.CharField()
