from django.urls import path

from habits.web_views import (
    complete_habit_view,
    dashboard_view,
    fluctuate_habit_view,
    toggle_subtask_view,
)

app_name = "habits-web"

urlpatterns = [
    path("", dashboard_view, name="dashboard"),
    path("habits/<int:habit_id>/complete/", complete_habit_view, name="habit-complete"),
    path("habits/<int:habit_id>/fluctuate/", fluctuate_habit_view, name="habit-fluctuate"),
    path("subtasks/<int:subtask_id>/toggle/", toggle_subtask_view, name="subtask-toggle"),
]
