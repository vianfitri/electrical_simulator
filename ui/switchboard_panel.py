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

        p.fillRect(self.rect(), QColor("#141b24"))

        p.setPen(QPen(QColor("#2c3e50"), 4))
        p.setBrush(QBrush(QColor("#0e141b")))
        p.drawEllipse(QPointF(cx, cy), r, r)

        p.setPen(QPen(QColor("#2ecc71"), 6))
        p.drawArc(int(cx - r + 5), int(cy - r + 5), int(2 * r - 10), int(2 * r - 10),
                  int((90 - 12) * 16), int(24 * 16))

        for deg in range(0, 360, 30):
            rad = math.radians(deg - 90)
            inner = r - (12 if deg % 90 == 0 else 7)
            p.setPen(QPen(QColor("#8fa1b3"), 2 if deg % 90 == 0 else 1))
            p.drawLine(
                QPointF(cx + math.cos(rad) * inner, cy + math.sin(rad) * inner),
                QPointF(cx + math.cos(rad) * (r - 2), cy + math.sin(rad) * (r - 2)),
            )

        p.setFont(QFont("Segoe UI", 8, QFont.Bold))
        p.setPen(QColor("#e67e22"))
        p.drawText(int(cx - r + 14), int(cy + 4), "SLOW")
        p.setPen(QColor("#3498db"))
        p.drawText(int(cx + r - 44), int(cy + 4), "FAST")

        needle_rad = math.radians(self.angle_deg - 90)
        needle_color = QColor("#2ecc71") if self.is_ok else QColor("#f1c40f")
        p.setPen(QPen(needle_color, 3))
        p.drawLine(
            QPointF(cx, cy),
            QPointF(cx + math.cos(needle_rad) * (r - 14), cy + math.sin(needle_rad) * (r - 14)),
        )
        p.setBrush(QBrush(needle_color))
        p.drawEllipse(QPointF(cx, cy), 5, 5)

        p.setPen(QColor("#dce4ec"))
        p.setFont(QFont("Segoe UI", 9, QFont.Bold))
        p.drawText(0, 18, w, 20, Qt.AlignCenter, f"SYNCHROSCOPE ({self.target_name})")

        p.setFont(QFont("Consolas", 9))
        status_color = QColor("#2ecc71") if self.is_ok else QColor("#e74c3c")
        p.setPen(status_color)
        p.drawText(0, h - 26, w, 20, Qt.AlignCenter,
                   f"ΔV:{self.dv:+.1f}V  Δf:{self.df:+.2f}Hz  ∠{self.angle_deg:+.0f}°")