'''
Created on Dec 17, 2026

@author: jgnoss
'''
from __future__ import annotations
from typing import Dict, List, Optional
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsObject, QGraphicsScene, QGraphicsView, QListWidget,
)
from eds_studio.core.eds_model import CanObject, EdsDocument

PKG_WIDTH = 340.0
PKG_HEADER_H = 54.0
ROW_H = 26.0
PIN_LEN = 18.0

class DevicePackageSymbolItem(QGraphicsObject):
    """KiCad Symbol-Editor style representation of a single CANopen device's Object Dictionary."""

    object_selected = Signal(int)   # Emits object_idx when user clicks a pin/row

    def __init__(self, doc: EdsDocument, pin_sides: Dict[int, str], profile_label: str):
        super().__init__()
        self.doc = doc
        self.pin_sides = pin_sides
        self.profile_label = profile_label
        self._selected_idx: Optional[int] = None
        self._hit_boxes: List[tuple[QRectF, int]] = []

        self._left_objs: List[CanObject] = []
        self._right_objs: List[CanObject] = []
        self._internal_objs: List[CanObject] = []
        self._partition_objects()

        pin_rows = max(len(self._left_objs), len(self._right_objs), 1)
        int_rows = max(len(self._internal_objs), 1)
        self._pin_zone_h = pin_rows * ROW_H + 14.0
        self._int_zone_h = int_rows * ROW_H + 26.0
        self._total_h = PKG_HEADER_H + self._pin_zone_h + self._int_zone_h + 10.0

    def _partition_objects(self) -> None:
        self._left_objs.clear()
        self._right_objs.clear()
        self._internal_objs.clear()

        for idx in sorted(self.doc.objects.keys()):
            # Hide auto-generated PDO comm/mapping tables from the symbol face to keep it clean
            if (0x1400 <= idx <= 0x17FF) or (0x1800 <= idx <= 0x1BFF):
                continue
            obj = self.doc.objects[idx]
            side = self.pin_sides.get(idx)
            if side is None:
                # Infer side for custom 0x2000+ objects from access type
                acc = obj.access_type
                if not obj.is_compound:
                    if acc == "rww" and obj.pdo_mapping:
                        side = "left"
                    elif acc == "ro" and obj.pdo_mapping:
                        side = "right"
                    else:
                        side = "internal"
                else:
                    side = "internal"

            if side == "left":
                self._left_objs.append(obj)
            elif side == "right":
                self._right_objs.append(obj)
            else:
                self._internal_objs.append(obj)

    def boundingRect(self) -> QRectF:
        return QRectF(-PIN_LEN - 10.0, -6.0, PKG_WIDTH + (PIN_LEN + 10.0) * 2, self._total_h + 12.0)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        self._hit_boxes.clear()

        # Outer KiCad-style yellow schematic symbol body
        body_rect = QRectF(0.0, 0.0, PKG_WIDTH, self._total_h)
        painter.setPen(QPen(QColor("#8d6e63"), 2.2))
        painter.setBrush(QBrush(QColor("#fffde7")))
        painter.drawRoundedRect(body_rect, 5.0, 5.0)

        # Top Component Header
        hdr_rect = QRectF(0.0, 0.0, PKG_WIDTH, PKG_HEADER_H)
        painter.setBrush(QBrush(QColor("#263238")))
        painter.drawRoundedRect(hdr_rect, 5.0, 5.0)

        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Sans", 10, QFont.Bold))
        painter.drawText(
            QRectF(12.0, 6.0, PKG_WIDTH - 24.0, 22.0),
            Qt.AlignLeft | Qt.AlignVCenter,
            self.doc.device_info.product_name or "New CANopen Device",
        )
        painter.setPen(QColor("#cfd8dc"))
        painter.setFont(QFont("Sans", 8))
        painter.drawText(
            QRectF(12.0, 28.0, PKG_WIDTH - 24.0, 20.0),
            Qt.AlignLeft | Qt.AlignVCenter,
            f"Profile: {self.profile_label}  |  Code: {self.doc.device_info.product_number}",
        )

        # Left-Edge RPDO Input Pins
        painter.setFont(QFont("Monospace", 8))
        for i, obj in enumerate(self._left_objs):
            y = PKG_HEADER_H + 10.0 + i * ROW_H
            mid_y = y + ROW_H / 2.0
            row_rect = QRectF(2.0, y, PKG_WIDTH / 2.0 - 4.0, ROW_H - 2.0)
            self._hit_boxes.append((row_rect, obj.index))

            if obj.index == self._selected_idx:
                painter.fillRect(row_rect, QColor("#bbdefb"))

            # Pin stub + circle
            painter.setPen(QPen(QColor("#1565c0"), 2.0))
            painter.drawLine(QPointF(-PIN_LEN, mid_y), QPointF(0.0, mid_y))
            painter.setBrush(QBrush(QColor("#1565c0")))
            painter.drawEllipse(QPointF(-PIN_LEN, mid_y), 4.0, 4.0)

            painter.setPen(QColor("#0d47a1"))
            painter.drawText(
                row_rect.adjusted(6, 0, -2, 0),
                Qt.AlignLeft | Qt.AlignVCenter,
                f"0x{obj.index:04X} {obj.parameter_name[:16]}",
            )

        # Right-Edge TPDO Output Pins
        for i, obj in enumerate(self._right_objs):
            y = PKG_HEADER_H + 10.0 + i * ROW_H
            mid_y = y + ROW_H / 2.0
            row_rect = QRectF(PKG_WIDTH / 2.0 + 2.0, y, PKG_WIDTH / 2.0 - 4.0, ROW_H - 2.0)
            self._hit_boxes.append((row_rect, obj.index))

            if obj.index == self._selected_idx:
                painter.fillRect(row_rect, QColor("#c8e6c9"))

            painter.setPen(QPen(QColor("#2e7d32"), 2.0))
            painter.drawLine(QPointF(PKG_WIDTH, mid_y), QPointF(PKG_WIDTH + PIN_LEN, mid_y))
            painter.setBrush(QBrush(QColor("#2e7d32")))
            painter.drawEllipse(QPointF(PKG_WIDTH + PIN_LEN, mid_y), 4.0, 4.0)

            painter.setPen(QColor("#1b5e20"))
            painter.drawText(
                row_rect.adjusted(2, 0, -6, 0),
                Qt.AlignRight | Qt.AlignVCenter,
                f"{obj.parameter_name[:16]} 0x{obj.index:04X}",
            )

        # Divider + Internal Core / SDO Configuration Registers
        div_y = PKG_HEADER_H + self._pin_zone_h
        painter.setPen(QPen(QColor("#bcaaa4"), 1.2, Qt.DashLine))
        painter.drawLine(QPointF(8.0, div_y), QPointF(PKG_WIDTH - 8.0, div_y))

        painter.setPen(QColor("#5d4037"))
        painter.setFont(QFont("Sans", 8, QFont.Bold))
        painter.drawText(QRectF(10.0, div_y + 3.0, PKG_WIDTH - 20.0, 16.0), Qt.AlignLeft, "Core & SDO Registers:")

        painter.setFont(QFont("Monospace", 8))
        for i, obj in enumerate(self._internal_objs):
            y = div_y + 21.0 + i * ROW_H
            row_rect = QRectF(10.0, y, PKG_WIDTH - 20.0, ROW_H - 3.0)
            self._hit_boxes.append((row_rect, obj.index))

            bg = QColor("#ffe0b2") if obj.index == self._selected_idx else QColor("#f5f5f5")
            painter.setPen(QPen(QColor("#b0bec5"), 1.0))
            painter.setBrush(QBrush(bg))
            painter.drawRoundedRect(row_rect, 3.0, 3.0)

            mand_tag = " [M]" if obj.index in (0x1000, 0x1001, 0x1018) else ""
            painter.setPen(QColor("#263238"))
            painter.drawText(
                row_rect.adjusted(6, 0, -6, 0),
                Qt.AlignLeft | Qt.AlignVCenter,
                f"0x{obj.index:04X} : {obj.parameter_name}{mand_tag}",
            )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            pos = event.pos()
            for rect, idx in self._hit_boxes:
                if rect.contains(pos):
                    self._selected_idx = idx
                    self.update()
                    self.object_selected.emit(idx)
                    event.accept()
                    return
        super().mousePressEvent(event)

