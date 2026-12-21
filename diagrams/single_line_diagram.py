from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPainter, QPen, QColor, QFont, QBrush
from PySide6.QtWidgets import QWidget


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

        p.setPen(QPen(bus_color, 6))
        p.drawLine(int(w * 0.08), int(bus_y), int(w * 0.92), int(bus_y))
        p.setPen(QColor("#dce4ec"))
        p.setFont(QFont("Segoe UI", 9, QFont.Bold))
        p.drawText(int(w * 0.08), int(bus_y - 10),
                   f"MSB-440V | {self.sim.busbar.voltage_v:.1f} V | {self.sim.busbar.frequency_hz:.2f} Hz | {self.sim.busbar.total_kw:.0f} kW")

        for gen, cb, x_ratio in [
            (self.sim.gen1, self.sim.gen1_cb, 0.30),
            (self.sim.gen2, self.sim.gen2_cb, 0.70),
        ]:
            gx, gy = w * x_ratio, 48
            gen_color = QColor("#2ecc71") if gen.is_running else QColor("#64748b")

            p.setPen(QPen(gen_color if gen.is_running else QColor("#4a5568"), 3))
            p.drawLine(int(gx), int(gy + 22), int(gx), int(bus_y - 34))
            p.setPen(QPen(bus_color if cb.is_closed else QColor("#4a5568"), 3))
            p.drawLine(int(gx), int(bus_y - 10), int(gx), int(bus_y))

            p.setPen(QPen(gen_color, 3))
            p.setBrush(QBrush(QColor("#1a2533")))
            p.drawEllipse(QPointF(gx, gy), 22, 22)
            p.setPen(QColor("#ffffff"))
            p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.drawText(int(gx - 20), int(gy - 8), 40, 20, Qt.AlignCenter, "G")

            p.setFont(QFont("Consolas", 8))
            p.setPen(QColor("#b0bec5"))
            p.drawText(int(gx + 28), int(gy - 6), f"{gen.name}: {gen.voltage_v:.0f}V / {gen.frequency_hz:.2f}Hz")
            p.drawText(int(gx + 28), int(gy + 8), f"{gen.active_kw:.0f} kW | {gen.current_amp:.0f} A")

            self._draw_cb(p, gx, bus_y - 22, cb.is_closed, cb.name)

        feeders = self.sim.busbar.feeders
        count = len(feeders)
        for i, (cb, feeder) in enumerate(feeders):
            fx = w * (0.18 + i * (0.64 / max(1, count - 1)))
            active = bus_live and cb.is_closed
            f_color = QColor("#2ecc71") if active else QColor("#4a5568")

            p.setPen(QPen(f_color, 3))
            p.drawLine(int(fx), int(bus_y), int(fx), int(h - 52))
            self._draw_cb(p, fx, bus_y + 34, cb.is_closed, cb.name)

            p.setPen(QPen(f_color, 2))
            p.setBrush(QBrush(QColor("#1a2b22") if active else QColor("#1a222d")))
            p.drawRect(int(fx - 46), int(h - 52), 92, 38)
            p.setPen(QColor("#e2e8f0"))
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            p.drawText(int(fx - 46), int(h - 48), 92, 18, Qt.AlignCenter, feeder.load.name)
            p.setFont(QFont("Consolas", 8))
            p.setPen(QColor("#94a3b8"))
            p.drawText(int(fx - 46), int(h - 32), 92, 16, Qt.AlignCenter, f"{feeder.load.active_kw:.0f} kW")