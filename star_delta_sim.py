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


class MotorWidget(QWidget):
  """Widget kustom untuk menggambar animasi rotor motor."""

  def __init__(self):
    super().__init__()
    self.setMinimumSize(180, 180)
    self.angle = 0
    self.mode = "STOP"  # STOP, STAR, DELTA, TRIP

  def set_mode(self, mode):
    self.mode = mode
    self.update()

  def rotate_step(self):
    if self.mode == "STAR":
      self.angle = (self.angle + 4) % 360  # Putaran lambat/menengah
      self.update()
    elif self.mode == "DELTA":
      self.angle = (self.angle + 15) % 360  # Putaran cepat/penuh
      self.update()

  def paintEvent(self, event):
    painter = QPainter(self)
    painter.setRenderHint(QPainter.Antialiasing)

    w, h = self.width(), self.height()
    cx, cy = w // 2, h // 2
    radius = min(w, h) // 2 - 15

    # Warna bodi motor berdasarkan status
    if self.mode == "STAR":
      ring_color = QColor("#f39c12")  # Oranye
    elif self.mode == "DELTA":
      ring_color = QColor("#2ecc71")  # Hijau
    elif self.mode == "TRIP":
      ring_color = QColor("#e74c3c")  # Merah
    else:
      ring_color = QColor("#7f8c8d")  # Abu-abu

    # Gambar Stator (Cincin Luar)
    painter.setPen(QPen(ring_color, 10))
    painter.setBrush(QBrush(QColor("#2c3e50")))
    painter.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

    # Gambar Rotor yang berputar
    painter.save()
    painter.translate(cx, cy)
    painter.rotate(self.angle)

    painter.setPen(QPen(Qt.white, 2))
    painter.setBrush(QBrush(QColor("#bdc3c7")))
    # Baling-baling / garis indikator putaran
    painter.drawRect(-6, -radius + 15, 12, (radius - 15) * 2)
    painter.drawRect(-radius + 15, -6, (radius - 15) * 2, 12)

    # Poros tengah
    painter.setBrush(QBrush(ring_color))
    painter.drawEllipse(-15, -15, 30, 30)
    painter.restore()


class IndicatorLight(QWidget):
  """Widget lampu indikator kontaktor."""

  def __init__(self, label_text, active_color="#2ecc71"):
    super().__init__()
    self.label_text = label_text
    self.active_color = active_color
    self.is_on = False

    layout = QHBoxLayout()
    layout.setContentsMargins(0, 2, 0, 2)

    self.lamp = QLabel()
    self.lamp.setFixedSize(20, 20)
    self.label = QLabel(label_text)
    self.label.setFont(QFont("Arial", 10, QFont.Bold))

    layout.addWidget(self.lamp)
    layout.addWidget(self.label)
    layout.addStretch()
    self.setLayout(layout)
    self.update_style()

  def set_state(self, state: bool):
    self.is_on = state
    self.update_style()

  def update_style(self):
    color = self.active_color if self.is_on else "#444444"
    self.lamp.setStyleSheet(
        f"background-color: {color}; border-radius: 10px; border: 2px solid"
        " #222;"
    )


