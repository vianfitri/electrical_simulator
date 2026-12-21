import math
from dataclasses import dataclass


@dataclass
class Load:
    name: str
    rated_kw: float
    power_factor: float = 0.85
    is_on: bool = False

    @property
    def active_kw(self) -> float:
        return self.rated_kw if self.is_on else 0.0

    @property
    def reactive_kvar(self) -> float:
        if not self.is_on:
            return 0.0
        angle = math.acos(max(0.01, min(1.0, self.power_factor)))
        return self.rated_kw * math.tan(angle)