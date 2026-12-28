from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token

from users.views import PinResetView, PinVerifyView, UserProfileView

app_name = "users"

urlpatterns = [
    path("token/", obtain_auth_token, name="token"),
    path("profile/", UserProfileView.as_view(), name="profile"),
    path("pin/verify/", PinVerifyView.as_view(), name="pin-verify"),
    path("pin/reset/", PinResetView.as_view(), name="pin-reset"),
]
