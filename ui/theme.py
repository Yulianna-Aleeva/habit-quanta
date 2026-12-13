from kivy.utils import get_color_from_hex

from config import PALETTE

RGBA_PALETTE = {name: get_color_from_hex(code) for name, code in PALETTE.items()}
TEXT_PRIMARY = (0.98, 0.96, 1.0, 1.0)
TEXT_MUTED = (0.76, 0.71, 0.85, 1.0)


def status_rgba(status: str, quantum_leap: bool = False) -> list[float]:
    if quantum_leap:
        return RGBA_PALETTE["quantum_leap"]
    if status == "fluctuation":
        return RGBA_PALETTE["fluctuation"]
    if status == "done":
        return RGBA_PALETTE["completed"]
    return RGBA_PALETTE["card"]
