from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
APP_ICON = ASSETS_DIR / "icon" / "app_icon.png"
IMPULSE_DIR = ASSETS_DIR / "impulse"
IMPULSE_BACKGROUNDS = {
    "female": IMPULSE_DIR / "female.png",
    "male": IMPULSE_DIR / "male.png",
}
COUNTDOWN_IMAGE = ASSETS_DIR / "countdown" / "dandelion.png"
AVATARS_DIR = ASSETS_DIR / "avatars"
REWARDS_DIR = BASE_DIR / "rewards"
DB_PATH = BASE_DIR / "habit_quanta.db"

PROFILE_AVATARS = tuple(
    AVATARS_DIR / f"avatar_{index}.png" for index in range(1, 8)
)

PALETTE = {
    "background": "#2E1065",
    "card": "#4C1D95",
    "accent": "#FACC15",
    "completed": "#3B2F52",
    "fluctuation": "#3A284F",
    "quantum_leap": "#5B21B6",
}

ALL_DAY_MODES = ("top", "top_n", "bottom")
DEFAULT_ALL_DAY_MODE = "top_n"
DEFAULT_ALL_DAY_LIMIT = 3
QUANTUM_LEAP_RATIO = 0.7
PIN_LENGTH = 4
