import math
from .avr import AVR
from .governor import Governor


class Generator:
    def __init__(
        self,
        name: str,
        rated_kw: float = 500.0,
        rated_v: float = 440.0,
        rated_freq: float = 60.0,
        inertia_sec: float = 3.0,
    ):
        self.name = name
        self.rated_kw = rated_kw
        self.rated_v = rated_v
        self.rated_freq = rated_freq
        self.inertia_sec = inertia_sec

        self.avr = AVR(v_nom=rated_v)
        self.governor = Governor(f_nom=rated_freq)

        self.is_running = False
        self.frequency_hz = 0.0
        self.voltage_v = 0.0
        self.phase_angle_deg = 0.0
        self.active_kw = 0.0
        self.reactive_kvar = 0.0

    def start(self):
        self.is_running = True
        self.frequency_hz = self.rated_freq * 0.96
        self.voltage_v = self.rated_v * 0.85

    def stop(self):
        self.is_running = False
        self.active_kw = 0.0
        self.reactive_kvar = 0.0

    @property
    def current_amp(self) -> float:
        if self.voltage_v < 1.0:
            return 0.0
        apparent_kva = math.hypot(self.active_kw, self.reactive_kvar)
        return (apparent_kva * 1000.0) / (math.sqrt(3) * self.voltage_v)

    @property
    def power_factor(self) -> float:
        apparent_kva = math.hypot(self.active_kw, self.reactive_kvar)
        if apparent_kva < 1e-3:
            return 1.0
        return max(-1.0, min(1.0, self.active_kw / apparent_kva))

    def update_angle(self, dt: float):
        if self.is_running:
            self.phase_angle_deg = (self.phase_angle_deg + self.frequency_hz * 360.0 * dt) % 360.0

    def update(self, demand_kw: float, demand_kvar: float, dt: float):
        if not self.is_running:
            self.frequency_hz = max(0.0, self.frequency_hz - 12.0 * dt)
            self.voltage_v = max(0.0, self.voltage_v - 140.0 * dt)
            self.active_kw = 0.0
            self.reactive_kvar = 0.0
            return

        self.active_kw = demand_kw
        self.reactive_kvar = demand_kvar

        p_pu = demand_kw / self.rated_kw
        q_pu = demand_kvar / self.rated_kw

        p_mech_pu = self.governor.update(self.frequency_hz, p_pu, dt)
        friction_pu = 0.08 * (self.frequency_hz / self.rated_freq)
        net_torque_pu = p_mech_pu - p_pu - friction_pu
        df_dt = (net_torque_pu / max(0.5, 2.0 * self.inertia_sec)) * self.rated_freq

        self.frequency_hz += df_dt * dt
        self.frequency_hz = max(0.0, min(self.rated_freq * 1.25, self.frequency_hz))

        exc = self.avr.update(self.voltage_v, q_pu, dt)
        target_v = self.rated_v * exc * (self.frequency_hz / self.rated_freq) - (q_pu * 0.1 * self.rated_v)
        self.voltage_v += ((target_v - self.voltage_v) / 0.25) * dt
        self.voltage_v = max(0.0, self.voltage_v)
        self.update_angle(dt)