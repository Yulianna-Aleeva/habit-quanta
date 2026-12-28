from unittest.mock import patch

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

from habits.tests.factories import create_user
from users.models import PinLock


class UserAuthAndProfileAPITests(APITestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "StrongPass-83!"
        self.user = create_user(username="yulianna", password=self.password)
        self.token_url = reverse("users:token")
        self.profile_url = reverse("users:profile")
        self.verify_url = reverse("users:pin-verify")
        self.reset_url = reverse("users:pin-reset")

    def test_anonymous_requests_return_401(self) -> None:
        for url in (self.profile_url, self.verify_url, self.reset_url):
            response = self.client.get(url) if url == self.profile_url else self.client.post(url, {})
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_obtain_token_and_authenticate(self) -> None:
        token_resp = self.client.post(
            self.token_url,
            {"username": self.user.username, "password": self.password},
            format="json",
        )
        self.assertEqual(token_resp.status_code, status.HTTP_200_OK)
        token = token_resp.data["token"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        profile_resp = self.client.get(self.profile_url)
        self.assertEqual(profile_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_resp.data["gender"], "female")
        self.assertFalse(profile_resp.data["has_gate_pin"])
        self.assertNotIn("gate_pin_hash", profile_resp.data)

    def test_profile_set_invalid_and_disable_pin(self) -> None:
        self.client.force_authenticate(user=self.user)

        bad_resp = self.client.patch(self.profile_url, {"gate_pin": "12"}, format="json")
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

        set_resp = self.client.patch(
            self.profile_url,
            {"gate_pin": "3838", "impulse_visible": True},
            format="json",
        )
        self.assertEqual(set_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(set_resp.data["has_gate_pin"])
        self.assertTrue(set_resp.data["impulse_visible"])
        self.assertNotIn("gate_pin", set_resp.data)
        self.assertNotIn("gate_pin_hash", set_resp.data)

        disable_resp = self.client.patch(self.profile_url, {"gate_pin": ""}, format="json")
        self.assertEqual(disable_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(disable_resp.data["has_gate_pin"])

    @patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"pin_verify": "100/minute"})
    def test_pin_verify_escalation_429_and_password_reset(self) -> None:
        self.client.force_authenticate(user=self.user)

        unset_resp = self.client.post(
            self.verify_url,
            {"scope": PinLock.Scope.GATE, "pin": "1234"},
            format="json",
        )
        self.assertEqual(unset_resp.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.patch(self.profile_url, {"gate_pin": "3838"}, format="json")

        for _ in range(5):
            wrong_resp = self.client.post(
                self.verify_url,
                {"scope": PinLock.Scope.GATE, "pin": "0000"},
                format="json",
            )
            self.assertEqual(wrong_resp.status_code, status.HTTP_400_BAD_REQUEST)

        locked_resp = self.client.post(
            self.verify_url,
            {"scope": PinLock.Scope.GATE, "pin": "3838"},
            format="json",
        )
        self.assertEqual(locked_resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Retry-After", locked_resp.headers)
        self.assertIn("retry_after", locked_resp.data)

        empty_reset = self.client.post(self.reset_url, {"password": ""}, format="json")
        self.assertEqual(empty_reset.status_code, status.HTTP_400_BAD_REQUEST)

        wrong_reset = self.client.post(self.reset_url, {"password": "wrong-password"}, format="json")
        self.assertEqual(wrong_reset.status_code, status.HTTP_400_BAD_REQUEST)

        still_locked = self.client.post(
            self.verify_url,
            {"scope": PinLock.Scope.GATE, "pin": "3838"},
            format="json",
        )
        self.assertEqual(still_locked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        valid_reset = self.client.post(self.reset_url, {"password": self.password}, format="json")
        self.assertEqual(valid_reset.status_code, status.HTTP_200_OK)
        self.assertEqual(valid_reset.data, {"ok": True})

        unlocked_verify = self.client.post(
            self.verify_url,
            {"scope": PinLock.Scope.GATE, "pin": "3838"},
            format="json",
        )
        self.assertEqual(unlocked_verify.status_code, status.HTTP_200_OK)
        self.assertEqual(unlocked_verify.data, {"ok": True})
