import math
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPainter, QPen, QColor, QFont, QBrush
from PySide6.QtWidgets import QWidget


class SynchroscopeWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(210, 230)
        self.angle_deg = 0.0
        self.dv = 0.0
        self.df = 0.0
        self.target_name = "DG-2"
        self.is_ok = False

    def set_data(self, target_name: str, angle_deg: float, dv: float, df: float, is_ok: bool):
        self.target_name = target_name
        self.angle_deg = angle_deg
        self.dv = dv
        self.df = df
        self.is_ok = is_ok
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2 - 12
        r = min(w, h) * 0.36

        # Background card
        p.fillRect(self.rect(), QColor("#141b24"))

        # Outer ring
        p.setPen(QPen(QColor("#2c3e50"), 4))
        p.setBrush(QBrush(QColor("#0e141b")))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Zona aman sinkronisasi (jam 12 ±12°)
        p.setPen(QPen(QColor("#2ecc71"), 6))
        p.drawArc(int(cx - r + 5), int(cy - r + 5), int(2 * r - 10), int(2 * r - 10),
                  int((90 - 12) * 16), int(24 * 16))

        # Tick marks
        for deg in range(0, 360, 30):
            rad = math.radians(deg - 90)
            inner = r - (12 if deg % 90 == 0 else 7)
            p.setPen(QPen(QColor("#8fa1b3"), 2 if deg % 90 == 0 else 1))
            p.drawLine(
                QPointF(cx + math.cos(rad) * inner, cy + math.sin(rad) * inner),
                QPointF(cx + math.cos(rad) * (r - 2), cy + math.sin(rad) * (r - 2)),
            )

        # Labels SLOW / FAST
        p.setFont(QFont("Segoe UI", 8, QFont.Bold))
        p.setPen(QColor("#e67e22"))
        p.drawText(int(cx - r + 14), int(cy + 4), "SLOW")
        p.setPen(QColor("#3498db"))
        p.drawText(int(cx + r - 44), int(cy + 4), "FAST")

        # Jarum synchroscope (0 deg = atas / jam 12)
        needle_rad = math.radians(self.angle_deg - 90)
        needle_color = QColor("#2ecc71") if self.is_ok else QColor("#f1c40f")
        p.setPen(QPen(needle_color, 3))
        p.drawLine(
            QPointF(cx, cy),
            QPointF(cx + math.cos(needle_rad) * (r - 14), cy + math.sin(needle_rad) * (r - 14)),
        )
        p.setBrush(QBrush(needle_color))
        p.drawEllipse(QPointF(cx, cy), 5, 5)

        # Header & readout
        p.setPen(QColor("#dce4ec"))
        p.setFont(QFont("Segoe UI", 9, QFont.Bold))
        p.drawText(0, 18, w, 20, Qt.AlignCenter, f"SYNCHROSCOPE ({self.target_name})")

        p.setFont(QFont("Consolas", 9))
        status_color = QColor("#2ecc71") if self.is_ok else QColor("#e74c3c")
        p.setPen(status_color)
        p.drawText(0, h - 26, w, 20, Qt.AlignCenter,
                   f"ΔV:{self.dv:+.1f}V  Δf:{self.df:+.2f}Hz  ∠{self.angle_deg:+.0f}°")