class StarDeltaSimulator(QMainWindow):

  def __init__(self):
    super().__init__()
    self.setWindowTitle("Simulator Kontrol Motor Star-Delta (PySide6)")
    self.resize(650, 420)
    self.state = "STOP"  # STOP, STAR, DELTA, TRIP

    # Timer untuk animasi putaran motor
    self.anim_timer = QTimer(self)
    self.anim_timer.timeout.connect(self.update_animation)
    self.anim_timer.start(30)

    # Timer untuk perpindahan Star -> Delta
    self.transition_timer = QTimer(self)
    self.transition_timer.setSingleShot(True)
    self.transition_timer.timeout.connect(self.switch_to_delta)

    # Timer untuk hitung mundur tampilan
    self.countdown_timer = QTimer(self)
    self.countdown_timer.timeout.connect(self.update_countdown)
    self.remaining_time = 0.0

    self.init_ui()

  def init_ui(self):
    central_widget = QWidget()
    self.setCentralWidget(central_widget)
    main_layout = QHBoxLayout(central_widget)

    # --- PANEL KIRI: KONTROL ---
    left_panel = QVBoxLayout()

    control_group = QGroupBox("Panel Kontrol")
    control_layout = QVBoxLayout()

    self.btn_start = QPushButton("START")
    self.btn_start.setStyleSheet(
        "background-color: #27ae60; color: white; font-weight: bold; padding:"
        " 10px;"
    )
    self.btn_start.clicked.connect(self.start_motor)

    self.btn_stop = QPushButton("STOP")
    self.btn_stop.setStyleSheet(
        "background-color: #c0392b; color: white; font-weight: bold; padding:"
        " 10px;"
    )
    self.btn_stop.clicked.connect(self.stop_motor)

    self.btn_trip = QPushButton("SIMULASI OVERLOAD (TRIP)")
    self.btn_trip.setStyleSheet(
        "background-color: #d35400; color: white; font-weight: bold; padding:"
        " 8px;"
    )
    self.btn_trip.clicked.connect(self.trigger_overload)

    self.btn_reset = QPushButton("RESET OVERLOAD")
    self.btn_reset.clicked.connect(self.reset_overload)
    self.btn_reset.setEnabled(False)

    # Setting Timer Star-Delta
    timer_layout = QHBoxLayout()
    timer_layout.addWidget(QLabel("Timer Star-Delta (detik):"))
    self.spin_timer = QSpinBox()
    self.spin_timer.setRange(1, 15)
    self.spin_timer.setValue(4)
    timer_layout.addWidget(self.spin_timer)

    control_layout.addWidget(self.btn_start)
    control_layout.addWidget(self.btn_stop)
    control_layout.addLayout(timer_layout)
    control_layout.addSpacing(10)
    control_layout.addWidget(self.btn_trip)
    control_layout.addWidget(self.btn_reset)
    control_group.setLayout(control_layout)

    # Status Kontaktor
    contactor_group = QGroupBox("Status Kontaktor & Proteksi")
    contactor_layout = QVBoxLayout()
    self.ind_km1 = IndicatorLight("KM1 (Main / Utama)", "#2ecc71")
    self.ind_km2 = IndicatorLight("KM2 (Star / Y)", "#f1c40f")
    self.ind_km3 = IndicatorLight("KM3 (Delta / Δ)", "#3498db")
    self.ind_ol = IndicatorLight("Thermal Overload (Trip)", "#e74c3c")

    contactor_layout.addWidget(self.ind_km1)
    contactor_layout.addWidget(self.ind_km2)
    contactor_layout.addWidget(self.ind_km3)
    contactor_layout.addWidget(self.ind_ol)
    contactor_group.setLayout(contactor_layout)

    left_panel.addWidget(control_group)
    left_panel.addWidget(contactor_group)
    left_panel.addStretch()

    # --- PANEL KANAN: VISUALISASI ---
    right_panel = QVBoxLayout()
    vis_group = QGroupBox("Visualisasi Motor 3-Fasa")
    vis_layout = QVBoxLayout()

    self.lbl_status = QLabel("STATUS: BERHENTI (STOP)")
    self.lbl_status.setAlignment(Qt.AlignCenter)
    self.lbl_status.setFont(QFont("Arial", 12, QFont.Bold))
    self.lbl_status.setStyleSheet("color: #7f8c8d;")

    self.lbl_timer = QLabel("Sisa Waktu Timer: 0.0 dtk")
    self.lbl_timer.setAlignment(Qt.AlignCenter)

    self.motor_widget = MotorWidget()

    # Indikator Arus (Simulasi)
    self.lbl_current = QLabel("Arus Motor: 0 A")
    self.lbl_current.setAlignment(Qt.AlignCenter)
    self.bar_current = QProgressBar()
    self.bar_current.setRange(0, 100)
    self.bar_current.setValue(0)
    self.bar_current.setTextVisible(False)

    vis_layout.addWidget(self.lbl_status)
    vis_layout.addWidget(self.lbl_timer)
    vis_layout.addWidget(self.motor_widget, alignment=Qt.AlignCenter)
    vis_layout.addWidget(self.lbl_current)
    vis_layout.addWidget(self.bar_current)
    vis_group.setLayout(vis_layout)

    right_panel.addWidget(vis_group)

    main_layout.addLayout(left_panel, 1)
    main_layout.addLayout(right_panel, 1)

  # --- LOGIKA KONTROL ---
  def start_motor(self):
    if self.state != "STOP":
      return

    self.state = "STAR"
    delay_sec = self.spin_timer.value()
    self.remaining_time = float(delay_sec)

    # Aktifkan KM1 (Main) dan KM2 (Star), matikan KM3 (Delta)
    self.ind_km1.set_state(True)
    self.ind_km2.set_state(True)
    self.ind_km3.set_state(False)

    self.motor_widget.set_mode("STAR")
    self.lbl_status.setText("STATUS: RUNNING STAR (Y)")
    self.lbl_status.setStyleSheet("color: #f39c12;")
    self.lbl_current.setText("Arus Motor: ~33% Arus Start (Rendah)")
    self.bar_current.setValue(35)
    self.spin_timer.setEnabled(False)

    # Mulai timer perpindahan
    self.transition_timer.start(delay_sec * 1000)
    self.countdown_timer.start(100)

  def switch_to_delta(self):
    if self.state != "STAR":
      return

    self.state = "DELTA"
    self.countdown_timer.stop()
    self.lbl_timer.setText("Sisa Waktu Timer: 0.0 dtk (Selesai)")

    # Matikan KM2 (Star), Aktifkan KM3 (Delta) — Interlock sederhana
    self.ind_km2.set_state(False)
    self.ind_km3.set_state(True)

    self.motor_widget.set_mode("DELTA")
    self.lbl_status.setText("STATUS: RUNNING DELTA (Δ)")
    self.lbl_status.setStyleSheet("color: #2ecc71;")
    self.lbl_current.setText("Arus Motor: 100% Arus Nominal (Penuh)")
    self.bar_current.setValue(85)

  def stop_motor(self):
    if self.state == "TRIP":
      return

    self.state = "STOP"
    self.transition_timer.stop()
    self.countdown_timer.stop()

    self.ind_km1.set_state(False)
    self.ind_km2.set_state(False)
    self.ind_km3.set_state(False)

    self.motor_widget.set_mode("STOP")
    self.lbl_status.setText("STATUS: BERHENTI (STOP)")
    self.lbl_status.setStyleSheet("color: #7f8c8d;")
    self.lbl_timer.setText("Sisa Waktu Timer: 0.0 dtk")
    self.lbl_current.setText("Arus Motor: 0 A")
    self.bar_current.setValue(0)
    self.spin_timer.setEnabled(True)

  def trigger_overload(self):
    self.state = "TRIP"
    self.transition_timer.stop()
    self.countdown_timer.stop()

    self.ind_km1.set_state(False)
    self.ind_km2.set_state(False)
    self.ind_km3.set_state(False)
    self.ind_ol.set_state(True)

    self.motor_widget.set_mode("TRIP")
    self.lbl_status.setText("STATUS: OVERLOAD TRIP!")
    self.lbl_status.setStyleSheet("color: #e74c3c;")
    self.lbl_current.setText("Arus Motor: 0 A (Proteksi Aktif)")
    self.bar_current.setValue(0)
    self.btn_start.setEnabled(False)
    self.btn_stop.setEnabled(False)
    self.btn_reset.setEnabled(True)
    self.spin_timer.setEnabled(False)

  def reset_overload(self):
    self.ind_ol.set_state(False)
    self.btn_start.setEnabled(True)
    self.btn_stop.setEnabled(True)
    self.btn_reset.setEnabled(False)
    self.state = "STOP"
    self.stop_motor()

  def update_countdown(self):
    self.remaining_time = max(0.0, self.remaining_time - 0.1)
    self.lbl_timer.setText(f"Sisa Waktu Timer: {self.remaining_time:.1f} dtk")

  def update_animation(self):
    self.motor_widget.rotate_step()


if __name__ == "__main__":
  app = QApplication(sys.argv)
  window = StarDeltaSimulator()
  window.show()
  sys.exit(app.exec())