class SymbolEditorView(QGraphicsView):
    """Grid viewport accepting standard CiA objects dropped onto the device symbol."""

    spec_object_dropped = Signal(int)

    def __init__(self, scene: QGraphicsScene, can_accept_cb=None, parent=None):
        super().__init__(scene, parent)
        self._can_accept_cb = can_accept_cb
        self.setRenderHint(QPainter.Antialiasing)
        self.setAcceptDrops(True)

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, QColor("#fafafa"))
        step = 20
        left = int(rect.left()) - (int(rect.left()) % step)
        top = int(rect.top()) - (int(rect.top()) % step)
        painter.setPen(QPen(QColor("#eceff1"), 1.0))
        for x in range(left, int(rect.right()), step):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
        for y in range(top, int(rect.bottom()), step):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)

    def _extract_valid_idx(self, event) -> Optional[int]:
        src = event.source()
        if not isinstance(src, QListWidget):
            return None
        item = src.currentItem()
        obj_idx = item.data(Qt.UserRole) if item else None
        if not isinstance(obj_idx, int):
            return None
        if self._can_accept_cb and not self._can_accept_cb(obj_idx):
            return None
        return obj_idx

    def dragEnterEvent(self, event) -> None:
        if self._extract_valid_idx(event) is not None:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if self._extract_valid_idx(event) is not None:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        obj_idx = self._extract_valid_idx(event)
        if obj_idx is not None:
            event.acceptProposedAction()
            self.spec_object_dropped.emit(obj_idx)
            return
        event.ignore()

