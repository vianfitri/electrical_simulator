from typing import List
from .circuit_breaker import CircuitBreaker
from .feeder import Feeder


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