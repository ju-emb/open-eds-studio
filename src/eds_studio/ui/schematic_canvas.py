'''
Created on Dec 16, 2026

@author: jgnoss
'''
from __future__ import annotations
from pathlib import Path
import shutil
import subprocess
from typing import Dict, List, Optional, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFormLayout, QGraphicsItem, QGraphicsObject,
    QGraphicsPathItem, QGraphicsScene, QGraphicsView, QGroupBox,
    QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QSpinBox, QSplitter, QTextEdit,
    QVBoxLayout, QWidget,
)
from eds_studio.core.product_catalog import ProductCatalog, ProductRecord
from eds_studio.core.schematic_model import BusProject, PdoPort, PdoWire, SchematicNode

GRID_STEP = 20.0
NODE_WIDTH = 240.0
HEADER_HEIGHT = 46.0
PIN_ROW_HEIGHT = 26.0
PIN_RADIUS = 5.5

def snap_to_grid(val: float) -> float:
    return round(val / GRID_STEP) * GRID_STEP

class PdoPinItem(QGraphicsObject):
    """Clickable circular schematic pin on the Left (RPDO) or Right (TPDO) edge of a node."""

    pin_clicked = Signal(object)  # Emits self (PdoPinItem)

    def __init__(self, node_alias: str, port: PdoPort, parent: QGraphicsItem):
        super().__init__(parent)
        self.node_alias = node_alias
        self.port = port
        self._hovered = False
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CrossCursor)
        self.setToolTip(
            f"{port.direction}{port.pdo_num} | COB-ID: 0x{port.cob_id:03X}\n"
            f"Payload ({port.bit_length}b): {port.signal_summary}"
        )

    def boundingRect(self) -> QRectF:
        r = PIN_RADIUS + 4.0
        return QRectF(-r, -r, r * 2, r * 2)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        is_tx = self.port.direction == "TPDO"
        base_color = QColor("#2e7d32") if is_tx else QColor("#1565c0")
        if self._hovered:
            base_color = QColor("#ef6c00")

        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#111111"), 1.5))
        painter.setBrush(QBrush(base_color))
        painter.drawEllipse(QPointF(0, 0), PIN_RADIUS, PIN_RADIUS)

    def hoverEnterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.pin_clicked.emit(self)
            event.accept()
            return
        super().mousePressEvent(event)

class PdoWireItem(QGraphicsPathItem):
    """Orthogonal KiCad-style Manhattan wire connecting a TPDO pin to an RPDO pin."""

    def __init__(self, wire: PdoWire, src_pin: PdoPinItem, dst_pin: PdoPinItem):
        super().__init__()
        self.wire = wire
        self.src_pin = src_pin
        self.dst_pin = dst_pin
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setZValue(-1.0)
        self.update_path()

    def update_path(self) -> None:
        p1 = self.src_pin.scenePos()
        p2 = self.dst_pin.scenePos()
        mid_x = snap_to_grid((p1.x() + p2.x()) / 2.0)

        path = QPainterPath(p1)
        if p2.x() >= p1.x() + 20.0:
            path.lineTo(mid_x, p1.y())
            path.lineTo(mid_x, p2.y())
            path.lineTo(p2)
        else:
            # Route cleanly around when destination is placed to the left of source
            stub = 24.0
            mid_y = snap_to_grid((p1.y() + p2.y()) / 2.0)
            path.lineTo(p1.x() + stub, p1.y())
            path.lineTo(p1.x() + stub, mid_y)
            path.lineTo(p2.x() - stub, mid_y)
            path.lineTo(p2.x() - stub, p2.y())
            path.lineTo(p2)
        self.setPath(path)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        if self.isSelected():
            pen = QPen(QColor("#d84315"), 3.0)
        else:
            pen = QPen(QColor("#1b5e20"), 2.2)
        painter.setPen(pen)
        painter.drawPath(self.path())

