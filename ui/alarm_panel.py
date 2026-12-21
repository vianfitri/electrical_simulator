from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QGroupBox, QVBoxLayout, QHBoxLayout,
    QListWidget, QListWidgetItem, QPushButton, QLabel
)
from core.event_manager import EventManager, EventLevel, SystemEvent


LEVEL_COLORS = {
    EventLevel.INFO: "#94a3b8",
    EventLevel.WARNING: "#f1c40f",
    EventLevel.ALARM: "#e67e22",
    EventLevel.TRIP: "#e74c3c",
}


class AlarmPanel(QGroupBox):
    def __init__(self, event_manager: EventManager, parent=None):
        super().__init__("Event Log & Alarms", parent)
        self.event_manager = event_manager
        self._build_ui()

        # Sinkronisasi histori yang sudah ada sebelum panel dibuat
        for evt in self.event_manager.events:
            self._append_item(evt)
        self._refresh_badge()

        # Dengarkan event baru secara real-time
        self.event_manager.add_listener(self._on_new_event)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 8)
        layout.setSpacing(6)

        header = QHBoxLayout()
        self.lbl_unack = QLabel("UNACK: 0")
        self.lbl_unack.setStyleSheet("color: #2ecc71; font-weight: bold;")
        header.addWidget(self.lbl_unack)
        header.addStretch()

        self.btn_ack = QPushButton("Ack All")
        self.btn_ack.clicked.connect(self._on_ack_all)
        header.addWidget(self.btn_ack)

        self.btn_clear = QPushButton("Clear")
        self.btn_clear.clicked.connect(self._on_clear)
        header.addWidget(self.btn_clear)

        layout.addLayout(header)

        self.list_widget = QListWidget()
        self.list_widget.setMinimumHeight(110)
        self.list_widget.setMaximumHeight(140)
        self.list_widget.setFont(QFont("Consolas", 8))
        self.list_widget.setStyleSheet("""
            QListWidget {
                background-color: #0b1016;
                border: 1px solid #243242;
                border-radius: 4px;
            }
        """)
        layout.addWidget(self.list_widget)

    def _append_item(self, evt: SystemEvent):
        item = QListWidgetItem(evt.format_line())
        item.setForeground(QColor(LEVEL_COLORS.get(evt.level, "#dce4ec")))
        item.setData(Qt.UserRole, evt.event_id)
        self.list_widget.addItem(item)
        self.list_widget.scrollToBottom()

    def _on_new_event(self, evt: SystemEvent):
        self._append_item(evt)
        self._refresh_badge()

    def _refresh_badge(self):
        count = self.event_manager.unacked_count
        self.lbl_unack.setText(f"UNACK: {count}")
        color = "#e74c3c" if count > 0 else "#2ecc71"
        self.lbl_unack.setStyleSheet(f"color: {color}; font-weight: bold;")

    def _on_ack_all(self):
        self.event_manager.acknowledge_all()
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            text = item.text().replace(" [UNACK]", "")
            item.setText(text)
        self._refresh_badge()

    def _on_clear(self):
        self.event_manager.clear()
        self.list_widget.clear()
        self._refresh_badge()