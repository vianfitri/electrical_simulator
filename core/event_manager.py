from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, List


class EventLevel(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ALARM = "ALARM"
    TRIP = "TRIP"


@dataclass
class SystemEvent:
    timestamp: str
    level: EventLevel
    source: str
    message: str
    acknowledged: bool = False
    event_id: int = field(default=0)

    def format_line(self) -> str:
        ack_tag = "" if self.level == EventLevel.INFO or self.acknowledged else " [UNACK]"
        return f"[{self.timestamp}] [{self.level.value:<7}] {self.source}: {self.message}{ack_tag}"


class EventManager:
    def __init__(self, max_history: int = 200):
        self.max_history = max_history
        self._events: List[SystemEvent] = []
        self._listeners: List[Callable[[SystemEvent], None]] = []
        self._next_id = 1

    def add_listener(self, callback: Callable[[SystemEvent], None]):
        if callback not in self._listeners:
            self._listeners.append(callback)

    def emit(self, level: EventLevel, source: str, message: str) -> SystemEvent:
        evt = SystemEvent(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            level=level,
            source=source,
            message=message,
            acknowledged=(level == EventLevel.INFO),
            event_id=self._next_id,
        )
        self._next_id += 1
        self._events.append(evt)
        if len(self._events) > self.max_history:
            self._events.pop(0)

        for cb in self._listeners:
            cb(evt)
        return evt

    def info(self, source: str, message: str) -> SystemEvent:
        return self.emit(EventLevel.INFO, source, message)

    def warning(self, source: str, message: str) -> SystemEvent:
        return self.emit(EventLevel.WARNING, source, message)

    def alarm(self, source: str, message: str) -> SystemEvent:
        return self.emit(EventLevel.ALARM, source, message)

    def trip(self, source: str, message: str) -> SystemEvent:
        return self.emit(EventLevel.TRIP, source, message)

    @property
    def events(self) -> List[SystemEvent]:
        return list(self._events)

    @property
    def unacked_count(self) -> int:
        return sum(1 for e in self._events if not e.acknowledged)

    def acknowledge_all(self):
        for e in self._events:
            e.acknowledged = True

    def clear(self):
        self._events.clear()