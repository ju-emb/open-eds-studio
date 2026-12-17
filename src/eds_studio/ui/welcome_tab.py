'''
Created on Dec 17, 2026

@author: jgnoss
'''
from __future__ import annotations
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

class WelcomeTabWidget(QWidget):
    """Friendly newcomer start screen replacing raw hex tables on startup."""

    action_triggered = Signal(str)  # Emits action key -> MainWindow

    def __init__(self, workenv: str = "prod", parent=None):
        super().__init__(parent)
        self.workenv = workenv
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 28, 36, 28)
        root.setSpacing(18)

        # Hero Banner
        title = QLabel("Welcome to Open EDS Studio")
        title.setFont(QFont("Sans", 20, QFont.Bold))
        title.setStyleSheet("color: #263238;")
        root.addWidget(title)

        subtitle = QLabel(
            "Visual CANopen Device Architect & Bus Schematic Workbench — "
            "design compliant CiA 301 / 401 / 402 / 404 devices and multi-node networks without manual hex editing."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #455a64; font-size: 13px;")
        root.addWidget(subtitle)

        # 2x2 Quick-Start Action Cards
        grid = QGridLayout()
        grid.setSpacing(16)

        cards = [
            (
                "symbol_architect",
                "1. Visual Symbol & OD Architect (Recommended)",
                "Start from a clean KiCad-style component symbol and drag standard CiA inputs, outputs, and motion registers onto your device.",
                "#1565c0",
            ),
            (
                "block_builder",
                "2. Quick Hardware Block Builder",
                "Assemble a complete CANopen node in seconds by snapping ready-made Digital I/O, Analog I/O, Servo Axis, and EEPROM blocks onto a board.",
                "#2e7d32",
            ),
            (
                "bus_schematic",
                "3. Visual Bus Schematic (CAD)",
                "Drag your devices onto a schematic grid and route peer-to-peer TPDO -> RPDO wires to generate master.yml and master.dcf.",
                "#ef6c00",
            ),
            (
                "open_eds",
                "4. Open Existing .eds / .dcf File...",
                "Inspect an existing Electronic Data Sheet, visualize its 64-bit PDO frames, or check CiA 306 compliance.",
                "#455a64",
            ),
        ]

        for idx, (key, heading, desc, accent) in enumerate(cards):
            card = self._make_action_card(key, heading, desc, accent)
            grid.addWidget(card, idx // 2, idx % 2)

        root.addLayout(grid, stretch=1)

        # Bottom Tip Bar
        footer = QHBoxLayout()
        lbl_env = QLabel(f"Active Profile: {self.workenv.upper()}   |   Tip: Expert hex inspection is always available in Tab 6.")
        lbl_env.setStyleSheet("color: #607d8b; font-style: italic;")
        footer.addWidget(lbl_env)
        footer.addStretch()
        root.addLayout(footer)

    def _make_action_card(self, key: str, heading: str, desc: str, accent: str) -> QFrame:
        box = QFrame()
        box.setFrameShape(QFrame.StyledPanel)
        box.setStyleSheet(
            f"QFrame {{ background: #fafafa; border: 1px solid #cfd8dc; border-left: 5px solid {accent}; border-radius: 6px; }}"
        )
        layout = QVBoxLayout(box)
        layout.setContentsMargins(16, 14, 16, 14)

        lbl_h = QLabel(heading)
        lbl_h.setFont(QFont("Sans", 11, QFont.Bold))
        lbl_h.setStyleSheet("border: none; color: #263238;")
        layout.addWidget(lbl_h)

        lbl_d = QLabel(desc)
        lbl_d.setWordWrap(True)
        lbl_d.setStyleSheet("border: none; color: #546e7a;")
        layout.addWidget(lbl_d, stretch=1)

        btn = QPushButton("Open ->")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(f"font-weight: bold; color: {accent}; padding: 6px 14px;")
        btn.clicked.connect(lambda _chk=False, k=key: self.action_triggered.emit(k))
        layout.addWidget(btn, alignment=Qt.AlignRight)
        return box
