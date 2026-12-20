import math
from dataclasses import dataclass
from typing import List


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


@dataclass
class Feeder:
    name: str
    load: Load
    resistance_ohm: float = 0.01

    def get_demand(self) -> tuple[float, float]:
        return self.load.active_kw, self.load.reactive_kvar


@dataclass
class CircuitBreaker:
    name: str
    is_closed: bool = False
    is_tripped: bool = False

    def close(self) -> bool:
        if not self.is_tripped:
            self.is_closed = True
            return True
        return False

    def open(self):
        self.is_closed = False

    def trip(self):
        self.is_closed = False
        self.is_tripped = True

    def reset(self):
        self.is_tripped = False


class Governor:
    def __init__(self, f_nom: float = 60.0, droop: float = 0.04, kp: float = 15.0, ki: float = 8.0):
        self.f_nom = f_nom
        self.droop = droop
        self.kp = kp
        self.ki = ki
        self.setpoint_hz = f_nom
        self.integral = 0.0
        self.throttle = 0.0

    def update(self, actual_freq: float, p_load_pu: float, dt: float) -> float:
        f_ref = self.setpoint_hz - (self.droop * self.f_nom * p_load_pu)
        error = f_ref - actual_freq
        self.integral += error * dt
        self.integral = max(-0.5, min(1.5 / max(self.ki, 0.01), self.integral))

        output = self.kp * error + self.ki * self.integral + p_load_pu
        self.throttle = max(0.0, min(1.2, output))
        return self.throttle


class AVR:
    def __init__(self, v_nom: float = 440.0, kp: float = 0.8, ki: float = 2.0):
        self.v_nom = v_nom
        self.kp = kp
        self.ki = ki
        self.setpoint_v = v_nom
        self.integral = 0.0
        self.excitation = 0.0

    def update(self, actual_v: float, q_load_pu: float, dt: float) -> float:
        error = self.setpoint_v - actual_v
        self.integral += error * dt
        self.integral = max(0.0, min(200.0, self.integral))

        output = (self.kp * error + self.ki * self.integral) / self.v_nom + (1.0 + 0.1 * q_load_pu)
        self.excitation = max(0.0, min(1.8, output))
        return self.excitation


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

        # 1. Governor -> Torsi Mekanik -> Frekuensi (Swing Equation + Damping/Gesekan)
        p_mech_pu = self.governor.update(self.frequency_hz, p_pu, dt)
        
        # Damping/rugi-rugi mekanik agar frekuensi bisa turun saat throttle 0 (no-load)
        friction_pu = 0.08 * (self.frequency_hz / self.rated_freq)
        
        # Jika error negatif (mau melambat), kurangi juga gaya dorong secara proporsional
        net_torque_pu = p_mech_pu - p_pu - friction_pu
        df_dt = (net_torque_pu / max(0.5, 2.0 * self.inertia_sec)) * self.rated_freq
        
        self.frequency_hz += df_dt * dt
        self.frequency_hz = max(0.0, min(self.rated_freq * 1.25, self.frequency_hz))

        exc = self.avr.update(self.voltage_v, q_pu, dt)
        target_v = self.rated_v * exc * (self.frequency_hz / self.rated_freq) - (q_pu * 0.1 * self.rated_v)
        self.voltage_v += ((target_v - self.voltage_v) / 0.25) * dt
        self.voltage_v = max(0.0, self.voltage_v)
        self.update_angle(dt)


class Busbar:
    def __init__(self, name: str):
        self.name = name
        self.voltage_v = 0.0
        self.frequency_hz = 0.0
        self.phase_angle_deg = 0.0
        self.total_kw = 0.0
        self.total_kvar = 0.0
        self.feeders: List[tuple[CircuitBreaker, Feeder]] = []

    def add_feeder(self, breaker: CircuitBreaker, feeder: Feeder):
        self.feeders.append((breaker, feeder))