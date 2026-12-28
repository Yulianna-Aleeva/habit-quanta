from django.db.models import QuerySet
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.viewsets import ModelViewSet

from habits.models import Habit, Reward, SubTask
from habits.serializers import (
    HabitLogSerializer,
    HabitProgressInputSerializer,
    HabitSerializer,
    RewardSerializer,
    SubTaskSerializer,
)
from habits.services import record_fluctuation, record_habit_progress, toggle_subtask_completion


class HabitViewSet(ModelViewSet):
    serializer_class = HabitSerializer

    def get_queryset(self) -> QuerySet[Habit]:
        queryset = (
            Habit.objects.filter(user=self.request.user)
            .select_related("reward")
            .prefetch_related("subtasks")
        )
        section = self.request.query_params.get("section")
        if section is not None:
            if section not in Habit.Section.values:
                raise DRFValidationError({"section": ["Недопустимый раздел."]})
            queryset = queryset.filter(section=section)
        return queryset

    def perform_create(self, serializer: BaseSerializer[Habit]) -> None:
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["post"])
    def complete(self, request: Request, pk: str | None = None) -> Response:
        habit = self.get_object()
        input_serializer = HabitProgressInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        log = record_habit_progress(
            habit,
            timezone.localdate(),
            value=input_serializer.validated_data["value"],
        )
        return Response(HabitLogSerializer(log).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def fluctuate(self, request: Request, pk: str | None = None) -> Response:
        habit = self.get_object()
        log = record_fluctuation(habit, timezone.localdate())
        return Response(HabitLogSerializer(log).data, status=status.HTTP_200_OK)


class SubTaskViewSet(ModelViewSet):
    serializer_class = SubTaskSerializer

    def get_queryset(self) -> QuerySet[SubTask]:
        return SubTask.objects.filter(habit__user=self.request.user)

    @action(detail=True, methods=["post"])
    def toggle(self, request: Request, pk: str | None = None) -> Response:
        subtask = self.get_object()
        is_completed = toggle_subtask_completion(subtask, timezone.localdate())
        return Response({"completed": is_completed}, status=status.HTTP_200_OK)


class RewardViewSet(ModelViewSet):
    serializer_class = RewardSerializer

    def get_queryset(self) -> QuerySet[Reward]:
        return Reward.objects.filter(habit__user=self.request.user)
