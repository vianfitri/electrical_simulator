from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QGroupBox, QGridLayout, QVBoxLayout, QPushButton,
    QLabel, QSlider, QFrame
)


class GeneratorPanel(QGroupBox):
    gcb_clicked = Signal(int, QPushButton)
    reset_trip_clicked = Signal(int)

    def __init__(self, idx: int, gen, cb, parent=None):
        super().__init__(f"Diesel Generator {idx} ({gen.name})", parent)
        self.idx = idx
        self.gen = gen
        self.cb = cb

        root = QVBoxLayout(self)
        root.setSpacing(8)

        # --- Kontrol Utama ---
        ctrl_grid = QGridLayout()

        self.btn_start = QPushButton(f"Start {gen.name}")
        self.btn_start.setCheckable(True)
        self.btn_start.toggled.connect(self._on_toggle_start)

        self.btn_cb = QPushButton(f"Close {cb.name}")
        self.btn_cb.clicked.connect(lambda: self.gcb_clicked.emit(self.idx, self.btn_cb))

        self.btn_reset = QPushButton("Reset Trip")
        self.btn_reset.setEnabled(False)
        self.btn_reset.setStyleSheet("QPushButton:enabled { background-color: #7f1d1d; border-color: #ef4444; }")
        self.btn_reset.clicked.connect(lambda: self.reset_trip_clicked.emit(self.idx))

        ctrl_grid.addWidget(self.btn_start, 0, 0)
        ctrl_grid.addWidget(self.btn_cb, 0, 1)
        ctrl_grid.addWidget(self.btn_reset, 0, 2)

        lbl_gov = QLabel(f"Governor: {gen.governor.setpoint_hz:.2f} Hz")
        sld_gov = QSlider(Qt.Horizontal)
        sld_gov.setRange(5800, 6200)
        sld_gov.setValue(int(gen.governor.setpoint_hz * 100))
        sld_gov.valueChanged.connect(
            lambda v: (
                setattr(self.gen.governor, "setpoint_hz", v / 100.0),
                lbl_gov.setText(f"Governor: {v / 100.0:.2f} Hz"),
            )
        )
        ctrl_grid.addWidget(lbl_gov, 1, 0)
        ctrl_grid.addWidget(sld_gov, 1, 1, 1, 2)

        lbl_avr = QLabel(f"AVR: {gen.avr.setpoint_v:.0f} V")
        sld_avr = QSlider(Qt.Horizontal)
        sld_avr.setRange(410, 470)
        sld_avr.setValue(int(gen.avr.setpoint_v))
        sld_avr.valueChanged.connect(
            lambda v: (
                setattr(self.gen.avr, "setpoint_v", float(v)),
                lbl_avr.setText(f"AVR: {v:.0f} V"),
            )
        )
        ctrl_grid.addWidget(lbl_avr, 2, 0)
        ctrl_grid.addWidget(sld_avr, 2, 1, 1, 2)

        root.addLayout(ctrl_grid)

        # --- Generator Monitoring Card ---
        meter_frame = QFrame()
        meter_frame.setStyleSheet(
            "QFrame { background-color: #0b1016; border: 1px solid #243242; border-radius: 5px; }"
            "QLabel { border: none; }"
        )
        m_grid = QGridLayout(meter_frame)
        m_grid.setContentsMargins(10, 8, 10, 8)
        m_grid.setSpacing(6)

        self.lbl_v = self._make_meter_label("0.0 V")
        self.lbl_i = self._make_meter_label("0.0 A")
        self.lbl_f = self._make_meter_label("0.00 Hz")
        self.lbl_kw = self._make_meter_label("0.0 kW")
        self.lbl_kvar = self._make_meter_label("0.0 kVAR")
        self.lbl_pf = self._make_meter_label("1.00")

        items = [
            ("Voltage", self.lbl_v, 0, 0),
            ("Current", self.lbl_i, 0, 1),
            ("Freq", self.lbl_f, 0, 2),
            ("Active (P)", self.lbl_kw, 1, 0),
            ("Reactive (Q)", self.lbl_kvar, 1, 1),
            ("Cos φ (PF)", self.lbl_pf, 1, 2),
        ]
        for title, val_lbl, row, col in items:
            t_lbl = QLabel(title)
            t_lbl.setStyleSheet("color: #7f91a4; font-size: 8pt;")
            t_lbl.setAlignment(Qt.AlignCenter)
            cell = QVBoxLayout()
            cell.setSpacing(1)
            cell.addWidget(t_lbl)
            cell.addWidget(val_lbl)
            m_grid.addLayout(cell, row, col)

        root.addWidget(meter_frame)

    def _make_meter_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(QFont("Consolas", 10, QFont.Bold))
        lbl.setStyleSheet("color: #38bdf8;")
        lbl.setAlignment(Qt.AlignCenter)
        return lbl

    def _on_toggle_start(self, checked: bool):
        if checked:
            self.gen.start()
            self.btn_start.setText(f"Stop {self.gen.name}")
        else:
            self.gen.stop()
            self.btn_start.setText(f"Start {self.gen.name}")

    def update_telemetry(self):
        self.lbl_v.setText(f"{self.gen.voltage_v:.1f} V")
        self.lbl_i.setText(f"{self.gen.current_amp:.1f} A")
        self.lbl_f.setText(f"{self.gen.frequency_hz:.2f} Hz")
        self.lbl_kw.setText(f"{self.gen.active_kw:.0f} kW")
        self.lbl_kvar.setText(f"{self.gen.reactive_kvar:.0f} kVAR")
        self.lbl_pf.setText(f"{self.gen.power_factor:.2f}")

        if self.cb.is_tripped:
            self.btn_cb.setText(f"{self.cb.name} TRIPPED")
            self.btn_cb.setEnabled(False)
            self.btn_reset.setEnabled(True)
        else:
            self.btn_cb.setEnabled(True)
            self.btn_cb.setText(f"Open {self.cb.name}" if self.cb.is_closed else f"Close {self.cb.name}")
            self.btn_reset.setEnabled(False)