class NodeSymbolItem(QGraphicsObject):
    """Draggable KiCad-style schematic component representing one CANopen slave node."""

    position_changed = Signal()
    pin_clicked = Signal(object)

    def __init__(self, node: SchematicNode):
        super().__init__()
        self.node = node
        self.tpdo_pin_items: Dict[int, PdoPinItem] = {}
        self.rpdo_pin_items: Dict[int, PdoPinItem] = {}

        rows = max(len(node.tpdo_pins), len(node.rpdo_pins), 1)
        self._height = HEADER_HEIGHT + rows * PIN_ROW_HEIGHT + 12.0

        self.setPos(node.x, node.y)
        self.setFlags(
            QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemSendsGeometryChanges
        )
        self._create_pins()

    def _create_pins(self) -> None:
        for idx, port in enumerate(self.node.rpdo_pins):
            y = HEADER_HEIGHT + 14.0 + idx * PIN_ROW_HEIGHT
            pin = PdoPinItem(self.node.alias, port, self)
            pin.setPos(0.0, y)
            pin.pin_clicked.connect(self.pin_clicked)
            self.rpdo_pin_items[port.pdo_num] = pin

        for idx, port in enumerate(self.node.tpdo_pins):
            y = HEADER_HEIGHT + 14.0 + idx * PIN_ROW_HEIGHT
            pin = PdoPinItem(self.node.alias, port, self)
            pin.setPos(NODE_WIDTH, y)
            pin.pin_clicked.connect(self.pin_clicked)
            self.tpdo_pin_items[port.pdo_num] = pin

    def boundingRect(self) -> QRectF:
        return QRectF(-8.0, -4.0, NODE_WIDTH + 16.0, self._height + 8.0)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        body_rect = QRectF(0.0, 0.0, NODE_WIDTH, self._height)

        # Component body
        border_pen = QPen(QColor("#d84315") if self.isSelected() else QColor("#37474f"), 2.0)
        painter.setPen(border_pen)
        painter.setBrush(QBrush(QColor("#fffde7")))
        painter.drawRoundedRect(body_rect, 4.0, 4.0)

        # Header bar
        header_rect = QRectF(0.0, 0.0, NODE_WIDTH, HEADER_HEIGHT)
        painter.setBrush(QBrush(QColor("#263238")))
        painter.drawRoundedRect(header_rect, 4.0, 4.0)

        # Title & Capability Badges
        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Sans", 9, QFont.Bold))
        painter.drawText(
            QRectF(8.0, 4.0, NODE_WIDTH - 16.0, 18.0),
            Qt.AlignLeft | Qt.AlignVCenter,
            f"Node {self.node.node_id}  ({self.node.alias})",
        )
        painter.setPen(QColor("#cfd8dc"))
        painter.setFont(QFont("Sans", 8))
        caps_str = " ".join(self.node.capabilities)
        painter.drawText(
            QRectF(8.0, 23.0, NODE_WIDTH - 16.0, 18.0),
            Qt.AlignLeft | Qt.AlignVCenter,
            f"{self.node.profile_label}  {caps_str}",
        )

        # Pin Labels
        painter.setFont(QFont("Monospace", 8))
        for idx, port in enumerate(self.node.rpdo_pins):
            y = HEADER_HEIGHT + 4.0 + idx * PIN_ROW_HEIGHT
            painter.setPen(QColor("#0d47a1"))
            painter.drawText(
                QRectF(10.0, y, NODE_WIDTH / 2.0 - 10.0, 20.0),
                Qt.AlignLeft | Qt.AlignVCenter,
                f"RPDO{port.pdo_num}",
            )

        for idx, port in enumerate(self.node.tpdo_pins):
            y = HEADER_HEIGHT + 4.0 + idx * PIN_ROW_HEIGHT
            painter.setPen(QColor("#1b5e20"))
            painter.drawText(
                QRectF(NODE_WIDTH / 2.0, y, NODE_WIDTH / 2.0 - 10.0, 20.0),
                Qt.AlignRight | Qt.AlignVCenter,
                f"TPDO{port.pdo_num} [0x{port.cob_id:03X}]",
            )

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange:
            snapped = QPointF(snap_to_grid(value.x()), snap_to_grid(value.y()))
            self.node.x = snapped.x()
            self.node.y = snapped.y()
            return snapped
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.position_changed.emit()
        return super().itemChange(change, value)

