from dataclasses import dataclass


@dataclass(frozen=True)
class ResonanceStatus:
    section: str = "resonance"
    title: str = "Резонанс"
    available: bool = False
    message: str = "Совместный режим в работе"


def get_resonance_status() -> ResonanceStatus:
    return ResonanceStatus()
