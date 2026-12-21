from dataclasses import dataclass
from typing import Optional


@dataclass
class ProtectionSettings:
    overload_pu: float = 1.05        # 105% dari rated_kw
    overload_delay_sec: float = 3.0  # tunda 3 detik sebelum trip
    reverse_power_pu: float = -0.05  # -5% dari rated_kw (daya balik)
    reverse_delay_sec: float = 2.0   # tunda 2 detik sebelum trip


class ProtectionRelay:
    def __init__(self, name: str, settings: Optional[ProtectionSettings] = None):
        self.name = name
        self.settings = settings or ProtectionSettings()
        self._overload_timer = 0.0
        self._reverse_timer = 0.0
        self.last_trip_reason: Optional[str] = None

    def reset(self):
        self._overload_timer = 0.0
        self._reverse_timer = 0.0
        self.last_trip_reason = None

    def evaluate(
        self,
        active_kw: float,
        rated_kw: float,
        cb_closed: bool,
        dt: float,
    ) -> Optional[str]:
        """
        Kembalikan alasan trip (string) jika batas terlampaui dan timer habis,
        selain itu kembalikan None.
        """
        if not cb_closed or rated_kw <= 0.0:
            self._overload_timer = 0.0
            self._reverse_timer = 0.0
            return None

        p_pu = active_kw / rated_kw

        # 1. Overload Protection (ANSI 51/49)
        if p_pu > self.settings.overload_pu:
            self._overload_timer += dt
            if self._overload_timer >= self.settings.overload_delay_sec:
                self.last_trip_reason = (
                    f"OVERLOAD ({active_kw:.0f} kW / {p_pu * 100:.0f}% rated)"
                )
                return self.last_trip_reason
        else:
            self._overload_timer = max(0.0, self._overload_timer - dt * 0.5)

        # 2. Reverse Power Protection (ANSI 32)
        if p_pu < self.settings.reverse_power_pu:
            self._reverse_timer += dt
            if self._reverse_timer >= self.settings.reverse_delay_sec:
                self.last_trip_reason = (
                    f"REVERSE POWER ({active_kw:.0f} kW / {p_pu * 100:.1f}% rated)"
                )
                return self.last_trip_reason
        else:
            self._reverse_timer = max(0.0, self._reverse_timer - dt * 0.5)

        return None