class BusSchematicScene(QGraphicsScene):
    """20px schematic grid canvas with rubber-band wire routing."""

    topology_changed = Signal()
    status_message = Signal(str)
    delete_requested = Signal()
    
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSceneRect(-1200, -900, 2400, 1800)
        self._pending_src_pin: Optional[PdoPinItem] = None
        self._temp_wire: Optional[QGraphicsPathItem] = None

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, QColor("#fafafa"))
        left = int(rect.left()) - (int(rect.left()) % int(GRID_STEP))
        top = int(rect.top()) - (int(rect.top()) % int(GRID_STEP))

        minor_pen = QPen(QColor("#eceff1"), 1.0)
        major_pen = QPen(QColor("#cfd8dc"), 1.0)

        x = left
        while x < rect.right():
            painter.setPen(major_pen if x % 100 == 0 else minor_pen)
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
            x += int(GRID_STEP)

        y = top
        while y < rect.bottom():
            painter.setPen(major_pen if y % 100 == 0 else minor_pen)
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)
            y += int(GRID_STEP)

    def start_or_finish_wire(self, pin: PdoPinItem, on_connect_cb) -> None:
        if self._pending_src_pin is None:
            if pin.port.direction != "TPDO":
                self.status_message.emit("Start a wire by clicking a green TPDO (output) pin on the right side of a node.")
                return
            self._pending_src_pin = pin
            self._temp_wire = QGraphicsPathItem()
            pen = QPen(QColor("#ef6c00"), 2.0, Qt.DashLine)
            self._temp_wire.setPen(pen)
            self.addItem(self._temp_wire)
            self.status_message.emit(
                f"Wiring from {pin.node_alias}.TPDO{pin.port.pdo_num} [0x{pin.port.cob_id:03X}] — click a blue RPDO input pin (or Esc to cancel)..."
            )
            return

        src = self._pending_src_pin
        self.cancel_pending_wire()
        if pin.port.direction != "RPDO":
            self.status_message.emit("Target must be a blue RPDO (input) pin on the left side of a node.")
            return
        on_connect_cb(src, pin)

    def cancel_pending_wire(self) -> None:
        self._pending_src_pin = None
        if self._temp_wire is not None:
            self.removeItem(self._temp_wire)
            self._temp_wire = None

    def mouseMoveEvent(self, event) -> None:
        if self._pending_src_pin is not None and self._temp_wire is not None:
            p1 = self._pending_src_pin.scenePos()
            p2 = event.scenePos()
            mid_x = snap_to_grid((p1.x() + p2.x()) / 2.0)
            path = QPainterPath(p1)
            path.lineTo(mid_x, p1.y())
            path.lineTo(mid_x, p2.y())
            path.lineTo(p2)
            self._temp_wire.setPath(path)
        super().mouseMoveEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and self._pending_src_pin is not None:
            self.cancel_pending_wire()
            self.status_message.emit("Wire cancelled.")
            return
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.selectedItems():
            self.delete_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class BusSchematicView(QGraphicsView):
    """Zoomable, pannable schematic viewport supporting drag-and-drop from the catalog."""

    product_dropped = Signal(object, QPointF)  # Emits (ProductRecord, scene_pos)

    def __init__(self, scene: BusSchematicScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.Antialiasing)
        self.setAcceptDrops(True)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self._panning = False
        self._pan_start = QPointF()

    def wheelEvent(self, event) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else (1.0 / 1.15)
        self.scale(factor, factor)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MiddleButton:
            self._panning = True
            self._pan_start = event.position()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._panning:
            delta = event.position() - self._pan_start
            self._pan_start = event.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - delta.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - delta.y()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MiddleButton and self._panning:
            self._panning = False
            self.setCursor(Qt.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event) -> None:
        if isinstance(event.source(), QListWidget):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if isinstance(event.source(), QListWidget):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        src = event.source()
        if isinstance(src, QListWidget):
            item = src.currentItem()
            rec = item.data(Qt.UserRole) if item else None
            event.acceptProposedAction()
            if isinstance(rec, ProductRecord):
                scene_pt = self.mapToScene(event.position().toPoint())
                self.product_dropped.emit(rec, scene_pt)
            return
        event.ignore()

    def contextMenuEvent(self, event) -> None:
        item = self.itemAt(event.pos())
        if item is not None:
            if item.parentItem() is not None:
                item = item.parentItem()
            if not item.isSelected():
                self.scene().clearSelection()
                item.setSelected(True)
            from PySide6.QtWidgets import QMenu
            menu = QMenu(self)
            act_del = menu.addAction("Delete Selected (Del)")
            if menu.exec(event.globalPos()) == act_del:
                self.scene().delete_requested.emit()
            event.accept()
            return
        super().contextMenuEvent(event)



