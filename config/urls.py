from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/users/", include("users.urls")),
    path("api/habits/", include("habits.urls")),
    path("api/coach/", include("coach.urls")),
    path("", include("users.web_urls")),
    path("", include("habits.web_urls")),
]
