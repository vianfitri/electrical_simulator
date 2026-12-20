from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QGroupBox, QGridLayout, QSlider
)
from core import MarinePowerSystem
from ui.widgets import SynchroscopeWidget, SingleLineDiagramWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Marine Electrical Simulator — Milestone 2 (Parallel & SLD)")
        self.resize(1020, 680)
        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #0e141b; color: #dce4ec; font-family: 'Segoe UI'; }
            QGroupBox { border: 1px solid #2c3e50; border-radius: 6px; margin-top: 8px; padding-top: 10px; font-weight: bold; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #4ea8de; }
            QPushButton { background-color: #1f2b3a; border: 1px solid #33475b; padding: 6px 10px; border-radius: 4px; }
            QPushButton:checked { background-color: #1e6f43; border-color: #2ecc71; }
        """)

        self.sim = MarinePowerSystem()
        self.dt = 0.05  # 20 Hz

        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(int(self.dt * 1000))

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        # Single-Line Diagram di bagian atas
        self.sld = SingleLineDiagramWidget(self.sim)
        main_layout.addWidget(self.sld)

        # Panel Tengah: DG-1 | Synchroscope | DG-2
        mid_layout = QHBoxLayout()
        mid_layout.addWidget(self._build_gen_panel(1))
        self.sync_widget = SynchroscopeWidget()
        mid_layout.addWidget(self.sync_widget)
        mid_layout.addWidget(self._build_gen_panel(2))
        main_layout.addLayout(mid_layout)

        # Panel Feeder / Load
        load_box = QGroupBox("Feeders & Loads")
        load_layout = QHBoxLayout(load_box)
        for cb, feeder in self.sim.busbar.feeders:
            btn = self._make_load_btn(f"{feeder.load.name}\n({feeder.load.rated_kw:.0f} kW)", cb, feeder)
            load_layout.addWidget(btn)
        main_layout.addWidget(load_box)

        # Status Bar / Log Sinkronisasi
        self.lbl_status = QLabel("Ready. Start DG-1 dan close GCB-1 untuk Dead-Bus Energize.")
        self.lbl_status.setStyleSheet("color: #f1c40f; padding: 4px; font-weight: bold;")
        main_layout.addWidget(self.lbl_status)

    def _build_gen_panel(self, idx: int) -> QGroupBox:
        gen = self.sim.gen1 if idx == 1 else self.sim.gen2
        cb = self.sim.gen1_cb if idx == 1 else self.sim.gen2_cb

        box = QGroupBox(f"Diesel Generator {idx} ({gen.name})")
        grid = QGridLayout(box)

        btn_start = QPushButton(f"Start {gen.name}")
        btn_start.setCheckable(True)
        btn_start.toggled.connect(lambda c: (gen.start() if c else gen.stop(),
                                             btn_start.setText(f"Stop {gen.name}" if c else f"Start {gen.name}")))

        btn_cb = QPushButton(f"Close {cb.name}")
        btn_cb.clicked.connect(lambda: self._handle_gcb(idx, btn_cb))

        grid.addWidget(btn_start, 0, 0)
        grid.addWidget(btn_cb, 0, 1)

        # Governor Speed/Freq Setpoint Slider (58.0 - 62.0 Hz)
        lbl_gov = QLabel(f"Governor: {gen.governor.setpoint_hz:.2f} Hz")
        sld_gov = QSlider(Qt.Horizontal)
        sld_gov.setRange(5800, 6200)
        sld_gov.setValue(6000)
        sld_gov.valueChanged.connect(lambda v: (setattr(gen.governor, "setpoint_hz", v / 100.0),
                                                lbl_gov.setText(f"Governor: {v / 100.0:.2f} Hz")))
        grid.addWidget(lbl_gov, 1, 0)
        grid.addWidget(sld_gov, 1, 1)

        # AVR Voltage Setpoint Slider (410 - 470 V)
        lbl_avr = QLabel(f"AVR: {gen.avr.setpoint_v:.0f} V")
        sld_avr = QSlider(Qt.Horizontal)
        sld_avr.setRange(410, 470)
        sld_avr.setValue(440)
        sld_avr.valueChanged.connect(lambda v: (setattr(gen.avr, "setpoint_v", float(v)),
                                                lbl_avr.setText(f"AVR: {v:.0f} V")))
        grid.addWidget(lbl_avr, 2, 0)
        grid.addWidget(sld_avr, 2, 1)

        if idx == 1:
            self.btn_gcb1 = btn_cb
        else:
            self.btn_gcb2 = btn_cb

        return box

    def _handle_gcb(self, idx: int, btn: QPushButton):
        cb = self.sim.gen1_cb if idx == 1 else self.sim.gen2_cb
        if cb.is_closed:
            cb.open()
            btn.setText(f"Close {cb.name}")
            self.lbl_status.setText(f"{cb.name} OPENED.")
        else:
            ok, msg = self.sim.try_close_gcb(idx)
            self.lbl_status.setText(msg)
            if ok:
                btn.setText(f"Open {cb.name}")

    def _make_load_btn(self, title: str, cb, feeder) -> QPushButton:
        btn = QPushButton(f"{title}\nOFF")
        btn.setCheckable(True)
        def on_toggle(checked: bool):
            if checked:
                cb.close()
                feeder.load.is_on = True
                btn.setText(f"{title}\nON")
            else:
                feeder.load.is_on = False
                cb.open()
                btn.setText(f"{title}\nOFF")
        btn.toggled.connect(on_toggle)
        return btn

    def _on_tick(self):
        self.sim.step(self.dt)
        self.sld.update()

        target = self.sim.gen2 if self.sim.sync_target == "DG-2" else self.sim.gen1
        dv, df, ang, ok = self.sim.get_sync_status(target)
        self.sync_widget.set_data(self.sim.sync_target, ang, dv, df, ok)