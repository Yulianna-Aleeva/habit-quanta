import hashlib
import hmac
import secrets
from typing import Optional

from config import PIN_LENGTH


def validate_pin(pin: str) -> None:
    if len(pin) != PIN_LENGTH or not pin.isdigit():
        raise ValueError(f"PIN должен состоять из {PIN_LENGTH} цифр")


def _derive_digest(pin: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        pin.encode("utf-8"),
        bytes.fromhex(salt),
        100_000,
    )
    return digest.hex()


def hash_pin(pin: str) -> str:
    validate_pin(pin)
    salt = secrets.token_hex(16)
    return f"{salt}:{_derive_digest(pin, salt)}"


def verify_pin(pin: str, stored_hash: Optional[str]) -> bool:
    if stored_hash is None:
        return True
    if len(pin) != PIN_LENGTH or not pin.isdigit():
        return False
    salt, expected_hex = stored_hash.split(":", 1)
    return hmac.compare_digest(_derive_digest(pin, salt), expected_hex)
