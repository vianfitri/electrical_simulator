import sys
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class PowerDiagramWidget(QWidget):
  """Diagram Daya (Power Circuit) 3-Fasa dengan titik Star Y yang terhubung langsung ke KM2."""

  def __init__(self):
    super().__init__()
    self.setMinimumSize(400, 440)
    self.km1 = False
    self.km2 = False
    self.km3 = False
    self.ol_trip = False

  def set_states(self, km1: bool, km2: bool, km3: bool, ol_trip: bool):
    self.km1 = km1
    self.km2 = km2
    self.km3 = km3
    self.ol_trip = ol_trip
    self.update()

  def draw_contactor(self, painter, x, y, label, active):
    spacing = 28
    w = spacing * 2 + 20
    painter.setPen(
        QPen(QColor("#2ecc71") if active else QColor("#7f8c8d"), 1.5, Qt.DashLine)
    )
    painter.setBrush(QBrush(QColor(255, 255, 255, 10)))
    painter.drawRect(x - 10, y - 8, w, 36)

    painter.setPen(QColor("#ecf0f1"))
    painter.setFont(QFont("Arial", 8, QFont.Bold))
    painter.drawText(x - 48, y + 14, label)

    for i in range(3):
      px = x + i * spacing
      pen_color = QColor("#2ecc71") if active else QColor("#7f8c8d")
      painter.setPen(QPen(pen_color, 3))
      if active:
        painter.drawLine(px, y, px, y + 20)
      else:
        painter.drawLine(px, y, px + 8, y + 18)

  def paintEvent(self, event):
    painter = QPainter(self)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.fillRect(self.rect(), QColor("#1e272e"))

    off_col = QColor("#485460")
    c_r = QColor("#ff3f34")  # Fasa R
    c_s = QColor("#ffdd59")  # Fasa S
    c_t = QColor("#0fbcf9")  # Fasa T
    star_col = QColor("#05c46b")  # Titik Bintang (Star Point)

    def wire(x1, y1, x2, y2, active, color):
      painter.setPen(QPen(color if active else off_col, 3 if active else 2))
      painter.drawLine(x1, y1, x2, y2)

    # Jalur utama (KM1 -> Motor)
    x_r, x_s, x_t = 70, 98, 126
    # Jalur cabang kanan (KM3 Delta & KM2 Star)
    x_d1, x_d2, x_d3 = 260, 288, 316

    # 1. Sumber 3-Fasa (R, S, T)
    painter.setFont(QFont("Arial", 9, QFont.Bold))
    for x, label, col in [(x_r, "R", c_r), (x_s, "S", c_s), (x_t, "T", c_t)]:
      painter.setPen(col)
      painter.drawText(x - 4, 24, label)
      wire(x, 30, x, 85, True, col)

    # 2. Kontaktor Utama (KM1)
    self.draw_contactor(painter, x_r, 85, "KM1", self.km1)
    for x, col in [(x_r, c_r), (x_s, c_s), (x_t, c_t)]:
      wire(x, 105, x, 150, self.km1, col)

    # 3. Thermal Overload (OL)
    ol_color = QColor("#ff3f34") if self.ol_trip else QColor("#7f8c8d")
    painter.setPen(QPen(ol_color, 2))
    painter.setBrush(QBrush(QColor(255, 63, 52, 40) if self.ol_trip else Qt.NoBrush))
    painter.drawRect(x_r - 12, 150, 80, 28)
    painter.setPen(QColor("#ff3f34") if self.ol_trip else QColor("#ecf0f1"))
    painter.drawText(x_r - 40, 169, "OL")

    for x, col in [(x_r, c_r), (x_s, c_s), (x_t, c_t)]:
      wire(x, 178, x, 245, self.km1 and not self.ol_trip, col)

    # 4. Cabang R, S, T ke KM3 (Delta)
    wire(x_r, 45, x_d1, 45, True, c_r)
    wire(x_d1, 45, x_d1, 85, True, c_r)
    wire(x_s, 57, x_d2, 57, True, c_s)
    wire(x_d2, 57, x_d2, 85, True, c_s)
    wire(x_t, 69, x_d3, 69, True, c_t)
    wire(x_d3, 69, x_d3, 85, True, c_t)

    # 5. Kontaktor Delta (KM3)
    self.draw_contactor(painter, x_d1, 85, "KM3 (Δ)", self.km3)

    # 6. Motor 3-Fasa
    painter.setPen(QPen(QColor("#ecf0f1"), 2))
    painter.setBrush(QBrush(QColor("#2c3e50")))
    painter.drawRoundedRect(46, 245, 104, 82, 8, 8)
    painter.setFont(QFont("Arial", 8, QFont.Bold))
    painter.setPen(QColor("#ecf0f1"))
    painter.drawText(72, 290, "MOTOR 3Φ")

    painter.drawText(x_r - 7, 239, "U1")
    painter.drawText(x_s - 7, 239, "V1")
    painter.drawText(x_t - 7, 239, "W1")

    painter.drawText(x_r - 7, 342, "W2")
    painter.drawText(x_s - 7, 342, "U2")
    painter.drawText(x_t - 7, 342, "V2")

    # Kumparan di dalam motor
    coil_active = self.km1 and (self.km2 or self.km3)
    wire(x_r, 250, x_r, 322, coil_active, c_r)
    wire(x_s, 250, x_s, 322, coil_active, c_s)
    wire(x_t, 250, x_t, 322, coil_active, c_t)

    # 7. Jalur Bawah Motor (W2, U2, V2) -> Bus Vertikal Kanan
    delta_on = self.km3
    star_on = self.km2
    bus_active = delta_on or star_on

    # W2 -> bus d1
    col_w2 = c_r if delta_on else star_col
    wire(x_r, 327, x_r, 365, bus_active, col_w2)
    wire(x_r, 365, x_d1, 365, bus_active, col_w2)
    wire(x_d1, 365, x_d1, 290, bus_active, col_w2)  # Ke bawah KM2
    wire(x_d1, 290, x_d1, 105, delta_on, c_r)       # Ke bawah KM3

    # U2 -> bus d2
    col_u2 = c_s if delta_on else star_col
    wire(x_s, 327, x_s, 380, bus_active, col_u2)
    wire(x_s, 380, x_d2, 380, bus_active, col_u2)
    wire(x_d2, 380, x_d2, 290, bus_active, col_u2)
    wire(x_d2, 290, x_d2, 105, delta_on, c_s)

    # V2 -> bus d3
    col_v2 = c_t if delta_on else star_col
    wire(x_t, 327, x_t, 395, bus_active, col_v2)
    wire(x_t, 395, x_d3, 395, bus_active, col_v2)
    wire(x_d3, 395, x_d3, 290, bus_active, col_v2)
    wire(x_d3, 290, x_d3, 105, delta_on, c_t)

    # 8. Kontaktor Star (KM2) - Jumper menghubungkan W2, U2, V2 jadi satu titik Bintang (Y)
    self.draw_contactor(painter, x_d1, 270, "KM2 (Y)", self.km2)

    # Garis Jumper (Shorting Bar) di bagian atas KM2
    wire(x_d1, 245, x_d3, 245, star_on, star_col)
    wire(x_d1, 245, x_d1, 270, star_on, star_col)
    wire(x_d2, 245, x_d2, 270, star_on, star_col)
    wire(x_d3, 245, x_d3, 270, star_on, star_col)
    if star_on:
      painter.setPen(star_col)
      painter.drawText(x_d1 + 2, 238, "TITIK STAR (Y)")


