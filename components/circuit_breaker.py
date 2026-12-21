from dataclasses import dataclass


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