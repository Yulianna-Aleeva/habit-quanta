from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from users.models import PinLock, UserProfile
from users.security import verify_scoped_pin
from users.serializers import PinResetSerializer, PinVerifySerializer, UserProfileSerializer


class UserProfileView(APIView):
    def get(self, request: Request) -> Response:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        serializer = UserProfileSerializer(profile)
        return Response(serializer.data)

    def patch(self, request: Request) -> Response:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        serializer = UserProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class PinVerifyView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "pin_verify"

    def post(self, request: Request) -> Response:
        serializer = PinVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        scope = serializer.validated_data["scope"]
        pin_hash = (
            profile.gate_pin_hash
            if scope == PinLock.Scope.GATE
            else profile.impulse_pin_hash
        )
        if not pin_hash:
            return Response(
                {"detail": "Неверный PIN-код."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_valid = verify_scoped_pin(
            user=request.user,
            scope=scope,
            raw_pin=serializer.validated_data["pin"],
            pin_hash=pin_hash,
        )
        if not is_valid:
            return Response(
                {"detail": "Неверный PIN-код."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({"ok": True}, status=status.HTTP_200_OK)


class PinResetView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "pin_verify"

    def post(self, request: Request) -> Response:
        serializer = PinResetSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response({"ok": True}, status=status.HTTP_200_OK)
