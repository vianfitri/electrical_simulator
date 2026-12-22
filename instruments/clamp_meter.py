import math
from dataclasses import dataclass
from typing import Optional

from core.electrical_network import ElectricalNetwork, Wire


@dataclass
class ClampReading:
    wire_name: str
    current_amp: float
    display_text: str
    is_live: bool = False
    is_broken: bool = False
    note: str = ""


class ClampMeter:
    """
    Clamp meter virtual yang menjepit langsung objek Wire pada ElectricalNetwork
    untuk membaca arus RMS 3-fasa (Ampere).
    """

    def __init__(self, network: ElectricalNetwork):
        self.net = network
        self.clamped_wire: Optional[Wire] = None

    def clamp_wire(self, wire: Optional[Wire]):
        self.clamped_wire = wire

    def clamp_wire_by_name(self, wire_name: str):
        self.clamped_wire = next((w for w in self.net.wires if w.name == wire_name), None)

    def _compute_wire_current(self, wire: Wire) -> tuple[float, bool, str]:
        if wire.is_broken:
            return 0.0, False, "Wire broken (open circuit)"

        node = wire.t_from.node or wire.t_to.node
        if node is None or not node.is_energized or node.voltage_v < 1.0:
            return 0.0, False, "De-energized conductor"

        # 1. Cek apakah kabel terhubung langsung ke Generator
        for gen, term in self.net._attached_generators:
            if term.name == wire.t_from.name or term.name == wire.t_to.name:
                # Arus hanya mengalir jika breaker generator tertutup
                return gen.current_amp, True, f"Generator feeder: {gen.name}"

        # 2. Cek apakah kabel terhubung langsung ke Load / Feeder
        for load, term in self.net._attached_loads:
            if term.name == wire.t_from.name or term.name == wire.t_to.name:
                if not load.is_on:
                    return 0.0, True, f"{load.name} (OFF)"
                apparent_kva = math.hypot(load.active_kw, load.reactive_kvar)
                amp = (apparent_kva * 1000.0) / (math.sqrt(3) * node.voltage_v)
                return amp, True, f"Load feeder: {load.name}"

        return 0.0, True, f"Node: {node.name}"

    def measure(self) -> ClampReading:
        if self.clamped_wire is None:
            return ClampReading("---", 0.0, "--- A", note="Select a wire to clamp")

        amp, is_live, note = self._compute_wire_current(self.clamped_wire)
        return ClampReading(
            wire_name=self.clamped_wire.name,
            current_amp=amp,
            display_text=f"{amp:.1f} A",
            is_live=is_live,
            is_broken=self.clamped_wire.is_broken,
            note=note,
        )