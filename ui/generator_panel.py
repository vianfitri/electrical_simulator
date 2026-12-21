from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGroupBox, QGridLayout, QPushButton, QLabel, QSlider


class GeneratorPanel(QGroupBox):
    gcb_clicked = Signal(int, QPushButton)

    def __init__(self, idx: int, gen, cb, parent=None):
        super().__init__(f"Diesel Generator {idx} ({gen.name})", parent)
        self.idx = idx
        self.gen = gen
        self.cb = cb

        grid = QGridLayout(self)

        btn_start = QPushButton(f"Start {gen.name}")
        btn_start.setCheckable(True)
        btn_start.toggled.connect(self._on_toggle_start)
        self.btn_start = btn_start

        self.btn_cb = QPushButton(f"Close {cb.name}")
        self.btn_cb.clicked.connect(lambda: self.gcb_clicked.emit(self.idx, self.btn_cb))

        grid.addWidget(self.btn_start, 0, 0)
        grid.addWidget(self.btn_cb, 0, 1)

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
        grid.addWidget(lbl_gov, 1, 0)
        grid.addWidget(sld_gov, 1, 1)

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
        grid.addWidget(lbl_avr, 2, 0)
        grid.addWidget(sld_avr, 2, 1)

    def _on_toggle_start(self, checked: bool):
        if checked:
            self.gen.start()
            self.btn_start.setText(f"Stop {self.gen.name}")
        else:
            self.gen.stop()
            self.btn_start.setText(f"Start {self.gen.name}")