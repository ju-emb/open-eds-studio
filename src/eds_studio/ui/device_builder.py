'''
Created on Dec 16, 2026

@author: jgnoss
'''
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QSpinBox, QSplitter, QTextEdit, QVBoxLayout, QWidget,
)
from eds_studio.core.eds_model import EdsDocument
from eds_studio.plugins.contracts import FunctionalBlockPlugin
from eds_studio.plugins.loader import load_block_plugins
from eds_studio.plugins.templates.cia301 import create_minimal_cia301
from eds_studio.ui.icon_resolver import get_hybrid_icon

@dataclass
class BoardBlockInstance:
    plugin: FunctionalBlockPlugin
    config: Dict[str, Any] = field(default_factory=dict)


class DeviceCanvasList(QListWidget):
    """Drop target representing the physical CANopen hardware board."""

    block_dropped = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QListWidget.DropOnly)

    def dragEnterEvent(self, event):
        if isinstance(event.source(), QListWidget) and event.source() is not self:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if isinstance(event.source(), QListWidget) and event.source() is not self:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        src = event.source()
        if isinstance(src, QListWidget) and src is not self:
            item = src.currentItem()
            pid = item.data(Qt.UserRole) if item else None
            event.acceptProposedAction()
            if pid:
                self.block_dropped.emit(pid)
            return
        event.ignore()