class ControlDiagramWidget(QWidget):
  """Diagram Rangkaian Kontrol 220V (L-N) dengan Interlock KM2-KM3 dan Timer."""

  def __init__(self):
    super().__init__()
    self.setMinimumSize(360, 440)
    self.km1 = False
    self.km2 = False
    self.km3 = False
    self.timer_on = False
    self.timer_done = False
    self.ol_trip = False

  def set_states(self, km1, km2, km3, timer_on, timer_done, ol_trip):
    self.km1 = km1
    self.km2 = km2
    self.km3 = km3
    self.timer_on = timer_on
    self.timer_done = timer_done
    self.ol_trip = ol_trip
    self.update()

  def paintEvent(self, event):
    painter = QPainter(self)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.fillRect(self.rect(), QColor("#1e272e"))

    off_col = QColor("#485460")
    hot_col = QColor("#ff3f34")   # Fasa L (220V)
    neu_col = QColor("#0fbcf9")   # Netral N
    coil_on = QColor("#2ecc71")   # Koil Aktif

    def wire(x1, y1, x2, y2, active, color=hot_col):
      painter.setPen(QPen(color if active else off_col, 2.5 if active else 2))
      painter.drawLine(x1, y1, x2, y2)

    def draw_coil(x, y, label, active):
      painter.setPen(QPen(coil_on if active else QColor("#7f8c8d"), 2))
      painter.setBrush(QBrush(coil_on if active else QColor("#2c3e50")))
      painter.drawRect(x - 16, y, 32, 26)
      painter.setPen(QColor("#1e272e") if active else QColor("#ecf0f1"))
      painter.setFont(QFont("Arial", 8, QFont.Bold))
      painter.drawText(x - 12, y + 17, label)

    def draw_nc(x, y, label, closed, active_in):
      """Kontak Normally Closed (NC)."""
      painter.setPen(QPen(hot_col if (closed and active_in) else QColor("#7f8c8d"), 2))
      if closed:
        painter.drawLine(x, y, x, y + 24)
        painter.drawLine(x - 6, y + 6, x + 6, y + 18)  # Garis miring NC
      else:
        painter.drawLine(x, y, x + 10, y + 18)
      painter.setPen(QColor("#ecf0f1"))
      painter.setFont(QFont("Arial", 7))
      painter.drawText(x + 12, y + 15, label)

    def draw_no(x, y, label, closed, active_in):
      """Kontak Normally Open (NO)."""
      painter.setPen(QPen(hot_col if (closed and active_in) else QColor("#7f8c8d"), 2))
      if closed:
        painter.drawLine(x, y, x, y + 24)
      else:
        painter.drawLine(x, y, x + 10, y + 18)
      painter.setPen(QColor("#ecf0f1"))
      painter.setFont(QFont("Arial", 7))
      painter.drawText(x + 12, y + 15, label)

    # Rail Sumber Atas (L) & Bawah (N)
    painter.setFont(QFont("Arial", 9, QFont.Bold))
    painter.setPen(hot_col)
    painter.drawText(15, 32, "L (220V)")
    wire(20, 40, 330, 40, True, hot_col)

    painter.setPen(neu_col)
    painter.drawText(15, 422, "N (Netral)")
    wire(20, 405, 330, 405, True, neu_col)

    # --- 1. OL (NC) & STOP (NC) ---
    power_after_ol = not self.ol_trip
    wire(70, 40, 70, 70, True)
    draw_nc(70, 70, "OL (95-96)", not self.ol_trip, True)

    wire(70, 94, 70, 120, power_after_ol)
    draw_nc(70, 120, "STOP", True, power_after_ol)

    # Bus Utama Kontrol (setelah STOP)
    bus_ok = power_after_ol
    wire(70, 144, 70, 165, bus_ok)
    wire(70, 165, 290, 165, bus_ok)

    # --- 2. JALUR KM1 (START + PENGUNCI) ---
    wire(70, 165, 70, 195, bus_ok)
    draw_no(70, 195, "START", self.km1, bus_ok)
    # Kontak Pengunci KM1 (13-14) paralel dengan START
    wire(70, 180, 125, 180, bus_ok)
    wire(125, 180, 125, 195, bus_ok)
    draw_no(125, 195, "KM1", self.km1, bus_ok)
    wire(125, 219, 125, 235, self.km1 and bus_ok)
    wire(70, 235, 125, 235, self.km1 and bus_ok)

    # Menuju Koil KM1
    wire(70, 235, 70, 340, self.km1 and bus_ok)
    draw_coil(70, 340, "KM1", self.km1)
    wire(70, 366, 70, 405, self.km1 and bus_ok, neu_col)

    # --- 3. JALUR TIMER (T1) ---
    wire(165, 165, 165, 340, self.timer_on and bus_ok)
    draw_coil(165, 340, "T1", self.timer_on)
    wire(165, 366, 165, 405, self.timer_on and bus_ok, neu_col)

    # --- 4. JALUR STAR (KM2) ---
    # T1 (NC) -> Interlock KM3 (NC) -> Koil KM2
    t1_nc_closed = not self.timer_done
    wire(225, 165, 225, 200, bus_ok)
    draw_nc(225, 200, "T1 (NC)", t1_nc_closed, bus_ok)
    after_t1_nc = bus_ok and self.km1 and t1_nc_closed
    wire(225, 224, 225, 265, after_t1_nc)
    draw_nc(225, 265, "KM3 (NC)", not self.km3, after_t1_nc)
    wire(225, 289, 225, 340, self.km2)
    draw_coil(225, 340, "KM2", self.km2)
    wire(225, 366, 225, 405, self.km2, neu_col)

    # --- 5. JALUR DELTA (KM3) ---
    # T1 (NO) -> Interlock KM2 (NC) -> Koil KM3
    t1_no_closed = self.timer_done
    wire(290, 165, 290, 200, bus_ok)
    draw_no(290, 200, "T1 (NO)", t1_no_closed, bus_ok)
    after_t1_no = bus_ok and self.km1 and t1_no_closed
    wire(290, 224, 290, 265, after_t1_no)
    draw_nc(290, 265, "KM2 (NC)", not self.km2, after_t1_no)
    wire(290, 289, 290, 340, self.km3)
    draw_coil(290, 340, "KM3", self.km3)
    wire(290, 366, 290, 405, self.km3, neu_col)


