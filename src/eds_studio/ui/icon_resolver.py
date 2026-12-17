'''
Created on Dec 17, 2026

@author: jgnoss
'''
from __future__ import annotations
from pathlib import Path
from typing import Optional
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICONS_DIR = Path(__file__).resolve().parent.parent / "resources" / "icons"

def resolve_svg_path(icon_name: Optional[str] = None, explicit_path: Optional[str] = None) -> Optional[Path]:
    """Resolves an explicit plugin SVG path or looks up <icon_name>.svg in resources/icons/."""
    if explicit_path:
        p = Path(explicit_path)
        if p.is_file():
            return p
    if icon_name:
        stem = icon_name if icon_name.endswith(".svg") else f"{icon_name}.svg"
        candidate = ICONS_DIR / stem
        if candidate.is_file():
            return candidate
    return None

def render_svg_on_painter(
    painter: QPainter,
    target_rect: QRectF,
    icon_name: Optional[str] = None,
    explicit_path: Optional[str] = None,
) -> bool:
    """Renders an .svg onto an active QPainter if found; returns False to trigger QPainter fallback."""
    svg_path = resolve_svg_path(icon_name, explicit_path)
    if not svg_path:
        return False
    renderer = QSvgRenderer(str(svg_path))
    if not renderer.isValid():
        return False
    renderer.render(painter, target_rect)
    return True

def get_hybrid_icon(
    pin_side: str = "internal",
    label: str = "",
    icon_name: Optional[str] = None,
    explicit_path: Optional[str] = None,
) -> QIcon:
    """Returns a QIcon from designer .svg artwork if present, otherwise paints a KiCad vector pin icon."""
    svg_path = resolve_svg_path(icon_name, explicit_path)
    if svg_path and not label:
        return QIcon(str(svg_path))

    w = 96 if label else 32
    h = 26
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)

    # If designer .svg exists AND we need a drag badge with hex label, compose SVG + label
    if svg_path:
        p.setPen(QPen(QColor("#455a64"), 1.5))
        p.setBrush(QBrush(QColor("#eceff1")))
        p.drawRoundedRect(1, 2, w - 2, h - 4, 4.0, 4.0)
        QSvgRenderer(str(svg_path)).render(p, QRectF(4, 3, 20, 20))
        p.setPen(QColor("#263238"))
        p.setFont(QFont("Monospace", 8, QFont.Bold))
        p.drawText(QRectF(26, 2, w - 28, h - 4), Qt.AlignCenter, label)
        p.end()
        return QIcon(pm)

    # Pure QPainter vector fallback
    if pin_side == "left":
        p.setPen(QPen(QColor("#1565c0"), 2.2))
        p.drawLine(2, h // 2, 16, h // 2)
        p.setBrush(QBrush(QColor("#1565c0")))
        p.drawEllipse(QPointF(5, h / 2.0), 3.5, 3.5)
        p.setPen(QPen(QColor("#8d6e63"), 1.5))
        p.setBrush(QBrush(QColor("#fffde7")))
        p.drawRect(16, 4, w - 18, h - 8)
        if label:
            p.setPen(QColor("#0d47a1"))
            p.setFont(QFont("Monospace", 8, QFont.Bold))
            p.drawText(QRectF(19, 4, w - 22, h - 8), Qt.AlignCenter, label)
    elif pin_side == "right":
        p.setPen(QPen(QColor("#8d6e63"), 1.5))
        p.setBrush(QBrush(QColor("#fffde7")))
        p.drawRect(2, 4, w - 18, h - 8)
        p.setPen(QPen(QColor("#2e7d32"), 2.2))
        p.drawLine(w - 16, h // 2, w - 2, h // 2)
        p.setBrush(QBrush(QColor("#2e7d32")))
        p.drawEllipse(QPointF(w - 5, h / 2.0), 3.5, 3.5)
        if label:
            p.setPen(QColor("#1b5e20"))
            p.setFont(QFont("Monospace", 8, QFont.Bold))
            p.drawText(QRectF(4, 4, w - 22, h - 8), Qt.AlignCenter, label)
    else:
        p.setPen(QPen(QColor("#ef6c00"), 1.5))
        p.setBrush(QBrush(QColor("#ffe0b2")))
        p.drawRoundedRect(2, 4, w - 4, h - 8, 3.0, 3.0)
        p.setPen(QColor("#5d4037"))
        p.setFont(QFont("Monospace", 8, QFont.Bold))
        p.drawText(QRectF(4, 4, w - 8, h - 8), Qt.AlignCenter, label or "SDO")

    p.end()
    return QIcon(pm)

def get_tab_icon(tab_key: str, badge_text: str, color_hex: str) -> QIcon:
    """Returns a designer tab_<key>.svg icon if present, or paints a crisp 18x18 colored badge."""
    svg_path = resolve_svg_path(f"tab_{tab_key}")
    if svg_path:
        return QIcon(str(svg_path))

    pm = QPixmap(18, 18)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color_hex).darker(120), 1.2))
    p.setBrush(QBrush(QColor(color_hex)))
    p.drawRoundedRect(1, 1, 16, 16, 4.0, 4.0)
    p.setPen(QColor("#ffffff"))
    p.setFont(QFont("Sans", 7, QFont.Bold))
    p.drawText(QRectF(1, 1, 16, 16), Qt.AlignCenter, badge_text)
    p.end()
    return QIcon(pm)

