from django.urls import path

from coach.views import DailyAdviceView

app_name = "coach"

urlpatterns = [
    path("daily/", DailyAdviceView.as_view(), name="daily"),
]