class MotorWidget(QWidget):
  def __init__(self):
    super().__init__()
    self.setMinimumSize(130, 130)
    self.angle = 0
    self.mode = "STOP"

  def set_mode(self, mode):
    self.mode = mode
    self.update()

  def rotate_step(self):
    if self.mode == "STAR":
      self.angle = (self.angle + 4) % 360
      self.update()
    elif self.mode == "DELTA":
      self.angle = (self.angle + 15) % 360
      self.update()

  def paintEvent(self, event):
    painter = QPainter(self)
    painter.setRenderHint(QPainter.Antialiasing)
    w, h = self.width(), self.height()
    cx, cy = w // 2, h // 2
    radius = min(w, h) // 2 - 10

    ring_color = {
        "STAR": QColor("#f39c12"),
        "DELTA": QColor("#2ecc71"),
        "TRIP": QColor("#e74c3c"),
    }.get(self.mode, QColor("#7f8c8d"))

    painter.setPen(QPen(ring_color, 8))
    painter.setBrush(QBrush(QColor("#2c3e50")))
    painter.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

    painter.save()
    painter.translate(cx, cy)
    painter.rotate(self.angle)
    painter.setPen(QPen(Qt.white, 2))
    painter.setBrush(QBrush(QColor("#bdc3c7")))
    painter.drawRect(-5, -radius + 10, 10, (radius - 10) * 2)
    painter.drawRect(-radius + 10, -5, (radius - 10) * 2, 10)
    painter.setBrush(QBrush(ring_color))
    painter.drawEllipse(-10, -10, 20, 20)
    painter.restore()