class GraphicalDeviceBuilderWidget(QWidget):
    """Drag-and-drop visual CANopen device architect driven by FunctionalBlockPlugin."""

    device_generated = Signal(object)  # Emits EdsDocument -> MainWindow

    def __init__(self, user_plugins_dir: str | Path | None = None, parent=None):
        super().__init__(parent)
        self.user_plugins_dir = user_plugins_dir
        self.available_blocks: List[FunctionalBlockPlugin] = load_block_plugins(user_plugins_dir)
        self._board_blocks: List[BoardBlockInstance] = []
        self._build_ui()
        self._refresh_preview()

    def reload_block_plugins(self) -> None:
        self.available_blocks = load_block_plugins(self.user_plugins_dir)
        self.lst_palette.clear()
        for plugin in self.available_blocks:
            item = QListWidgetItem(f"{plugin.icon_badge}  {plugin.title}\n      {plugin.description}")
            item.setIcon(get_hybrid_icon(
                pin_side="internal",
                icon_name=plugin.plugin_id,
                explicit_path=plugin.icon_svg_path,
            ))
            item.setData(Qt.UserRole, plugin.plugin_id)
            self.lst_palette.addItem(item)


    def _build_ui(self):
        root = QVBoxLayout(self)

        # Top Device Identity Bar
        id_group = QGroupBox("New Device Identity")
        id_row = QHBoxLayout(id_group)
        self.txt_prod_name = QLineEdit("Custom CANopen Module")
        self.txt_vendor = QLineEdit("Open Hardware")
        self.txt_prod_code = QLineEdit("0x00000020")
        self.spn_hb = QSpinBox()
        self.spn_hb.setRange(0, 60000)
        self.spn_hb.setSingleStep(100)
        self.spn_hb.setValue(1000)
        self.spn_hb.setSuffix(" ms")

        for w in (self.txt_prod_name, self.txt_vendor, self.txt_prod_code):
            w.textChanged.connect(self._refresh_preview)
        self.spn_hb.valueChanged.connect(self._refresh_preview)

        id_row.addWidget(QLabel("Product Name:"))
        id_row.addWidget(self.txt_prod_name, stretch=2)
        id_row.addWidget(QLabel("Vendor:"))
        id_row.addWidget(self.txt_vendor, stretch=1)
        id_row.addWidget(QLabel("Product Code:"))
        id_row.addWidget(self.txt_prod_code)
        id_row.addWidget(QLabel("Heartbeat:"))
        id_row.addWidget(self.spn_hb)
        root.addWidget(id_group)

        # 3-Column Visual Designer Splitter
        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter, stretch=1)

        # Column 1: Functional Block Palette (Auto-discovered plugins)
        pal_group = QGroupBox("1. Functional Blocks (Drag or Double-Click)")
        pal_layout = QVBoxLayout(pal_group)
        self.lst_palette = QListWidget()
        self.lst_palette.setDragEnabled(True)
        self.lst_palette.setDragDropMode(QListWidget.DragOnly)
        self.lst_palette.doubleClicked.connect(self._on_palette_double_click)
        pal_layout.addWidget(self.lst_palette)

        btn_reload = QPushButton("Reload Block Plugins")
        btn_reload.clicked.connect(self.reload_block_plugins)
        pal_layout.addWidget(btn_reload)
        splitter.addWidget(pal_group)

        # Column 2: Virtual Device Canvas + Dynamic Selected Block Properties
        canvas_group = QGroupBox("2. Virtual Device Board (Drop Functional Blocks Here)")
        canvas_layout = QVBoxLayout(canvas_group)

        self.lst_board = DeviceCanvasList()
        self.lst_board.block_dropped.connect(self._add_block_by_id)
        self.lst_board.currentRowChanged.connect(self._on_board_selection_changed)
        canvas_layout.addWidget(self.lst_board, stretch=2)

        board_btns = QHBoxLayout()
        btn_remove = QPushButton("Remove Selected Block")
        btn_remove.clicked.connect(self._on_remove_block)
        btn_clear = QPushButton("Clear Board")
        btn_clear.clicked.connect(self._on_clear_board)
        board_btns.addWidget(btn_remove)
        board_btns.addWidget(btn_clear)
        board_btns.addStretch()
        canvas_layout.addLayout(board_btns)

        self.prop_group = QGroupBox("Selected Block Settings")
        self.prop_form = QFormLayout(self.prop_group)
        canvas_layout.addWidget(self.prop_group, stretch=1)
        splitter.addWidget(canvas_group)

        # Column 3: Live Synthesized Object Dictionary Preview
        prev_group = QGroupBox("3. Auto-Synthesized CANopen Architecture")
        prev_layout = QVBoxLayout(prev_group)
        self.txt_preview = QTextEdit()
        self.txt_preview.setReadOnly(True)
        prev_layout.addWidget(self.txt_preview)

        btn_build = QPushButton("Generate & Load Device into Editor")
        btn_build.setStyleSheet("font-weight: bold; padding: 8px;")
        btn_build.clicked.connect(self._on_generate_clicked)
        prev_layout.addWidget(btn_build)
        splitter.addWidget(prev_group)

        splitter.setSizes([330, 380, 350])
        self.reload_block_plugins()

    def _on_palette_double_click(self) -> None:
        item = self.lst_palette.currentItem()
        if item:
            self._add_block_by_id(item.data(Qt.UserRole))

    def _add_block_by_id(self, plugin_id: str) -> None:
        plugin = next((p for p in self.available_blocks if p.plugin_id == plugin_id), None)
        if not plugin:
            return

        if plugin.singleton and any(b.plugin.plugin_id == plugin_id for b in self._board_blocks):
            QMessageBox.information(self, "Already Added", f"'{plugin.title}' is already on the board.")
            return

        default_cfg = {p.key: p.default for p in plugin.parameters()}
        self._board_blocks.append(BoardBlockInstance(plugin=plugin, config=default_cfg))
        self._refresh_board_list()
        self.lst_board.setCurrentRow(len(self._board_blocks) - 1)
        self._refresh_preview()

    def _refresh_board_list(self) -> None:
        self.lst_board.blockSignals(True)
        self.lst_board.clear()
        for inst in self._board_blocks:
            summary = inst.plugin.summary(inst.config)
            self.lst_board.addItem(f"{inst.plugin.icon_badge}  {inst.plugin.title}  —  {summary}")
        self.lst_board.blockSignals(False)

    def _on_board_selection_changed(self, row: int) -> None:
        while self.prop_form.rowCount() > 0:
            item = self.prop_form.takeRow(0)
            if item.labelItem and item.labelItem.widget():
                item.labelItem.widget().deleteLater()
            if item.fieldItem and item.fieldItem.widget():
                item.fieldItem.widget().deleteLater()

        if row < 0 or row >= len(self._board_blocks):
            return

        inst = self._board_blocks[row]
        for p in inst.plugin.parameters():
            cur_val = inst.config.get(p.key, p.default)
            if p.kind == "int":
                w = QSpinBox()
                w.setRange(p.min_val, p.max_val)
                w.setValue(int(cur_val))
                if p.suffix:
                    w.setSuffix(p.suffix)
                w.valueChanged.connect(lambda val, i=inst, k=p.key: self._update_cfg(i, k, val))
                self.prop_form.addRow(p.label, w)
            elif p.kind == "bool":
                w = QCheckBox(p.label)
                w.setChecked(bool(cur_val))
                w.toggled.connect(lambda val, i=inst, k=p.key: self._update_cfg(i, k, val))
                self.prop_form.addRow("", w)
            elif p.kind == "choice":
                w = QComboBox()
                for idx, (text, val) in enumerate(p.choices):
                    w.addItem(text, val)
                    if val == cur_val:
                        w.setCurrentIndex(idx)
                w.currentIndexChanged.connect(
                    lambda _idx, box=w, i=inst, k=p.key: self._update_cfg(i, k, box.currentData())
                )
                self.prop_form.addRow(p.label, w)

    def _update_cfg(self, inst: BoardBlockInstance, key: str, value: Any) -> None:
        inst.config[key] = value
        cur = self.lst_board.currentRow()
        self._refresh_board_list()
        if 0 <= cur < self.lst_board.count():
            self.lst_board.setCurrentRow(cur)
        self._refresh_preview()

    def _on_remove_block(self) -> None:
        row = self.lst_board.currentRow()
        if 0 <= row < len(self._board_blocks):
            self._board_blocks.pop(row)
            self._refresh_board_list()
            self._on_board_selection_changed(self.lst_board.currentRow())
            self._refresh_preview()

    def _on_clear_board(self) -> None:
        self._board_blocks.clear()
        self._refresh_board_list()
        self._on_board_selection_changed(-1)
        self._refresh_preview()

    def synthesize_document(self) -> EdsDocument:
        prod_name = self.txt_prod_name.text().strip() or "Custom CANopen Module"
        has_402 = any(b.plugin.plugin_id == "builtin_cia402_axis" for b in self._board_blocks)
        has_401 = any(
            b.plugin.plugin_id in ("builtin_dig_in", "builtin_dig_out", "builtin_ana_in", "builtin_ana_out")
            for b in self._board_blocks
        )

        dev_type = 0x00020192 if has_402 else (0x00030191 if has_401 else 0x00000000)
        doc = create_minimal_cia301(
            product_name=prod_name,
            device_type=dev_type,
            heartbeat_ms=self.spn_hb.value(),
            include_eeprom_save=False,
        )
        doc.device_info.vendor_name = self.txt_vendor.text().strip() or "Open Hardware"
        doc.device_info.product_number = self.txt_prod_code.text().strip() or "0x00000020"
        if 0x1018 in doc.objects and 2 in doc.objects[0x1018].subindices:
            doc.objects[0x1018].subindices[2].default_value = doc.device_info.product_number

        context: Dict[str, Any] = {
            "has_402": has_402,
            "next_mfg_index": 0x2000,
            "product_name": prod_name,
            "heartbeat_ms": self.spn_hb.value(),
        }

        for inst in self._board_blocks:
            inst.plugin.apply_to_document(doc, inst.config, context)

        doc.device_info.nr_of_rx_pdo = sum(1 for idx in doc.objects if 0x1600 <= idx <= 0x17FF)
        doc.device_info.nr_of_tx_pdo = sum(1 for idx in doc.objects if 0x1A00 <= idx <= 0x1BFF)
        return doc

    def _refresh_preview(self) -> None:
        doc = self.synthesize_document()
        lines = [
            f"Product: {doc.device_info.product_name} ({doc.device_info.product_number})",
            f"Device Type (0x1000): {doc.objects[0x1000].default_value}",
            f"Active RPDOs: {doc.device_info.nr_of_rx_pdo}  |  Active TPDOs: {doc.device_info.nr_of_tx_pdo}",
            "",
            "Synthesized Object Dictionary:",
        ]
        for idx in sorted(doc.objects.keys()):
            obj = doc.objects[idx]
            sub_info = f" ({len(obj.subindices)} subindices)" if obj.subindices else ""
            lines.append(f"  0x{idx:04X} : {obj.parameter_name}{sub_info}")
        self.txt_preview.setPlainText("\n".join(lines))

    def _on_generate_clicked(self) -> None:
        doc = self.synthesize_document()
        self.device_generated.emit(doc)

 