class BusSchematicTabWidget(QWidget):
    """Complete KiCad-style Bus Schematic workbench tab (Tab 6)."""

    def __init__(self, catalog: ProductCatalog, sysconfig: dict, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.sysconfig = sysconfig
        self.project = BusProject()
        self._node_items: Dict[str, NodeSymbolItem] = {}
        self._wire_items: List[PdoWireItem] = []

        self._build_ui()
        self.refresh_palette()
        self._refresh_yaml_preview()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # Top Toolbar
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Bus Bitrate:"))
        self.cmb_baud = QComboBox()
        for kbps in (1000, 500, 250, 125, 50):
            self.cmb_baud.addItem(f"{kbps} kbps", kbps)
        self.cmb_baud.setCurrentText("500 kbps")
        self.cmb_baud.currentIndexChanged.connect(self._on_master_changed)
        bar.addWidget(self.cmb_baud)

        bar.addWidget(QLabel("Next Node-ID:"))
        self.spn_next_id = QSpinBox()
        self.spn_next_id.setRange(2, 127)
        self.spn_next_id.setValue(10)
        bar.addWidget(self.spn_next_id)

        btn_place = QPushButton("+ Place Selected Node")
        btn_place.clicked.connect(self._on_place_selected)
        bar.addWidget(btn_place)

        btn_del = QPushButton("Delete Selected (Node / Wire)")
        btn_del.clicked.connect(self._on_delete_selected)
        bar.addWidget(btn_del)

        bar.addStretch()

        btn_load_proj = QPushButton("Open .canproj...")
        btn_load_proj.clicked.connect(self._on_open_project)
        btn_save_proj = QPushButton("Save .canproj...")
        btn_save_proj.clicked.connect(self._on_save_project)
        btn_gen_dcf = QPushButton("Generate master.dcf (dcfgen)...")
        btn_gen_dcf.setStyleSheet("font-weight: bold;")
        btn_gen_dcf.clicked.connect(self._on_run_dcfgen)

        bar.addWidget(btn_load_proj)
        bar.addWidget(btn_save_proj)
        bar.addWidget(btn_gen_dcf)
        root.addLayout(bar)

        # Main 3-Pane Splitter: Catalog Palette | KiCad Schematic Canvas | Live YAML Preview
        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter, stretch=1)

        pal_box = QGroupBox("Component Library (Drag onto Grid)")
        pal_layout = QVBoxLayout(pal_box)
        self.lst_palette = QListWidget()
        self.lst_palette.setDragEnabled(True)
        self.lst_palette.setDragDropMode(QListWidget.DragOnly)
        pal_layout.addWidget(self.lst_palette)

        btn_reload = QPushButton("Reload Catalog")
        btn_reload.clicked.connect(self.refresh_palette)
        pal_layout.addWidget(btn_reload)
        splitter.addWidget(pal_box)

        canvas_box = QGroupBox("Schematic Canvas (Click Green TPDO Pin -> Blue RPDO Pin to Wire | Wheel=Zoom | Middle-Drag=Pan)")
        canvas_layout = QVBoxLayout(canvas_box)
        
        self.scene = BusSchematicScene(self)
        self.scene.delete_requested.connect(self._on_delete_selected)

        self.view = BusSchematicView(self.scene, self)
        self.view.product_dropped.connect(self._on_product_dropped)
        canvas_layout.addWidget(self.view)

        self.lbl_hint = QLabel("Tip: Drag devices from the left Component Library onto the schematic grid.")
        self.lbl_hint.setStyleSheet("color: #37474f; font-style: italic;")
        self.scene.status_message.connect(self.lbl_hint.setText)
        canvas_layout.addWidget(self.lbl_hint)
        splitter.addWidget(canvas_box)

        yml_box = QGroupBox("Generated master.yml Preview")
        yml_layout = QVBoxLayout(yml_box)
        self.txt_yaml = QTextEdit()
        self.txt_yaml.setReadOnly(True)
        yml_layout.addWidget(self.txt_yaml)
        splitter.addWidget(yml_box)

        splitter.setSizes([240, 620, 280])

    def refresh_palette(self) -> None:
        self.lst_palette.clear()
        for rec in self.catalog.list_products():
            item = QListWidgetItem(f"{rec.product_name}\n  Code: 0x{rec.product_code:08X} | Rev: 0x{rec.revision_number:08X}")
            item.setData(Qt.UserRole, rec)
            self.lst_palette.addItem(item)

    def _on_master_changed(self) -> None:
        self.project.baudrate = int(self.cmb_baud.currentData())
        self._refresh_yaml_preview()

    def _next_free_id(self) -> int:
        used = {self.project.master_node_id} | {n.node_id for n in self.project.nodes.values()}
        for nid in range(10, 128):
            if nid not in used:
                return nid
        return 2

    def _on_place_selected(self) -> None:
        item = self.lst_palette.currentItem()
        if not item:
            return
        rec = item.data(Qt.UserRole)
        offset = len(self.project.nodes) * 60.0
        self._on_product_dropped(rec, QPointF(offset, offset))

    def _on_product_dropped(self, rec: ProductRecord, scene_pos: QPointF) -> None:
        if not rec.eds_path or not Path(rec.eds_path).exists():
            QMessageBox.warning(self, "Missing .eds", f"EDS file not found:\n{rec.eds_path}")
            return

        nid = self.spn_next_id.value()
        default_alias = f"node_{nid}"
        alias, ok = QInputDialog.getText(
            self, "Assign Node Alias", f"YAML Alias for Node {nid} ({rec.product_name}):", text=default_alias
        )
        if not ok:
            return
        alias = alias.strip() or default_alias

        try:
            node = SchematicNode.from_eds(
                eds_path=rec.eds_path,
                node_id=nid,
                alias=alias,
                x=snap_to_grid(scene_pos.x()),
                y=snap_to_grid(scene_pos.y()),
            )
            self.project.add_node(node)
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot Place Node", str(exc))
            return

        self._spawn_node_item(node)
        self.spn_next_id.setValue(self._next_free_id())
        self._refresh_yaml_preview()

    def _spawn_node_item(self, node: SchematicNode) -> None:
        item = NodeSymbolItem(node)
        item.position_changed.connect(self._update_all_wires)
        item.pin_clicked.connect(self._on_pin_clicked)
        self.scene.addItem(item)
        self._node_items[node.alias] = item

    def _on_pin_clicked(self, pin: PdoPinItem) -> None:
        self.scene.start_or_finish_wire(pin, self._complete_wire)

    def _complete_wire(self, src_pin: PdoPinItem, dst_pin: PdoPinItem) -> None:
        try:
            wire = self.project.connect_pdo(
                src_pin.node_alias, src_pin.port.pdo_num,
                dst_pin.node_alias, dst_pin.port.pdo_num,
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid PDO Connection", str(exc))
            return

        self._rebuild_wire_items()
        self._refresh_yaml_preview()
        self.lbl_hint.setText(
            f"Wired {wire.src_alias}.TPDO{wire.src_tpdo} [0x{src_pin.port.cob_id:03X}] -> {wire.dst_alias}.RPDO{wire.dst_rpdo}"
        )

    def _rebuild_wire_items(self) -> None:
        for wi in self._wire_items:
            self.scene.removeItem(wi)
        self._wire_items.clear()

        for wire in self.project.wires:
            src_node_item = self._node_items.get(wire.src_alias)
            dst_node_item = self._node_items.get(wire.dst_alias)
            if not src_node_item or not dst_node_item:
                continue
            src_pin = src_node_item.tpdo_pin_items.get(wire.src_tpdo)
            dst_pin = dst_node_item.rpdo_pin_items.get(wire.dst_rpdo)
            if src_pin and dst_pin:
                wi = PdoWireItem(wire, src_pin, dst_pin)
                self.scene.addItem(wi)
                self._wire_items.append(wi)

    def _update_all_wires(self) -> None:
        for wi in self._wire_items:
            wi.update_path()

    def _on_delete_selected(self) -> None:
        selected = list(self.scene.selectedItems())
        if not selected:
            return
        for item in selected:
            if isinstance(item, PdoWireItem):
                self.project.disconnect_pdo(item.wire.dst_alias, item.wire.dst_rpdo)
            elif isinstance(item, NodeSymbolItem):
                alias = item.node.alias
                self.project.remove_node(alias)
                self.scene.removeItem(item)
                self._node_items.pop(alias, None)
        self._rebuild_wire_items()
        self._refresh_yaml_preview()

    def _refresh_yaml_preview(self) -> None:
        self.txt_yaml.setPlainText(self.project.to_master_yaml())

    def _on_save_project(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save CANopen Schematic", "bus.canproj", "CANopen Project (*.canproj)")
        if path:
            self.project.save_project(path)
            self.lbl_hint.setText(f"Saved schematic project to {path}")

    def _on_open_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open CANopen Schematic", "", "CANopen Project (*.canproj)")
        if not path:
            return
        self.project = BusProject.load_project(path)
        self.scene.clear()
        self._node_items.clear()
        self._wire_items.clear()

        for node in self.project.nodes.values():
            self._spawn_node_item(node)
        self._rebuild_wire_items()
        self.cmb_baud.setCurrentText(f"{self.project.baudrate} kbps")
        self._refresh_yaml_preview()
        self.lbl_hint.setText(f"Loaded schematic project from {path}")

    def _on_run_dcfgen(self) -> None:
        custom = self.sysconfig.get("tools", {}).get("dcfgen_path", "").strip()
        dcfgen_bin = custom if (custom and Path(custom).is_file()) else shutil.which("dcfgen")
        if not dcfgen_bin:
            QMessageBox.warning(self, "dcfgen Not Found", "Configure 'tools.dcfgen_path' in config.yaml first.")
            return
        if not self.project.nodes:
            QMessageBox.information(self, "Empty Schematic", "Place at least one slave node on the schematic first.")
            return

        yml_str, _ = QFileDialog.getSaveFileName(self, "Save master.yml & Run dcfgen", "master.yml", "YAML File (*.yml)")
        if not yml_str:
            return
        yml_path = Path(yml_str).resolve()
        yml_path.write_text(self.project.to_master_yaml(yaml_dir=yml_path.parent), encoding="utf-8")

        proc = subprocess.run([dcfgen_bin, "-r", yml_path.name], cwd=str(yml_path.parent), capture_output=True, text=True)
        if proc.returncode == 0:
            QMessageBox.information(self, "master.dcf Generated", f"Successfully generated master.dcf in:\n{yml_path.parent}")
        else:
            QMessageBox.critical(self, "dcfgen Failed", proc.stderr or proc.stdout)


