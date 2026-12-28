from typing import Any

from rest_framework import serializers

from users.models import PinLock, UserProfile
from users.security import hash_pin, reset_pin_locks_by_password


def _validate_pin_digits(value: str, allow_empty: bool = False) -> str:
    if allow_empty and value == "":
        return ""
    if len(value) != 4 or not (value.isascii() and value.isdigit()):
        raise serializers.ValidationError("PIN-код должен состоять ровно из 4 цифр.")
    return value


class UserProfileSerializer(serializers.ModelSerializer):
    has_gate_pin = serializers.SerializerMethodField()
    has_impulse_pin = serializers.SerializerMethodField()
    gate_pin = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    impulse_pin = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )

    class Meta:
        model = UserProfile
        fields = (
            "gender",
            "impulse_visible",
            "has_gate_pin",
            "has_impulse_pin",
            "gate_pin",
            "impulse_pin",
        )

    def get_has_gate_pin(self, obj: UserProfile) -> bool:
        return bool(obj.gate_pin_hash)

    def get_has_impulse_pin(self, obj: UserProfile) -> bool:
        return bool(obj.impulse_pin_hash)

    def validate_gate_pin(self, value: str) -> str:
        return _validate_pin_digits(value, allow_empty=True)

    def validate_impulse_pin(self, value: str) -> str:
        return _validate_pin_digits(value, allow_empty=True)

    def update(self, instance: UserProfile, validated_data: dict[str, Any]) -> UserProfile:
        if "gate_pin" in validated_data:
            raw_gate = validated_data.pop("gate_pin")
            instance.gate_pin_hash = "" if raw_gate == "" else hash_pin(raw_gate)

        if "impulse_pin" in validated_data:
            raw_impulse = validated_data.pop("impulse_pin")
            instance.impulse_pin_hash = "" if raw_impulse == "" else hash_pin(raw_impulse)

        return super().update(instance, validated_data)


class PinVerifySerializer(serializers.Serializer):
    scope = serializers.ChoiceField(choices=PinLock.Scope.choices)
    pin = serializers.CharField(trim_whitespace=False)

    def validate_pin(self, value: str) -> str:
        return _validate_pin_digits(value, allow_empty=False)


class PinResetSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = self.context["request"].user
        if not reset_pin_locks_by_password(user, attrs["password"]):
            raise serializers.ValidationError({"password": ["Неверный пароль."]})
        return attrs
