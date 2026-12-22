from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QGroupBox, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QComboBox, QPushButton, QFrame
)

from core.electrical_network import ElectricalNetwork, Node, Terminal
from instruments.multimeter import DigitalMultimeter, MeterMode
from instruments.clamp_meter import ClampMeter


class InstrumentPanel(QGroupBox):
    def __init__(self, network: ElectricalNetwork, parent=None):
        super().__init__("Digital Multimeter (Node / Terminal Probe)", parent)
        self.net = network
        self.meter = DigitalMultimeter(network)
        self.clamp_meter = ClampMeter(network)

        # Terminal referensi virtual 0V (Ground/Neutral) untuk memudahkan pengukuran line-to-ground
        self._gnd_terminal = Terminal(name="GND (0V REF)", owner_name="SYS", node=Node(name="GND", voltage_v=0.0))

        self._build_ui()
        self.refresh_terminals()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(6)

        # Layar LCD Digital
        lcd = QFrame()
        lcd.setStyleSheet(
            "QFrame { background-color: #081214; border: 1px solid #1e3a3f; border-radius: 5px; }"
            "QLabel { border: none; }"
        )
        lcd_layout = QVBoxLayout(lcd)
        lcd_layout.setContentsMargins(10, 6, 10, 6)
        lcd_layout.setSpacing(2)

        self.lbl_value = QLabel("--- V")
        self.lbl_value.setFont(QFont("Consolas", 18, QFont.Bold))
        self.lbl_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_value.setStyleSheet("color: #2dd4bf;")
        lcd_layout.addWidget(self.lbl_value)

        self.lbl_note = QLabel("Select probes to measure")
        self.lbl_note.setFont(QFont("Segoe UI", 8))
        self.lbl_note.setAlignment(Qt.AlignRight)
        self.lbl_note.setStyleSheet("color: #7f91a4;")
        lcd_layout.addWidget(self.lbl_note)

        root.addWidget(lcd)

        # Tombol Mode
        mode_row = QHBoxLayout()
        self._mode_btns = {}
        for mode in (MeterMode.VAC, MeterMode.FREQ, MeterMode.CONTINUITY):
            btn = QPushButton(mode.value)
            btn.setCheckable(True)
            btn.setChecked(mode == MeterMode.VAC)
            btn.clicked.connect(lambda checked, m=mode: self._select_mode(m))
            mode_row.addWidget(btn)
            self._mode_btns[mode] = btn
        root.addLayout(mode_row)

        # Dropdown Probe Merah & Hitam
        grid = QGridLayout()
        lbl_red = QLabel("Red Probe (+):")
        lbl_red.setStyleSheet("color: #ef4444; font-weight: bold;")
        self.cmb_red = QComboBox()
        self.cmb_red.currentTextChanged.connect(self._apply_probes)

        lbl_blk = QLabel("Black Probe (COM):")
        lbl_blk.setStyleSheet("color: #94a3b8; font-weight: bold;")
        self.cmb_blk = QComboBox()
        self.cmb_blk.currentTextChanged.connect(self._apply_probes)

        grid.addWidget(lbl_red, 0, 0)
        grid.addWidget(self.cmb_red, 0, 1)
        grid.addWidget(lbl_blk, 1, 0)
        grid.addWidget(self.cmb_blk, 1, 1)
        root.addLayout(grid)

        # --- Bagian Clamp Meter ---
        clamp_title = QLabel("Clamp Meter (Wire Current)")
        clamp_title.setStyleSheet("color: #38bdf8; font-weight: bold; margin-top: 6px;")
        root.addWidget(clamp_title)

        clamp_row = QHBoxLayout()
        self.cmb_wire = QComboBox()
        self.cmb_wire.currentTextChanged.connect(self._apply_clamp)
        self.lbl_clamp_val = QLabel("0.0 A")
        self.lbl_clamp_val.setFont(QFont("Consolas", 13, QFont.Bold))
        self.lbl_clamp_val.setStyleSheet("color: #facc15; min-width: 90px;")
        self.lbl_clamp_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        clamp_row.addWidget(self.cmb_wire, stretch=1)
        clamp_row.addWidget(self.lbl_clamp_val)
        root.addLayout(clamp_row)

        self.lbl_clamp_note = QLabel("Select a wire to clamp")
        self.lbl_clamp_note.setFont(QFont("Segoe UI", 8))
        self.lbl_clamp_note.setStyleSheet("color: #7f91a4;")
        root.addWidget(self.lbl_clamp_note)

    def refresh_terminals(self):
        term_names = sorted(self.net.terminals.keys())
        self.cmb_red.blockSignals(True)
        self.cmb_blk.blockSignals(True)

        self.cmb_red.clear()
        self.cmb_blk.clear()

        self.cmb_red.addItems(term_names)
        self.cmb_blk.addItem(self._gnd_terminal.name)
        self.cmb_blk.addItems(term_names)

        # Default awal: ukur tegangan GCB-1.OUT (MSB-440V) terhadap GND
        default_red = "GCB-1.OUT" if "GCB-1.OUT" in term_names else (term_names[0] if term_names else "")
        if default_red:
            self.cmb_red.setCurrentText(default_red)
        self.cmb_blk.setCurrentText(self._gnd_terminal.name)

        self.cmb_red.blockSignals(False)
        self.cmb_blk.blockSignals(False)
        self._apply_probes()

        wire_names = [w.name for w in self.net.wires]
        self.cmb_wire.blockSignals(True)
        self.cmb_wire.clear()
        self.cmb_wire.addItems(wire_names)
        if wire_names:
            self.cmb_wire.setCurrentText(wire_names[0])
        self.cmb_wire.blockSignals(False)
        self._apply_clamp()

    def _select_mode(self, mode: MeterMode):
        self.meter.set_mode(mode)
        for m, btn in self._mode_btns.items():
            btn.setChecked(m == mode)
        self.update_reading()

    def _resolve_terminal(self, name: str) -> Terminal | None:
        if name == self._gnd_terminal.name:
            return self._gnd_terminal
        return self.net.terminals.get(name)

    def _apply_probes(self):
        red = self._resolve_terminal(self.cmb_red.currentText())
        blk = self._resolve_terminal(self.cmb_blk.currentText())
        self.meter.set_probes(red, blk)
        self.update_reading()

    def _apply_clamp(self):
        self.clamp_meter.clamp_wire_by_name(self.cmb_wire.currentText())
        self.update_reading()

    def update_reading(self):
        reading = self.meter.measure()
        self.lbl_value.setText(reading.display_text)
        self.lbl_note.setText(reading.note)

        if reading.mode == MeterMode.CONTINUITY:
            color = "#2ecc71" if reading.is_continuous else "#94a3b8"
        elif reading.is_live:
            color = "#facc15"
        else:
            color = "#2dd4bf"
        self.lbl_value.setStyleSheet(f"color: {color};")

        c_reading = self.clamp_meter.measure()
        self.lbl_clamp_val.setText(c_reading.display_text)
        self.lbl_clamp_note.setText(c_reading.note)
        if c_reading.is_broken:
            self.lbl_clamp_val.setStyleSheet("color: #e74c3c; min-width: 90px;")
        elif c_reading.current_amp > 0.1:
            self.lbl_clamp_val.setStyleSheet("color: #facc15; min-width: 90px;")
        else:
            self.lbl_clamp_val.setStyleSheet("color: #2dd4bf; min-width: 90px;")