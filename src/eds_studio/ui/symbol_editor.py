'''
Created on Dec 17, 2026

@author: jgnoss
'''
from __future__ import annotations
from typing import Dict, Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGraphicsScene, QGroupBox,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QSplitter,
    QVBoxLayout, QWidget,
)
from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QDrag
from eds_studio.core.eds_model import CanObject, EdsDocument, SubObject
from eds_studio.db.spec_repository import CiaSpecDatabase
from eds_studio.plugins.templates.cia301 import create_minimal_cia301
from eds_studio.ui.symbol_graphics import DevicePackageSymbolItem, SymbolEditorView
from eds_studio.ui.icon_resolver import get_hybrid_icon


MANDATORY_CORE = {0x1000, 0x1001, 0x1018}

class SpecLibraryListWidget(QListWidget):
    """Library list that attaches the object's SVG or vector pin badge to the drag cursor."""

    def startDrag(self, supportedActions) -> None:
        item = self.currentItem()
        if not item:
            return
        drag = QDrag(self)
        drag.setMimeData(self.mimeData([item]))
        pin_side = item.data(Qt.UserRole + 1) or "internal"
        hex_tag = item.data(Qt.UserRole + 2) or ""
        icon_key = item.data(Qt.UserRole + 3)
        pm = get_hybrid_icon(pin_side, label=hex_tag, icon_name=icon_key).pixmap(96, 26)
        drag.setPixmap(pm)
        drag.setHotSpot(QPoint(12, 13))
        drag.exec(Qt.CopyAction)

