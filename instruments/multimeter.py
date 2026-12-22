import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from core.electrical_network import ElectricalNetwork, Node, Terminal


class MeterMode(str, Enum):
    VAC = "V AC"
    FREQ = "Hz"
    CONTINUITY = "CONT (Ω)"


@dataclass
class MeterReading:
    mode: MeterMode
    value: Optional[float]
    unit: str
    display_text: str
    is_live: bool = False
    is_continuous: bool = False
    note: str = ""


class DigitalMultimeter:
    """
    Multimeter virtual yang membaca langsung dari struktur Node & Terminal
    pada ElectricalNetwork tanpa bergantung pada GUI.
    """

    def __init__(self, network: ElectricalNetwork):
        self.net = network
        self.mode: MeterMode = MeterMode.VAC
        self.probe_red: Optional[Terminal] = None
        self.probe_black: Optional[Terminal] = None

    def set_mode(self, mode: MeterMode):
        self.mode = mode

    def set_probes(self, red_terminal: Optional[Terminal], black_terminal: Optional[Terminal]):
        self.probe_red = red_terminal
        self.probe_black = black_terminal

    def set_probes_by_name(self, red_name: str, black_name: str):
        self.probe_red = self.net.terminals.get(red_name)
        self.probe_black = self.net.terminals.get(black_name)

    def _same_island(self, n1: Node, n2: Node) -> bool:
        if n1.name == n2.name:
            return True
        for island in self.net.find_islands():
            if n1.name in island.nodes and n2.name in island.nodes:
                return True
        return False

    def _phasor_diff_v(self, n1: Node, n2: Node) -> float:
        """Hitung magnitude beda tegangan phasor |V1∠θ1 - V2∠θ2|."""
        a1 = math.radians(n1.phase_angle_deg)
        a2 = math.radians(n2.phase_angle_deg)
        dx = n1.voltage_v * math.cos(a1) - n2.voltage_v * math.cos(a2)
        dy = n1.voltage_v * math.sin(a1) - n2.voltage_v * math.sin(a2)
        return math.hypot(dx, dy)

    def measure(self) -> MeterReading:
        if self.probe_red is None:
            return MeterReading(self.mode, None, "", "---", note="Red probe not connected")

        n_red = self.probe_red.node
        if n_red is None:
            return MeterReading(self.mode, None, "", "OPEN", note=f"{self.probe_red.name} floating")

        # Mode Frekuensi hanya membutuhkan Probe Merah
        if self.mode == MeterMode.FREQ:
            if not n_red.is_energized:
                return MeterReading(self.mode, 0.0, "Hz", "0.00 Hz", is_live=False, note="Dead node")
            return MeterReading(
                self.mode,
                n_red.frequency_hz,
                "Hz",
                f"{n_red.frequency_hz:.2f} Hz",
                is_live=True,
                note=f"Node: {n_red.name}",
            )

        # Mode V AC dan Continuity membutuhkan kedua probe
        if self.probe_black is None:
            return MeterReading(self.mode, None, "", "---", note="Black probe not connected")

        n_blk = self.probe_black.node
        if n_blk is None:
            return MeterReading(self.mode, None, "", "OPEN", note=f"{self.probe_black.name} floating")

        if self.mode == MeterMode.VAC:
            dv = self._phasor_diff_v(n_red, n_blk)
            is_live = n_red.is_energized or n_blk.is_energized
            return MeterReading(
                self.mode,
                dv,
                "V",
                f"{dv:.1f} V",
                is_live=is_live,
                note=f"{n_red.name} ↔ {n_blk.name}",
            )

        if self.mode == MeterMode.CONTINUITY:
            if self._same_island(n_red, n_blk):
                return MeterReading(
                    self.mode,
                    0.1,
                    "Ω",
                    "0.1 Ω (BEEP)",
                    is_continuous=True,
                    note="Continuous path",
                )
            return MeterReading(
                self.mode,
                None,
                "Ω",
                "OL",
                is_continuous=False,
                note="Open circuit",
            )

        return MeterReading(self.mode, None, "", "ERR")