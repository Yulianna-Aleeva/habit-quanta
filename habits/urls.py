from django.urls import include, path
from rest_framework.routers import DefaultRouter

from habits.views import HabitViewSet, RewardViewSet, SubTaskViewSet

app_name = "habits"

router = DefaultRouter()
router.register("subtasks", SubTaskViewSet, basename="subtask")
router.register("rewards", RewardViewSet, basename="reward")
router.register("", HabitViewSet, basename="habit")

urlpatterns = [
    path("", include(router.urls)),
]