class SymbolEditorTabWidget(QWidget):
    """KiCad Symbol Editor-style CANopen Device Architect backed by CiaSpecDatabase."""

    device_generated = Signal(object)  # Emits EdsDocument -> MainWindow

    def __init__(self, parent=None):
        super().__init__(parent)
        self.spec_db = CiaSpecDatabase()
        self._pin_sides: Dict[int, str] = {}
        self._selected_idx: Optional[int] = None
        self._symbol_item: Optional[DevicePackageSymbolItem] = None

        self._build_ui()
        self._reset_new_device()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        self.lst_library = SpecLibraryListWidget()
        self.lst_library.setIconSize(QSize(32, 26))

        # Top Bar: Profile Selector + Device Name + Reset / Apply
        top = QHBoxLayout()
        top.addWidget(QLabel("Target CiA Profile:"))
        self.cmb_profile = QComboBox()
        for prof in self.spec_db.get_profiles():
            self.cmb_profile.addItem(f"CiA {prof['code']} - {prof['name']}", prof)
        self.cmb_profile.setCurrentIndex(1)  # Default CiA 401
        self.cmb_profile.currentIndexChanged.connect(self._on_profile_changed)
        top.addWidget(self.cmb_profile)

        top.addWidget(QLabel("Device Name:"))
        self.txt_dev_name = QLineEdit("Custom Symbol Device")
        self.txt_dev_name.textChanged.connect(self._on_name_changed)
        top.addWidget(self.txt_dev_name, stretch=1)

        btn_new = QPushButton("Reset to Mandatory Core")
        btn_new.clicked.connect(self._reset_new_device)
        btn_add_mfg = QPushButton("+ Add Custom 0x2000+ Object")
        btn_add_mfg.clicked.connect(self._on_add_custom_mfg)
        btn_commit = QPushButton("Load Device into Editor")
        btn_commit.setStyleSheet("font-weight: bold;")
        btn_commit.clicked.connect(self._on_commit_to_editor)

        top.addWidget(btn_new)
        top.addWidget(btn_add_mfg)
        top.addWidget(btn_commit)
        root.addLayout(top)

        # 3-Column KiCad Symbol Architect Splitter
        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter, stretch=1)

        # Left: Searchable Standard CiA Library from SQLite Spec DB
        lib_box = QGroupBox("1. Standard CiA Library (Drag onto Symbol)")
        lib_layout = QVBoxLayout(lib_box)
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Filter CiA objects (e.g. Digital, Velocity, PID)...")
        self.txt_search.textChanged.connect(self._refresh_library_list)
        lib_layout.addWidget(self.txt_search)

        self.lst_library = QListWidget()
        self.lst_library.setDragEnabled(True)
        self.lst_library.setDragDropMode(QListWidget.DragOnly)
        self.lst_library.doubleClicked.connect(self._on_lib_double_click)
        lib_layout.addWidget(self.lst_library)
        splitter.addWidget(lib_box)

        # Center: KiCad-Style Symbol Body Canvas
        sym_box = QGroupBox("2. Device Symbol Package (Blue=RPDO Input | Green=TPDO Output | Inner=SDO)")
        sym_layout = QVBoxLayout(sym_box)
        self.scene = QGraphicsScene(self)
        self.view = SymbolEditorView(
            self.scene,
            can_accept_cb=lambda idx: idx not in self.draft_doc.objects,
            parent=self,
        )

        self.view.spec_object_dropped.connect(self._add_spec_object)
        sym_layout.addWidget(self.view)
        splitter.addWidget(sym_box)

        # Right: CiA-Bounded Object & SubIndex Inspector
        insp_box = QGroupBox("3. Selected Object & CiA Guardrails")
        insp_layout = QVBoxLayout(insp_box)
        self.insp_form = QFormLayout()
        insp_layout.addLayout(self.insp_form)
        insp_layout.addStretch()

        self.btn_remove_obj = QPushButton("Remove Object from Symbol")
        self.btn_remove_obj.clicked.connect(self._on_remove_selected_object)
        insp_layout.addWidget(self.btn_remove_obj)
        splitter.addWidget(insp_box)

        splitter.setSizes([300, 440, 320])

    def _current_profile(self) -> dict:
        return self.cmb_profile.currentData()

    def _on_profile_changed(self) -> None:
        if hasattr(self, "draft_doc"):
            prof = self._current_profile()
            self.draft_doc.objects[0x1000].default_value = prof["device_type_hex"]
            for entry in self.spec_db.query_objects(prof["code"], mandatory_only=True):
                if entry.object_idx not in self.draft_doc.objects:
                    self._add_spec_object(entry.object_idx, silent=True)
            self._redraw_symbol()
        self._refresh_library_list()

    def _on_name_changed(self, text: str) -> None:
        if hasattr(self, "draft_doc"):
            self.draft_doc.device_info.product_name = text.strip() or "Custom Symbol Device"
            self._redraw_symbol()

    def _reset_new_device(self) -> None:
        prof = self._current_profile()
        dev_type = int(prof["device_type_hex"], 0)
        self.draft_doc = create_minimal_cia301(
            product_name=self.txt_dev_name.text().strip() or "Custom Symbol Device",
            device_type=dev_type,
            heartbeat_ms=0,
            include_eeprom_save=False,
        )
        self._pin_sides.clear()
        for entry in self.spec_db.query_objects(prof["code"], mandatory_only=True):
            self._pin_sides[entry.object_idx] = entry.pin_side
            if entry.object_idx not in self.draft_doc.objects:
                self.draft_doc.add_object(self.spec_db.instantiate_object(entry.object_idx))

        self._selected_idx = None
        self._refresh_library_list()
        self._redraw_symbol()
        self._rebuild_inspector(None)

    def _refresh_library_list(self) -> None:
        self.lst_library.clear()
        prof = self._current_profile()
        entries = self.spec_db.query_objects(prof["code"], search=self.txt_search.text())
        already_placed = set(self.draft_doc.objects.keys()) if hasattr(self, "draft_doc") else set()

        for e in entries:
            if e.object_idx in MANDATORY_CORE:
                continue
            pin_tag = {"left": "[IN/RPDO]", "right": "[OUT/TPDO]", "internal": "[SDO]"}.get(e.pin_side, "")
            icon_key = f"obj_{e.object_idx:04x}"
            item = QListWidgetItem(f"0x{e.object_idx:04X} {e.object_name}  {pin_tag}\n   {e.category_name} — {e.description}")
            item.setIcon(get_hybrid_icon(e.pin_side, icon_name=icon_key))
            item.setData(Qt.UserRole, e.object_idx)
            item.setData(Qt.UserRole + 1, e.pin_side)
            item.setData(Qt.UserRole + 2, f"0x{e.object_idx:04X}")
            item.setData(Qt.UserRole + 3, icon_key)
            if e.object_idx in already_placed:
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
            self.lst_library.addItem(item)


    def _on_lib_double_click(self) -> None:
        item = self.lst_library.currentItem()
        if item:
            self._add_spec_object(item.data(Qt.UserRole))

    def _add_spec_object(self, object_idx: int, silent: bool = False) -> None:
        if object_idx in self.draft_doc.objects:
            if not silent:
                QMessageBox.information(self, "Already on Symbol", f"Object 0x{object_idx:04X} is already included.")
            return

        prof = self._current_profile()
        entries = {e.object_idx: e for e in self.spec_db.query_objects(prof["code"])}
        entry = entries.get(object_idx)
        if entry:
            self._pin_sides[object_idx] = entry.pin_side

        obj = self.spec_db.instantiate_object(object_idx, include_optional_subs=False)
        self.draft_doc.add_object(obj)
        self._selected_idx = object_idx
        self._redraw_symbol()
        self._rebuild_inspector(object_idx)
        self._refresh_library_list()

    def _on_add_custom_mfg(self) -> None:
        next_idx = 0x2000
        while next_idx in self.draft_doc.objects:
            next_idx += 1
        name, ok = QInputDialog.getText(
            self, "New Custom Manufacturer Object", f"Name for 0x{next_idx:04X}:", text=f"Custom Register 0x{next_idx:04X}"
        )
        if not ok:
            return
        obj = CanObject(
            index=next_idx,
            parameter_name=name.strip() or f"Custom 0x{next_idx:04X}",
            object_type=0x07,
            data_type=0x0007,
            access_type="rw",
            default_value="0",
            pdo_mapping=False,
        )
        self.draft_doc.add_object(obj)
        self._pin_sides[next_idx] = "internal"
        self._selected_idx = next_idx
        self._redraw_symbol()
        self._rebuild_inspector(next_idx)

    def _redraw_symbol(self) -> None:
        self.scene.clear()
        prof = self._current_profile()
        self._symbol_item = DevicePackageSymbolItem(
            self.draft_doc, self._pin_sides, f"CiA {prof['code']}"
        )
        self._symbol_item._selected_idx = self._selected_idx
        self._symbol_item.object_selected.connect(self._on_symbol_object_clicked)
        self.scene.addItem(self._symbol_item)

    def _on_symbol_object_clicked(self, idx: int) -> None:
        self._selected_idx = idx
        self._rebuild_inspector(idx)

    def _clear_form(self) -> None:
        while self.insp_form.rowCount() > 0:
            item = self.insp_form.takeRow(0)
            if item.labelItem and item.labelItem.widget():
                item.labelItem.widget().deleteLater()
            if item.fieldItem and item.fieldItem.widget():
                item.fieldItem.widget().deleteLater()

    def _rebuild_inspector(self, idx: Optional[int]) -> None:
        self._clear_form()
        if idx is None or idx not in self.draft_doc.objects:
            self.btn_remove_obj.setEnabled(False)
            return

        obj = self.draft_doc.objects[idx]
        prof = self._current_profile()
        mand_set = {e.object_idx for e in self.spec_db.query_objects(prof["code"], mandatory_only=True)}
        self.btn_remove_obj.setEnabled(idx not in mand_set)

        lbl = QLabel(f"0x{idx:04X} — {obj.parameter_name}")
        lbl.setStyleSheet("font-weight: bold;")
        self.insp_form.addRow("Object:", lbl)

        # Enumerated legal values dropdown if constrained in enum_values table
        enums = self.spec_db.get_enum_values(idx)
        if enums and not obj.is_compound:
            cmb_val = QComboBox()
            for i, (raw, label) in enumerate(enums):
                cmb_val.addItem(f"{raw} - {label}", raw)
                if raw == obj.default_value:
                    cmb_val.setCurrentIndex(i)
            cmb_val.currentIndexChanged.connect(
                lambda _i, box=cmb_val, o=obj: setattr(o, "default_value", box.currentData())
            )
            self.insp_form.addRow("Default (CiA Enum):", cmb_val)
        elif not obj.is_compound:
            txt_def = QLineEdit(obj.default_value)
            txt_def.textChanged.connect(lambda val, o=obj: setattr(o, "default_value", val))
            self.insp_form.addRow("Default Value:", txt_def)

        # Custom 0x2000+ objects can toggle PDO exposure (moves pin between inner body & left/right edge)
        if 0x2000 <= idx <= 0x5FFF and not obj.is_compound:
            cmb_pin = QComboBox()
            cmb_pin.addItem("Internal SDO Register (rw)", ("rw", False, "internal"))
            cmb_pin.addItem("Left RPDO Input Pin (rww)", ("rww", True, "left"))
            cmb_pin.addItem("Right TPDO Output Pin (ro)", ("ro", True, "right"))
            cur_side = self._pin_sides.get(idx, "internal")
            cmb_pin.setCurrentIndex({"internal": 0, "left": 1, "right": 2}.get(cur_side, 0))
            cmb_pin.currentIndexChanged.connect(
                lambda _i, box=cmb_pin, o=obj: self._on_custom_pin_changed(o, box.currentData())
            )
            self.insp_form.addRow("Pin Placement:", cmb_pin)

        # Optional SubIndices defined in CiA Spec DB
        sub_specs = self.spec_db.get_subindex_specs(idx)
        for sr in sub_specs:
            sidx = sr["sub_idx"]
            if sidx == 0:
                continue
            chk = QCheckBox(f"Sub {sidx:02X}: {sr['name']} ({sr['access_code']})")
            chk.setChecked(sidx in obj.subindices)
            chk.setEnabled(not bool(sr["mandatory"]))
            chk.toggled.connect(lambda checked, o=obj, spec=sr: self._on_toggle_subindex(o, spec, checked))
            self.insp_form.addRow("", chk)

    def _on_custom_pin_changed(self, obj: CanObject, data: tuple) -> None:
        acc, pdo_ok, side = data
        obj.access_type = acc
        obj.pdo_mapping = pdo_ok
        self._pin_sides[obj.index] = side
        self._redraw_symbol()

    def _on_toggle_subindex(self, obj: CanObject, spec: dict, checked: bool) -> None:
        sidx = spec["sub_idx"]
        if checked and sidx not in obj.subindices:
            obj.subindices[sidx] = SubObject(
                subindex=sidx,
                parameter_name=spec["name"],
                data_type=spec["data_type_code"],
                access_type=spec["access_code"],
                default_value=spec["default_value"],
                pdo_mapping=bool(spec["pdo_allowed"]),
            )
        elif not checked and sidx in obj.subindices:
            del obj.subindices[sidx]
        if 0 in obj.subindices:
            max_sub = max([k for k in obj.subindices if k > 0], default=0)
            obj.subindices[0].default_value = str(max_sub)
        self._redraw_symbol()

    def _on_remove_selected_object(self) -> None:
        if self._selected_idx is None:
            return
        self.draft_doc.objects.pop(self._selected_idx, None)
        self._pin_sides.pop(self._selected_idx, None)
        self._selected_idx = None
        self._redraw_symbol()
        self._rebuild_inspector(None)
        self._refresh_library_list()

    def _on_commit_to_editor(self) -> None:
        right_mappable = [
            self.draft_doc.objects[idx] for idx, side in sorted(self._pin_sides.items())
            if idx >= 0x2000 and side == "right" and idx in self.draft_doc.objects
        ]
        left_mappable = [
            self.draft_doc.objects[idx] for idx, side in sorted(self._pin_sides.items())
            if idx >= 0x2000 and side == "left" and idx in self.draft_doc.objects
        ]

        self._pack_auto_pdo(is_tx=True, objs=right_mappable)
        self._pack_auto_pdo(is_tx=False, objs=left_mappable)
        self.draft_doc.device_info.nr_of_rx_pdo = sum(1 for i in self.draft_doc.objects if 0x1600 <= i <= 0x17FF)
        self.draft_doc.device_info.nr_of_tx_pdo = sum(1 for i in self.draft_doc.objects if 0x1A00 <= i <= 0x1BFF)
        self.device_generated.emit(self.draft_doc)

    def _pack_auto_pdo(self, is_tx: bool, objs: list[CanObject]) -> None:
        comm_idx = 0x1800 if is_tx else 0x1400
        map_idx = 0x1A00 if is_tx else 0x1600
        if not objs:
            return
        cob = "$NODEID+0x180" if is_tx else "$NODEID+0x200"
        self.draft_doc.add_object(CanObject(comm_idx, f"{'TPDO1' if is_tx else 'RPDO1'} Communication", 0x09, subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "2"),
            1: SubObject(1, "COB-ID", 0x0007, "rw", cob),
            2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
        }))
        mappings: list[str] = []
        used_bits = 0
        for obj in objs:
            targets = [(obj.index, 0, obj.data_type)] if not obj.is_compound else [
                (obj.index, s, sub.data_type) for s, sub in sorted(obj.subindices.items()) if s > 0 and sub.pdo_mapping
            ]
            for idx, sub, dt in targets:
                bits = {0x0002: 8, 0x0005: 8, 0x0003: 16, 0x0006: 16, 0x0004: 32, 0x0007: 32, 0x0008: 32}.get(dt, 0)
                if bits > 0 and used_bits + bits <= 64 and len(mappings) < 8:
                    mappings.append(EdsDocument.encode_pdo_mapping(idx, sub, bits))
                    used_bits += bits
        smap = {0: SubObject(0, "Number of Mapped Objects", 0x0005, "rw", str(len(mappings)))}
        for slot, hex_val in enumerate(mappings, start=1):
            smap[slot] = SubObject(slot, f"Mapped Slot {slot}", 0x0007, "rw", hex_val)
        self.draft_doc.add_object(CanObject(map_idx, f"{'TPDO1' if is_tx else 'RPDO1'} Mapping", 0x09, subindices=smap))

