from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QGroupBox
)
from config.system_config import SIM_DT_SEC
from core import MarinePowerSystem
from diagrams.single_line_diagram import SingleLineDiagramWidget
from ui.generator_panel import GeneratorPanel
from ui.switchboard_panel import SynchroscopeWidget
from ui.alarm_panel import AlarmPanel
from ui.instrument_panel import InstrumentPanel


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Marine Electrical Simulator — Milestone 2 (Refactored)")
        self.resize(1020, 680)
        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #0e141b; color: #dce4ec; font-family: 'Segoe UI'; }
            QGroupBox { border: 1px solid #2c3e50; border-radius: 6px; margin-top: 8px; padding-top: 10px; font-weight: bold; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #4ea8de; }
            QPushButton { background-color: #1f2b3a; border: 1px solid #33475b; padding: 6px 10px; border-radius: 4px; }
            QPushButton:checked { background-color: #1e6f43; border-color: #2ecc71; }
        """)

        self.sim = MarinePowerSystem()
        self.dt = SIM_DT_SEC

        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(int(self.dt * 1000))

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        self.sld = SingleLineDiagramWidget(self.sim)
        main_layout.addWidget(self.sld)

        mid_layout = QHBoxLayout()
        self.gen1_panel = GeneratorPanel(1, self.sim.gen1, self.sim.gen1_cb)
        self.gen1_panel.gcb_clicked.connect(self._handle_gcb)
        self.gen1_panel.reset_trip_clicked.connect(self.sim.reset_gcb_trip)
        mid_layout.addWidget(self.gen1_panel)

        self.sync_widget = SynchroscopeWidget()
        mid_layout.addWidget(self.sync_widget)

        self.gen2_panel = GeneratorPanel(2, self.sim.gen2, self.sim.gen2_cb)
        self.gen2_panel.gcb_clicked.connect(self._handle_gcb)
        self.gen2_panel.reset_trip_clicked.connect(self.sim.reset_gcb_trip)
        mid_layout.addWidget(self.gen2_panel)
        main_layout.addLayout(mid_layout)

        load_box = QGroupBox("Feeders & Loads")
        load_layout = QHBoxLayout(load_box)
        for cb, feeder in self.sim.busbar.feeders:
            btn = self._make_load_btn(f"{feeder.load.name}\n({feeder.load.rated_kw:.0f} kW)", cb, feeder)
            load_layout.addWidget(btn)
        main_layout.addWidget(load_box)

        bottom_layout = QHBoxLayout()
        self.alarm_panel = AlarmPanel(self.sim.events)
        self.instrument_panel = InstrumentPanel(self.sim.net)
        bottom_layout.addWidget(self.alarm_panel, stretch=2)
        bottom_layout.addWidget(self.instrument_panel, stretch=1)
        main_layout.addLayout(bottom_layout)

        self.lbl_status = QLabel("Ready. Start DG-1 dan close GCB-1 untuk Dead-Bus Energize.")
        self.lbl_status.setStyleSheet("color: #f1c40f; padding: 4px; font-weight: bold;")
        main_layout.addWidget(self.lbl_status)

    def _handle_gcb(self, idx: int, btn: QPushButton):
        cb = self.sim.gen1_cb if idx == 1 else self.sim.gen2_cb
        if cb.is_closed:
            cb.open()
            btn.setText(f"Close {cb.name}")
            self.sim.events.info(cb.name, f"{cb.name} OPENED by operator.")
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
        self.instrument_panel.update_reading()
        self.gen1_panel.update_telemetry()
        self.gen2_panel.update_telemetry()

        target = self.sim.gen2 if self.sim.sync_target == "DG-2" else self.sim.gen1
        dv, df, ang, ok = self.sim.get_sync_status(target)
        self.sync_widget.set_data(self.sim.sync_target, ang, dv, df, ok)