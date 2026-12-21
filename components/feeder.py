from dataclasses import dataclass
from .electrical_load import Load


@dataclass
class Feeder:
    name: str
    load: Load
    resistance_ohm: float = 0.01

    def get_demand(self) -> tuple[float, float]:
        return self.load.active_kw, self.load.reactive_kvar