class SingleLineDiagramWidget(QWidget):
    def __init__(self, sim, parent=None):
        super().__init__(parent)
        self.sim = sim
        self.setMinimumHeight(270)

    def _draw_cb(self, p: QPainter, x: float, y: float, closed: bool, label: str):
        color = QColor("#2ecc71") if closed else QColor("#e74c3c")
        p.setPen(QPen(color, 2))
        p.setBrush(QBrush(QColor("#1e2d24") if closed else QColor("#2d1e1e")))
        p.drawRect(int(x - 12), int(y - 12), 24, 24)
        p.setPen(QColor("#cfd8e3"))
        p.setFont(QFont("Segoe UI", 7, QFont.Bold))
        p.drawText(int(x + 18), int(y + 4), label)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#111822"))

        bus_y = h * 0.50
        bus_live = self.sim.busbar.voltage_v > 100.0
        bus_color = QColor("#2ecc71") if bus_live else QColor("#4a5568")

        # Main Busbar
        p.setPen(QPen(bus_color, 6))
        p.drawLine(int(w * 0.08), int(bus_y), int(w * 0.92), int(bus_y))
        p.setPen(QColor("#dce4ec"))
        p.setFont(QFont("Segoe UI", 9, QFont.Bold))
        p.drawText(int(w * 0.08), int(bus_y - 10),
                   f"MSB-440V | {self.sim.busbar.voltage_v:.1f} V | {self.sim.busbar.frequency_hz:.2f} Hz | {self.sim.busbar.total_kw:.0f} kW")

        # Generators (DG-1 & DG-2)
        for idx, (gen, cb, x_ratio) in enumerate([
            (self.sim.gen1, self.sim.gen1_cb, 0.30),
            (self.sim.gen2, self.sim.gen2_cb, 0.70),
        ]):
            gx = w * x_ratio
            gy = 48
            gen_color = QColor("#2ecc71") if gen.is_running else QColor("#64748b")

            # Wire gen -> CB -> busbar
            p.setPen(QPen(gen_color if gen.is_running else QColor("#4a5568"), 3))
            p.drawLine(int(gx), int(gy + 22), int(gx), int(bus_y - 34))
            p.setPen(QPen(bus_color if cb.is_closed else QColor("#4a5568"), 3))
            p.drawLine(int(gx), int(bus_y - 10), int(gx), int(bus_y))

            # Lingkaran Generator
            p.setPen(QPen(gen_color, 3))
            p.setBrush(QBrush(QColor("#1a2533")))
            p.drawEllipse(QPointF(gx, gy), 22, 22)
            p.setPen(QColor("#ffffff"))
            p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.drawText(int(gx - 20), int(gy - 8), 40, 20, Qt.AlignCenter, "G")

            # Telemetry di samping generator
            p.setFont(QFont("Consolas", 8))
            p.setPen(QColor("#b0bec5"))
            p.drawText(int(gx + 28), int(gy - 6), f"{gen.name}: {gen.voltage_v:.0f}V / {gen.frequency_hz:.2f}Hz")
            p.drawText(int(gx + 28), int(gy + 8), f"{gen.active_kw:.0f} kW | {gen.current_amp:.0f} A")

            self._draw_cb(p, gx, bus_y - 22, cb.is_closed, cb.name)

        # Feeders & Loads
        feeders = self.sim.busbar.feeders
        count = len(feeders)
        for i, (cb, feeder) in enumerate(feeders):
            fx = w * (0.18 + i * (0.64 / max(1, count - 1)))
            active = bus_live and cb.is_closed
            f_color = QColor("#2ecc71") if active else QColor("#4a5568")

            p.setPen(QPen(f_color, 3))
            p.drawLine(int(fx), int(bus_y), int(fx), int(h - 52))
            self._draw_cb(p, fx, bus_y + 34, cb.is_closed, cb.name)

            # Kotak Beban
            p.setPen(QPen(f_color, 2))
            p.setBrush(QBrush(QColor("#1a2b22") if active else QColor("#1a222d")))
            p.drawRect(int(fx - 46), int(h - 52), 92, 38)
            p.setPen(QColor("#e2e8f0"))
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            p.drawText(int(fx - 46), int(h - 48), 92, 18, Qt.AlignCenter, feeder.load.name)
            p.setFont(QFont("Consolas", 8))
            p.setPen(QColor("#94a3b8"))
            p.drawText(int(fx - 46), int(h - 32), 92, 16, Qt.AlignCenter, f"{feeder.load.active_kw:.0f} kW")