class StarDeltaSimulator(QMainWindow):

  def __init__(self):
    super().__init__()
    self.setWindowTitle("Simulator Star-Delta: Daya + Kontrol (PySide6)")
    self.resize(1100, 500)
    self.state = "STOP"

    self.anim_timer = QTimer(self)
    self.anim_timer.timeout.connect(self.motor_step)
    self.anim_timer.start(30)

    self.transition_timer = QTimer(self)
    self.transition_timer.setSingleShot(True)
    self.transition_timer.timeout.connect(self.switch_to_delta)

    self.countdown_timer = QTimer(self)
    self.countdown_timer.timeout.connect(self.update_countdown)
    self.remaining_time = 0.0

    self.init_ui()

  def init_ui(self):
    central = QWidget()
    self.setCentralWidget(central)
    main_layout = QHBoxLayout(central)

    # PANEL KIRI: KONTROL & MOTOR
    left_panel = QVBoxLayout()
    ctrl_box = QGroupBox("Panel Kontrol")
    ctrl_layout = QVBoxLayout()

    self.btn_start = QPushButton("START")
    self.btn_start.setStyleSheet(
        "background-color: #27ae60; color: white; font-weight: bold; padding: 8px;"
    )
    self.btn_start.clicked.connect(self.start_motor)

    self.btn_stop = QPushButton("STOP")
    self.btn_stop.setStyleSheet(
        "background-color: #c0392b; color: white; font-weight: bold; padding: 8px;"
    )
    self.btn_stop.clicked.connect(self.stop_motor)

    self.btn_trip = QPushButton("SIMULASI OVERLOAD")
    self.btn_trip.setStyleSheet(
        "background-color: #d35400; color: white; font-weight: bold; padding: 6px;"
    )
    self.btn_trip.clicked.connect(self.trigger_overload)

    self.btn_reset = QPushButton("RESET OVERLOAD")
    self.btn_reset.clicked.connect(self.reset_overload)
    self.btn_reset.setEnabled(False)

    t_layout = QHBoxLayout()
    t_layout.addWidget(QLabel("Timer (dtk):"))
    self.spin_timer = QSpinBox()
    self.spin_timer.setRange(1, 15)
    self.spin_timer.setValue(4)
    t_layout.addWidget(self.spin_timer)

    ctrl_layout.addWidget(self.btn_start)
    ctrl_layout.addWidget(self.btn_stop)
    ctrl_layout.addLayout(t_layout)
    ctrl_layout.addWidget(self.btn_trip)
    ctrl_layout.addWidget(self.btn_reset)
    ctrl_box.setLayout(ctrl_layout)

    vis_box = QGroupBox("Status Motor")
    vis_layout = QVBoxLayout()
    self.lbl_status = QLabel("STATUS: STOP")
    self.lbl_status.setAlignment(Qt.AlignCenter)
    self.lbl_status.setFont(QFont("Arial", 10, QFont.Bold))
    self.lbl_timer = QLabel("Sisa Waktu: 0.0 dtk")
    self.lbl_timer.setAlignment(Qt.AlignCenter)
    self.motor_widget = MotorWidget()
    self.bar_current = QProgressBar()
    self.bar_current.setRange(0, 100)
    self.bar_current.setValue(0)
    self.bar_current.setTextVisible(False)

    vis_layout.addWidget(self.lbl_status)
    vis_layout.addWidget(self.lbl_timer)
    vis_layout.addWidget(self.motor_widget, alignment=Qt.AlignCenter)
    vis_layout.addWidget(self.bar_current)
    vis_box.setLayout(vis_layout)

    left_panel.addWidget(ctrl_box)
    left_panel.addWidget(vis_box)

    # PANEL TENGAH: DIAGRAM DAYA
    power_box = QGroupBox("Diagram Daya (Power Circuit)")
    power_layout = QVBoxLayout()
    self.power_widget = PowerDiagramWidget()
    power_layout.addWidget(self.power_widget)
    power_box.setLayout(power_layout)

    # PANEL KANAN: DIAGRAM KONTROL
    ctrl_diag_box = QGroupBox("Diagram Kontrol (Control Circuit 220V)")
    ctrl_diag_layout = QVBoxLayout()
    self.ctrl_widget = ControlDiagramWidget()
    ctrl_diag_layout.addWidget(self.ctrl_widget)
    ctrl_diag_box.setLayout(ctrl_diag_layout)

    main_layout.addLayout(left_panel, 1)
    main_layout.addWidget(power_box, 2)
    main_layout.addWidget(ctrl_diag_box, 2)

  def start_motor(self):
    if self.state != "STOP":
      return
    self.state = "STAR"
    delay_sec = self.spin_timer.value()
    self.remaining_time = float(delay_sec)

    self.power_widget.set_states(km1=True, km2=True, km3=False, ol_trip=False)
    self.ctrl_widget.set_states(
        km1=True, km2=True, km3=False, timer_on=True, timer_done=False, ol_trip=False
    )
    self.motor_widget.set_mode("STAR")
    self.lbl_status.setText("STATUS: STAR (Y)")
    self.lbl_status.setStyleSheet("color: #f39c12;")
    self.bar_current.setValue(35)
    self.spin_timer.setEnabled(False)

    self.transition_timer.start(delay_sec * 1000)
    self.countdown_timer.start(100)

  def switch_to_delta(self):
    if self.state != "STAR":
      return
    self.state = "DELTA"
    self.countdown_timer.stop()
    self.lbl_timer.setText("Sisa Waktu: 0.0 dtk")

    self.power_widget.set_states(km1=True, km2=False, km3=True, ol_trip=False)
    self.ctrl_widget.set_states(
        km1=True, km2=False, km3=True, timer_on=True, timer_done=True, ol_trip=False
    )
    self.motor_widget.set_mode("DELTA")
    self.lbl_status.setText("STATUS: DELTA (Δ)")
    self.lbl_status.setStyleSheet("color: #2ecc71;")
    self.bar_current.setValue(85)

  def stop_motor(self):
    if self.state == "TRIP":
      return
    self.state = "STOP"
    self.transition_timer.stop()
    self.countdown_timer.stop()

    self.power_widget.set_states(km1=False, km2=False, km3=False, ol_trip=False)
    self.ctrl_widget.set_states(
        km1=False, km2=False, km3=False, timer_on=False, timer_done=False, ol_trip=False
    )
    self.motor_widget.set_mode("STOP")
    self.lbl_status.setText("STATUS: STOP")
    self.lbl_status.setStyleSheet("color: #7f8c8d;")
    self.lbl_timer.setText("Sisa Waktu: 0.0 dtk")
    self.bar_current.setValue(0)
    self.spin_timer.setEnabled(True)

  def trigger_overload(self):
    self.state = "TRIP"
    self.transition_timer.stop()
    self.countdown_timer.stop()

    self.power_widget.set_states(km1=False, km2=False, km3=False, ol_trip=True)
    self.ctrl_widget.set_states(
        km1=False, km2=False, km3=False, timer_on=False, timer_done=False, ol_trip=True
    )
    self.motor_widget.set_mode("TRIP")
    self.lbl_status.setText("STATUS: OVERLOAD TRIP!")
    self.lbl_status.setStyleSheet("color: #e74c3c;")
    self.bar_current.setValue(0)
    self.btn_start.setEnabled(False)
    self.btn_stop.setEnabled(False)
    self.btn_reset.setEnabled(True)
    self.spin_timer.setEnabled(False)

  def reset_overload(self):
    self.btn_start.setEnabled(True)
    self.btn_stop.setEnabled(True)
    self.btn_reset.setEnabled(False)
    self.state = "STOP"
    self.stop_motor()

  def update_countdown(self):
    self.remaining_time = max(0.0, self.remaining_time - 0.1)
    self.lbl_timer.setText(f"Sisa Waktu: {self.remaining_time:.1f} dtk")

  def motor_step(self):
    self.motor_widget.rotate_step()


if __name__ == "__main__":
  app = QApplication(sys.argv)
  window = StarDeltaSimulator()
  window.show()
  sys.exit(app.exec())