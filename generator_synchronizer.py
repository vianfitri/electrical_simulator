import sys
import math
import random
from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QLinearGradient
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QPushButton, QSlider, QFrame, QTextEdit
)

# ==========================================
# WARNA & TEMA PANEL (DARK INDUSTRIAL)
# ==========================================
BG_MAIN = "#0d1117"
BG_CARD = "#161b22"
BORDER_CARD = "#30363d"
TEXT_PRIMARY = "#e6edf3"
TEXT_MUTED = "#8b949e"

COLOR_OK = "#2ea043"       # Hijau
COLOR_WARN = "#d29922"     # Kuning/Amber
COLOR_ALARM = "#f85149"    # Merah
COLOR_INFO = "#58a6ff"     # Biru
COLOR_BUS = "#4ea8de"


# ==========================================
# WIDGET: ANALOG GAUGE METER (CUSTOM DRAW)
# ==========================================
class AnalogGauge(QWidget):
    def __init__(self, title, unit, min_val, max_val, safe_min, safe_max, parent=None):
        super().__init__(parent)
        self.title = title
        self.unit = unit
        self.min_val = min_val
        self.max_val = max_val
        self.safe_min = safe_min
        self.safe_max = safe_max
        self.value = min_val
        self.setMinimumSize(130, 130)

    def set_value(self, val):
        self.value = max(self.min_val, min(self.max_val, val))
        self.update()

    def _val_to_angle(self, val):
        # Rentang sudut: 225 derajat (kiri bawah) s/d -45 derajat (kanan bawah) -> total 270 deg
        ratio = (val - self.min_val) / (self.max_val - self.min_val)
        return 225.0 - (ratio * 270.0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        size = min(w, h)
        cx, cy = w / 2, h / 2
        radius = size * 0.42

        # Background bezel
        painter.setPen(QPen(QColor("#2b333f"), 2))
        painter.setBrush(QColor("#0f141a"))
        painter.drawEllipse(QPointF(cx, cy), radius + 6, radius + 6)

        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        # Draw track background (270 deg)
        pen_bg = QPen(QColor("#212832"), 6, Qt.SolidLine, Qt.FlatCap)
        painter.setPen(pen_bg)
        painter.drawArc(rect, int(-45 * 16), int(270 * 16))

        # Draw safe zone arc (Green)
        a_start = self._val_to_angle(self.safe_max)
        a_end = self._val_to_angle(self.safe_min)
        pen_safe = QPen(QColor(COLOR_OK), 6, Qt.SolidLine, Qt.FlatCap)
        painter.setPen(pen_safe)
        painter.drawArc(rect, int(a_start * 16), int((a_end - a_start) * 16))

        # Ticks
        painter.setPen(QPen(QColor("#6e7681"), 1.5))
        steps = 10
        for i in range(steps + 1):
            val = self.min_val + (self.max_val - self.min_val) * (i / steps)
            ang = math.radians(self._val_to_angle(val))
            r_in = radius - 10 if i % 2 == 0 else radius - 6
            r_out = radius - 1
            x1 = cx + r_in * math.cos(ang)
            y1 = cy - r_in * math.sin(ang)
            x2 = cx + r_out * math.cos(ang)
            y2 = cy - r_out * math.sin(ang)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Needle
        ang_rad = math.radians(self._val_to_angle(self.value))
        nx = cx + (radius - 12) * math.cos(ang_rad)
        ny = cy - (radius - 12) * math.sin(ang_rad)

        is_safe = self.safe_min <= self.value <= self.safe_max
        needle_color = QColor("#e6edf3") if is_safe else QColor(COLOR_ALARM)

        painter.setPen(QPen(needle_color, 2.5, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx, cy), QPointF(nx, ny))

        # Center cap
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#58a6ff"))
        painter.drawEllipse(QPointF(cx, cy), 4.5, 4.5)

        # Title & Digital Readout
        painter.setPen(QColor(TEXT_MUTED))
        painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
        painter.drawText(QRectF(cx - radius, cy - radius * 0.45, radius * 2, 18), Qt.AlignCenter, self.title)

        painter.setPen(QColor(TEXT_PRIMARY) if is_safe else QColor(COLOR_ALARM))
        painter.setFont(QFont("Consolas", 11, QFont.Bold))
        val_str = f"{self.value:.2f}" if self.unit == "" else f"{self.value:.1f}"
        painter.drawText(QRectF(cx - radius, cy + radius * 0.35, radius * 2, 20), Qt.AlignCenter, val_str)

        painter.setPen(QColor(TEXT_MUTED))
        painter.setFont(QFont("Segoe UI", 7))
        painter.drawText(QRectF(cx - radius, cy + radius * 0.62, radius * 2, 14), Qt.AlignCenter, self.unit)


# ==========================================
# WIDGET: PHASE SEQUENCE MONITOR (R-S-T)
# ==========================================
class PhaseMonitorWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.active = False
        self.angle = 0.0
        self.setMinimumSize(110, 110)

    def update_state(self, active, delta_angle=12.0):
        self.active = active
        if active:
            self.angle = (self.angle + delta_angle) % 360.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        r = min(w, h) * 0.36

        painter.setPen(QPen(QColor("#30363d"), 2))
        painter.setBrush(QColor("#0f141a"))
        painter.drawEllipse(QPointF(cx, cy), r + 10, r + 10)

        labels = [("R", -90, "#f85149"), ("S", 30, "#d29922"), ("T", 150, "#58a6ff")]
        for text, deg, col in labels:
            rad = math.radians(deg)
            lx = cx + r * math.cos(rad)
            ly = cy + r * math.sin(rad)
            c = QColor(col) if self.active else QColor("#2b333f")
            painter.setBrush(c)
            painter.setPen(QPen(QColor("#e6edf3" if self.active else "#484f58"), 1))
            painter.drawEllipse(QPointF(lx, ly), 6, 6)

            tx = cx + (r + 18) * math.cos(rad)
            ty = cy + (r + 18) * math.sin(rad)
            painter.setPen(QColor(TEXT_PRIMARY if self.active else TEXT_MUTED))
            painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
            painter.drawText(QRectF(tx - 10, ty - 8, 20, 16), Qt.AlignCenter, text)

        # Rotating arrow indicator
        if self.active:
            rad = math.radians(self.angle - 90)
            ax = cx + (r * 0.65) * math.cos(rad)
            ay = cy + (r * 0.65) * math.sin(rad)
            painter.setPen(QPen(QColor(COLOR_OK), 2.5, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(cx, cy), QPointF(ax, ay))

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(COLOR_OK if self.active else "#484f58"))
        painter.drawEllipse(QPointF(cx, cy), 3.5, 3.5)


# ==========================================
# WIDGET: SYNCHROSCOPE (360 DEGREE)
# ==========================================
class SynchroscopeWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.phase_deg = 0.0  # 0 deg = 12 o'clock (IN PHASE)
        self.is_sync_ok = False
        self.active = False
        self.setMinimumSize(210, 210)

    def set_state(self, phase_deg, is_sync_ok, active):
        self.phase_deg = phase_deg % 360.0
        self.is_sync_ok = is_sync_ok
        self.active = active
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        size = min(w, h)
        cx, cy = w / 2, h / 2
        radius = size * 0.43

        # Outer housing
        painter.setPen(QPen(QColor("#3c4654"), 3))
        painter.setBrush(QColor("#0a0e14"))
        painter.drawEllipse(QPointF(cx, cy), radius + 6, radius + 6)

        # Target green zone at 12 o'clock (±12 deg)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        painter.setPen(QPen(QColor(COLOR_OK), 8, Qt.SolidLine, Qt.FlatCap))
        painter.drawArc(rect, int((90 - 12) * 16), int(24 * 16))

        # Labels SLOW / FAST
        painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
        painter.setPen(QColor(COLOR_WARN))
        painter.drawText(QRectF(cx - radius * 0.85, cy - radius * 0.55, 50, 16), Qt.AlignLeft, "◀ SLOW")
        painter.drawText(QRectF(cx + radius * 0.85 - 50, cy - radius * 0.55, 50, 16), Qt.AlignRight, "FAST ▶")

        # 12 o'clock marker
        painter.setPen(QPen(QColor(COLOR_OK), 2.5))
        painter.drawLine(QPointF(cx, cy - radius - 4), QPointF(cx, cy - radius + 12))

        # Degree ticks
        painter.setPen(QPen(QColor("#6e7681"), 1.2))
        for deg in range(0, 360, 15):
            if deg == 0:
                continue
            rad = math.radians(deg - 90)
            r_in = radius - 10 if deg % 45 == 0 else radius - 5
            x1 = cx + r_in * math.cos(rad)
            y1 = cy + r_in * math.sin(rad)
            x2 = cx + radius * math.cos(rad)
            y2 = cy + radius * math.sin(rad)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Needle
        if self.active:
            rad = math.radians(self.phase_deg - 90.0)
            nx = cx + (radius - 14) * math.cos(rad)
            ny = cy + (radius - 14) * math.sin(rad)
            bx = cx - 18 * math.cos(rad)
            by = cy - 18 * math.sin(rad)

            col = QColor(COLOR_OK) if self.is_sync_ok else QColor("#e6edf3")
            painter.setPen(QPen(col, 3.5, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(bx, by), QPointF(nx, ny))
        else:
            painter.setPen(QColor(TEXT_MUTED))
            painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
            painter.drawText(QRectF(cx - 50, cy - 10, 100, 20), Qt.AlignCenter, "STANDBY")

        # Center hub
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(COLOR_OK if (self.active and self.is_sync_ok) else "#30363d"))
        painter.drawEllipse(QPointF(cx, cy), 8, 8)

        painter.setPen(QColor(TEXT_MUTED))
        painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
        painter.drawText(QRectF(cx - 60, cy + radius * 0.45, 120, 18), Qt.AlignCenter, "SYNCHROSCOPE")


# ==========================================
# KOMPONEN INDIKATOR LED
# ==========================================
class StatusLed(QWidget):
    def __init__(self, label, color=COLOR_OK, parent=None):
        super().__init__(parent)
        self.on = False
        self.on_color = color
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(6)

        self.dot = QLabel()
        self.dot.setFixedSize(12, 12)
        self.lbl = QLabel(label)
        self.lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; font-weight: bold;")
        layout.addWidget(self.dot)
        layout.addWidget(self.lbl)
        self.set_state(False)

    def set_state(self, is_on, color_override=None):
        self.on = is_on
        col = color_override if color_override else self.on_color
        if is_on:
            self.dot.setStyleSheet(f"background-color: {col}; border-radius: 6px; border: 1px solid #ffffff;")
            self.lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 11px; font-weight: bold;")
        else:
            self.dot.setStyleSheet("background-color: #21262d; border-radius: 6px; border: 1px solid #30363d;")
            self.lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; font-weight: bold;")


# ==========================================
# PANEL GENERATOR (GEN 1 / GEN 2)
# ==========================================
class GeneratorPanel(QFrame):
    def __init__(self, gen_id, name, on_cb_toggle, parent=None):
        super().__init__(parent)
        self.gen_id = gen_id
        self.name = name
        self.on_cb_toggle = on_cb_toggle

        # State
        self.running = False
        self.cb_closed = False
        self.voltage = 0.0
        self.freq = 0.0
        self.cos_phi = 0.85

        self.setStyleSheet(f"""
            QFrame#GenPanel {{
                background-color: {BG_CARD};
                border: 1px solid {BORDER_CARD};
                border-radius: 10px;
            }}
        """)
        self.setObjectName("GenPanel")

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # Header
        hdr = QHBoxLayout()
        title = QLabel(self.name)
        title.setStyleSheet(f"color: {COLOR_INFO}; font-size: 15px; font-weight: bold;")
        self.led_run = StatusLed("RUNNING", COLOR_OK)
        self.led_cb = StatusLed("CB CLOSED", COLOR_WARN)
        hdr.addWidget(title)
        hdr.addStretch()
        hdr.addWidget(self.led_run)
        hdr.addWidget(self.led_cb)
        layout.addLayout(hdr)

        # Gauges Row
        gauges_layout = QHBoxLayout()
        self.gauge_v = AnalogGauge("VOLTAGE", "V", 0, 500, 380, 420)
        self.gauge_f = AnalogGauge("FREQUENCY", "Hz", 45, 55, 49.5, 50.5)
        self.gauge_cos = AnalogGauge("COS φ", "", 0.5, 1.0, 0.80, 0.98)
        gauges_layout.addWidget(self.gauge_v)
        gauges_layout.addWidget(self.gauge_f)
        gauges_layout.addWidget(self.gauge_cos)
        layout.addLayout(gauges_layout)

        # Phase monitor + Sliders
        mid_layout = QHBoxLayout()
        self.phase_mon = PhaseMonitorWidget()
        mid_layout.addWidget(self.phase_mon)

        ctrl_layout = QVBoxLayout()
        ctrl_layout.setSpacing(6)

        # Governor / Speed slider
        lbl_f = QLabel("Governor / Speed (Hz):")
        lbl_f.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        self.slider_gov = QSlider(Qt.Horizontal)
        self.slider_gov.setRange(470, 530)  # 47.0 - 53.0 Hz
        self.slider_gov.setValue(500)

        # AVR / Voltage slider
        lbl_v = QLabel("AVR / Excitation (V):")
        lbl_v.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        self.slider_avr = QSlider(Qt.Horizontal)
        self.slider_avr.setRange(350, 450)
        self.slider_avr.setValue(400)

        ctrl_layout.addWidget(lbl_f)
        ctrl_layout.addWidget(self.slider_gov)
        ctrl_layout.addWidget(lbl_v)
        ctrl_layout.addWidget(self.slider_avr)
        mid_layout.addLayout(ctrl_layout)
        layout.addLayout(mid_layout)

        # Buttons: Engine Start/Stop & Breaker
        btn_layout = QHBoxLayout()
        self.btn_engine = QPushButton("START ENGINE")
        self.btn_engine.setStyleSheet(self._btn_style("#238636"))
        self.btn_engine.clicked.connect(self.toggle_engine)

        self.btn_cb = QPushButton("CLOSE BREAKER (CB)")
        self.btn_cb.setStyleSheet(self._btn_style("#30363d"))
        self.btn_cb.clicked.connect(lambda: self.on_cb_toggle(self.gen_id))

        btn_layout.addWidget(self.btn_engine)
        btn_layout.addWidget(self.btn_cb)
        layout.addLayout(btn_layout)

    def _btn_style(self, bg_hex):
        return f"""
            QPushButton {{
                background-color: {bg_hex};
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 12px;
                font-weight: bold;
                font-size: 12px;
            }}
            QPushButton:hover {{ opacity: 0.9; }}
        """

    def toggle_engine(self):
        self.running = not self.running
        if self.running:
            self.btn_engine.setText("STOP ENGINE")
            self.btn_engine.setStyleSheet(self._btn_style("#da3633"))
        else:
            self.cb_closed = False
            self.btn_engine.setText("START ENGINE")
            self.btn_engine.setStyleSheet(self._btn_style("#238636"))
            self.update_cb_ui()

    def update_cb_ui(self):
        if self.cb_closed:
            self.btn_cb.setText("OPEN BREAKER (TRIP)")
            self.btn_cb.setStyleSheet(self._btn_style("#d29922"))
            self.led_cb.set_state(True, COLOR_WARN)
        else:
            self.btn_cb.setText("CLOSE BREAKER (CB)")
            self.btn_cb.setStyleSheet(self._btn_style("#30363d"))
            self.led_cb.set_state(False)

    def step_physics(self, bus_active, dt):
        target_v = self.slider_avr.value() if self.running else 0.0
        target_f = (self.slider_gov.value() / 10.0) if self.running else 0.0

        # Smoothing seperti inersia mesin
        rate = 2.5 * dt
        self.voltage += (target_v - self.voltage) * rate
        self.freq += (target_f - self.freq) * rate

        if self.running:
            # Simulasi jitter kecil realistis
            v_disp = self.voltage + random.uniform(-0.3, 0.3)
            f_disp = self.freq + random.uniform(-0.02, 0.02)
            self.cos_phi = 0.85 + (0.08 if self.cb_closed else 0.0) + random.uniform(-0.01, 0.01)
            self.cos_phi = max(0.5, min(0.99, self.cos_phi))
        else:
            v_disp, f_disp, self.cos_phi = 0.0, 0.0, 0.5

        self.gauge_v.set_value(v_disp)
        self.gauge_f.set_value(f_disp)
        self.gauge_cos.set_value(self.cos_phi)
        self.led_run.set_state(self.running and self.freq > 10.0)
        self.phase_mon.update_state(self.running and self.voltage > 100.0, delta_angle=(f_disp * 0.4))


# ==========================================
# MAIN WINDOW: SWITCHBOARD & SYNCHRONIZER
# ==========================================
class SynchronizerMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Generator 1 & 2 Synchronizer Switchboard — PySide6")
        self.resize(1200, 680)
        self.setStyleSheet(f"background-color: {BG_MAIN}; color: {TEXT_PRIMARY};")

        self.phase_angle_deg = 0.0
        self.auto_sync_enabled = False

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(12)

        # Top Bar Busbar Status
        top_bar = QFrame()
        top_bar.setStyleSheet(f"background-color: {BG_CARD}; border: 1px solid {BORDER_CARD}; border-radius: 8px;")
        tb_layout = QHBoxLayout(top_bar)
        title_app = QLabel("⚡ MAIN SWITCHBOARD — PARALLEL GENERATOR SYNCHRONIZER")
        title_app.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {TEXT_PRIMARY};")
        self.lbl_bus_status = QLabel("BUSBAR: DEAD (0V / 0Hz)")
        self.lbl_bus_status.setStyleSheet(f"font-family: Consolas; font-size: 13px; font-weight: bold; color: {TEXT_MUTED};")
        tb_layout.addWidget(title_app)
        tb_layout.addStretch()
        tb_layout.addWidget(self.lbl_bus_status)
        main_layout.addWidget(top_bar)

        # Middle 3-column layout: Gen 1 | Synchroscope | Gen 2
        mid_layout = QHBoxLayout()
        mid_layout.setSpacing(12)

        self.gen1 = GeneratorPanel(1, "GENERATOR 1 (DG-01)", self.handle_cb_toggle)
        self.gen2 = GeneratorPanel(2, "GENERATOR 2 (DG-02)", self.handle_cb_toggle)

        # Center Synchronizer Column
        sync_card = QFrame()
        sync_card.setFixedWidth(280)
        sync_card.setStyleSheet(f"background-color: {BG_CARD}; border: 1px solid {BORDER_CARD}; border-radius: 10px;")
        sync_layout = QVBoxLayout(sync_card)
        sync_layout.setAlignment(Qt.AlignTop)
        sync_layout.setSpacing(10)

        lbl_sync = QLabel("SYNCHRONIZER UNIT")
        lbl_sync.setAlignment(Qt.AlignCenter)
        lbl_sync.setStyleSheet(f"color: {COLOR_WARN}; font-weight: bold; font-size: 14px;")
        sync_layout.addWidget(lbl_sync)

        self.synchroscope = SynchroscopeWidget()
        sync_layout.addWidget(self.synchroscope, alignment=Qt.AlignCenter)

        # Sync Indicators
        self.led_dv = StatusLed("ΔV MATCH (≤10V)", COLOR_OK)
        self.led_df = StatusLed("ΔF MATCH (≤0.25Hz)", COLOR_OK)
        self.led_sync_ok = StatusLed("SYNC OK (READY)", COLOR_OK)
        sync_layout.addWidget(self.led_dv)
        sync_layout.addWidget(self.led_df)
        sync_layout.addWidget(self.led_sync_ok)

        self.lbl_delta = QLabel("ΔV: --- V  |  ΔF: --- Hz")
        self.lbl_delta.setAlignment(Qt.AlignCenter)
        self.lbl_delta.setStyleSheet("font-family: Consolas; font-size: 12px; color: #c9d1d9;")
        sync_layout.addWidget(self.lbl_delta)

        self.btn_auto_sync = QPushButton("AUTO-SYNC: OFF")
        self.btn_auto_sync.setStyleSheet("background-color: #21262d; color: white; padding: 8px; border-radius: 6px; font-weight: bold;")
        self.btn_auto_sync.clicked.connect(self.toggle_auto_sync)
        sync_layout.addWidget(self.btn_auto_sync)

        mid_layout.addWidget(self.gen1, 1)
        mid_layout.addWidget(sync_card)
        mid_layout.addWidget(self.gen2, 1)
        main_layout.addLayout(mid_layout)

        # Bottom Event Log
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setFixedHeight(95)
        self.log_box.setStyleSheet(f"""
            background-color: #090d12;
            border: 1px solid {BORDER_CARD};
            border-radius: 6px;
            font-family: Consolas;
            font-size: 11px;
            color: #7ee787;
        """)
        main_layout.addWidget(self.log_box)
        self.log("Panel siap. Jalankan GEN-1 dan tutup CB-1 untuk mengaktifkan Busbar.")

        # Loop simulasi 30 Hz
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_simulation)
        self.timer.start(33)

    def log(self, msg):
        self.log_box.append(f"> {msg}")

    def toggle_auto_sync(self):
        self.auto_sync_enabled = not self.auto_sync_enabled
        if self.auto_sync_enabled:
            self.btn_auto_sync.setText("AUTO-SYNC: ON")
            self.btn_auto_sync.setStyleSheet("background-color: #1f6feb; color: white; padding: 8px; border-radius: 6px; font-weight: bold;")
            self.log("Auto-Sync diaktifkan: menyamakan frekuensi & tegangan generator incoming.")
        else:
            self.btn_auto_sync.setText("AUTO-SYNC: OFF")
            self.btn_auto_sync.setStyleSheet("background-color: #21262d; color: white; padding: 8px; border-radius: 6px; font-weight: bold;")

    def _check_sync_conditions(self):
        dv = abs(self.gen1.voltage - self.gen2.voltage)
        df = abs(self.gen1.freq - self.gen2.freq)
        # Normalisasi sudut fasa ke jarak terdekat dari 0 / 360
        angle_err = min(self.phase_angle_deg, 360.0 - self.phase_angle_deg)
        v_ok = dv <= 10.0
        f_ok = df <= 0.25
        p_ok = angle_err <= 12.0
        return v_ok, f_ok, p_ok, dv, df

    def handle_cb_toggle(self, gen_id):
        g = self.gen1 if gen_id == 1 else self.gen2
        other = self.gen2 if gen_id == 1 else self.gen1

        if g.cb_closed:
            g.cb_closed = False
            g.update_cb_ui()
            self.log(f"CB-{gen_id} OPEN (diputus manual).")
            return

        if not g.running or g.voltage < 300:
            self.log(f"[ALARM] Gagal menutup CB-{gen_id}: Tegangan generator belum siap!")
            return

        # Jika busbar kosong (other CB belum closed), langsung tutup (Dead Bus Closing)
        if not other.cb_closed:
            g.cb_closed = True
            g.update_cb_ui()
            self.log(f"CB-{gen_id} CLOSED pada Dead Bus. Busbar sekarang LIVE!")
            return

        # Jika busbar hidup (Parallel Sync Closing), cek syarat synchronizer
        v_ok, f_ok, p_ok, dv, df = self._check_sync_conditions()
        if v_ok and f_ok and p_ok:
            g.cb_closed = True
            g.update_cb_ui()
            self.log(f"PARALEL SUKSES! CB-{gen_id} CLOSED sinkron dengan Busbar (ΔV={dv:.1f}V, ΔF={df:.2f}Hz).")
        else:
            self.log(f"[TRIP / INTERLOCK] CB-{gen_id} ditolak! Tidak sinkron (ΔV={dv:.1f}V, ΔF={df:.2f}Hz, Phase={self.phase_angle_deg:.0f}°).")

    def update_simulation(self):
        dt = 0.033
        bus_live = self.gen1.cb_closed or self.gen2.cb_closed

        # Auto-sync logic sederhana untuk menyesuaikan generator incoming
        if self.auto_sync_enabled and self.gen1.running and self.gen2.running:
            if self.gen1.cb_closed and not self.gen2.cb_closed:
                target_g, ref_g = self.gen2, self.gen1
            elif self.gen2.cb_closed and not self.gen1.cb_closed:
                target_g, ref_g = self.gen1, self.gen2
            else:
                target_g, ref_g = None, None

            if target_g and ref_g:
                target_g.slider_avr.setValue(ref_g.slider_avr.value())
                # Sedikit offset frekuensi agar jarum bergerak perlahan menuju 0°
                angle_err = self.phase_angle_deg if self.phase_angle_deg <= 180 else self.phase_angle_deg - 360
                f_bias = -0.1 if angle_err > 5 else (0.1 if angle_err < -5 else 0.0)
                target_g.slider_gov.setValue(int((ref_g.freq + f_bias) * 10))

        self.gen1.step_physics(bus_live, dt)
        self.gen2.step_physics(bus_live, dt)

        # Update Busbar Status
        if self.gen1.cb_closed and self.gen2.cb_closed:
            v_bus = (self.gen1.voltage + self.gen2.voltage) / 2
            f_bus = (self.gen1.freq + self.gen2.freq) / 2
            self.lbl_bus_status.setText(f"BUSBAR: PARALLEL (DG-1 + DG-2) | {v_bus:.1f}V / {f_bus:.2f}Hz")
            self.lbl_bus_status.setStyleSheet(f"font-family: Consolas; font-size: 13px; font-weight: bold; color: {COLOR_OK};")
        elif self.gen1.cb_closed:
            self.lbl_bus_status.setText(f"BUSBAR: LIVE (DG-1) | {self.gen1.voltage:.1f}V / {self.gen1.freq:.2f}Hz")
            self.lbl_bus_status.setStyleSheet(f"font-family: Consolas; font-size: 13px; font-weight: bold; color: {COLOR_INFO};")
        elif self.gen2.cb_closed:
            self.lbl_bus_status.setText(f"BUSBAR: LIVE (DG-2) | {self.gen2.voltage:.1f}V / {self.gen2.freq:.2f}Hz")
            self.lbl_bus_status.setStyleSheet(f"font-family: Consolas; font-size: 13px; font-weight: bold; color: {COLOR_INFO};")
        else:
            self.lbl_bus_status.setText("BUSBAR: DEAD (0.0V / 0.00Hz)")
            self.lbl_bus_status.setStyleSheet(f"font-family: Consolas; font-size: 13px; font-weight: bold; color: {TEXT_MUTED};")

        # Update Synchroscope
        both_running = self.gen1.running and self.gen2.running
        if both_running:
            if self.gen1.cb_closed and self.gen2.cb_closed:
                # Terkunci sefasa saat paralel
                self.phase_angle_deg = 0.0
                v_ok, f_ok, p_ok, dv, df = True, True, True, 0.0, 0.0
            else:
                df_signed = self.gen2.freq - self.gen1.freq
                self.phase_angle_deg = (self.phase_angle_deg + df_signed * 120.0 * dt) % 360.0
                v_ok, f_ok, p_ok, dv, df = self._check_sync_conditions()

            self.led_dv.set_state(v_ok)
            self.led_df.set_state(f_ok)
            self.led_sync_ok.set_state(v_ok and f_ok and p_ok)
            self.lbl_delta.setText(f"ΔV: {dv:.1f} V  |  ΔF: {df:.2f} Hz")
            self.synchroscope.set_state(self.phase_angle_deg, (v_ok and f_ok and p_ok), True)
        else:
            self.led_dv.set_state(False)
            self.led_df.set_state(False)
            self.led_sync_ok.set_state(False)
            self.lbl_delta.setText("ΔV: --- V  |  ΔF: --- Hz")
            self.synchroscope.set_state(0.0, False, False)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = SynchronizerMainWindow()
    window.show()
    sys.exit(app.exec())