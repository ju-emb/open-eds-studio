'''
Created on Dec 15, 2026

@author: jgnoss
'''
from __future__ import annotations
from typing import List, Tuple
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QProgressBar, QPushButton, QSpinBox, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)
from eds_studio.core.eds_model import (
    CIA301_DATATYPES, CanObject, EdsDocument, SubObject,
)

class PdoMapperWidget(QWidget):
    """Visual 64-bit CAN frame PDO mapping builder for RPDO1..4 and TPDO1..4."""

    document_modified = Signal()

    def __init__(self, doc: EdsDocument, parent=None):
        super().__init__(parent)
        self.doc = doc
        self._build_ui()
        self.refresh_all()

    def set_document(self, doc: EdsDocument) -> None:
        self.doc = doc
        self.refresh_all()

    def _build_ui(self):
        root = QVBoxLayout(self)

        # Top Bar: PDO Selector + Create/Remove PDO
        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("Select PDO Channel:"))
        self.cmb_pdo = QComboBox()
        for num in range(1, 5):
            self.cmb_pdo.addItem(f"RPDO{num} (0x{0x1400 + num - 1:04X} / 0x{0x1600 + num - 1:04X})", ("RPDO", num))
        for num in range(1, 5):
            self.cmb_pdo.addItem(f"TPDO{num} (0x{0x1800 + num - 1:04X} / 0x{0x1A00 + num - 1:04X})", ("TPDO", num))
        self.cmb_pdo.currentIndexChanged.connect(self._on_pdo_changed)
        top_bar.addWidget(self.cmb_pdo)

        self.btn_enable_pdo = QPushButton("Enable / Create PDO")
        self.btn_enable_pdo.clicked.connect(self._on_enable_pdo)
        top_bar.addWidget(self.btn_enable_pdo)

        self.btn_remove_pdo = QPushButton("Remove PDO")
        self.btn_remove_pdo.clicked.connect(self._on_remove_pdo)
        top_bar.addWidget(self.btn_remove_pdo)
        top_bar.addStretch()
        root.addLayout(top_bar)

        # Main 3-Column Splitter
        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter, stretch=1)

        # Column 1: Communication Parameters (0x140x / 0x180x)
        self.comm_group = QGroupBox("Communication Parameters")
        comm_form = QFormLayout(self.comm_group)

        self.txt_cob_id = QLineEdit()
        self.cmb_trans_type = QComboBox()
        self.cmb_trans_type.setEditable(True)
        self.cmb_trans_type.addItems([
            "254 - Event / Manufacturer Specific",
            "255 - Event / Device Profile",
            "1 - Cyclic Synchronous (every SYNC)",
            "0 - Acyclic Synchronous",
        ])
        self.spn_inhibit = QSpinBox()
        self.spn_inhibit.setRange(0, 65535)
        self.spn_inhibit.setSuffix(" (x100 µs)")
        self.spn_event_timer = QSpinBox()
        self.spn_event_timer.setRange(0, 65535)
        self.spn_event_timer.setSuffix(" ms")

        btn_apply_comm = QPushButton("Apply Comm Settings")
        btn_apply_comm.clicked.connect(self._on_apply_comm)

        comm_form.addRow("COB-ID:", self.txt_cob_id)
        comm_form.addRow("Transmission Type:", self.cmb_trans_type)
        comm_form.addRow("Inhibit Time (TPDO):", self.spn_inhibit)
        comm_form.addRow("Event Timer (TPDO):", self.spn_event_timer)
        comm_form.addRow("", btn_apply_comm)
        splitter.addWidget(self.comm_group)

        # Column 2: Mapped Application Objects + 64-Bit Frame Meter
        self.map_group = QGroupBox("Mapped Frame Payload (0x160x / 0x1A0x)")
        map_layout = QVBoxLayout(self.map_group)

        bar_row = QHBoxLayout()
        self.lbl_bits = QLabel("Payload: 0 / 64 bits (0 / 8 bytes)")
        self.lbl_bits.setStyleSheet("font-weight: bold;")
        self.bar_bits = QProgressBar()
        self.bar_bits.setRange(0, 64)
        self.bar_bits.setValue(0)
        self.bar_bits.setFormat("%v / 64 bits")
        bar_row.addWidget(self.lbl_bits)
        bar_row.addWidget(self.bar_bits)
        map_layout.addLayout(bar_row)

        self.tbl_mapped = QTableWidget(0, 4)
        self.tbl_mapped.setHorizontalHeaderLabels(["Slot", "Object", "Name", "Bits / Hex"])
        self.tbl_mapped.setSelectionBehavior(QTableWidget.SelectRows)
        self.tbl_mapped.setSelectionMode(QTableWidget.SingleSelection)
        self.tbl_mapped.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_mapped.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        map_layout.addWidget(self.tbl_mapped)

        map_btns = QHBoxLayout()
        btn_up = QPushButton("Move Up")
        btn_up.clicked.connect(lambda: self._on_move_slot(-1))
        btn_down = QPushButton("Move Down")
        btn_down.clicked.connect(lambda: self._on_move_slot(1))
        btn_unmap = QPushButton("Remove Slot")
        btn_unmap.clicked.connect(self._on_remove_slot)
        map_btns.addWidget(btn_up)
        map_btns.addWidget(btn_down)
        map_btns.addStretch()
        map_btns.addWidget(btn_unmap)
        map_layout.addLayout(map_btns)
        splitter.addWidget(self.map_group)

        # Column 3: Available PDO-Mappable Variables
        self.avail_group = QGroupBox("Available Mappable Objects (PDOMapping=1)")
        avail_layout = QVBoxLayout(self.avail_group)
        self.lst_avail = QListWidget()
        self.lst_avail.doubleClicked.connect(self._on_add_selected_var)
        avail_layout.addWidget(self.lst_avail)

        btn_map = QPushButton("<- Map Selected Variable to PDO")
        btn_map.setStyleSheet("font-weight: bold;")
        btn_map.clicked.connect(self._on_add_selected_var)
        avail_layout.addWidget(btn_map)
        splitter.addWidget(self.avail_group)

        splitter.setSizes([280, 440, 320])
        
    def _current_indices(self) -> Tuple[str, int, int, int]:
        kind, num = self.cmb_pdo.currentData()
        offset = num - 1
        if kind == "RPDO":
            return kind, num, 0x1400 + offset, 0x1600 + offset
        return kind, num, 0x1800 + offset, 0x1A00 + offset

    def refresh_all(self) -> None:
        self._refresh_available_list()
        self._on_pdo_changed()

    def _refresh_available_list(self) -> None:
        self.lst_avail.clear()
        for idx, obj in sorted(self.doc.objects.items()):
            if 0x1000 <= idx <= 0x1FFF:
                continue
            if obj.is_var and obj.pdo_mapping and obj.data_type in CIA301_DATATYPES:
                dname, bits = CIA301_DATATYPES[obj.data_type]
                if bits > 0:
                    item = QListWidgetItem(f"0x{idx:04X}:00  {obj.parameter_name} ({dname}, {bits}b)")
                    item.setData(Qt.UserRole, (idx, 0, bits, obj.parameter_name))
                    self.lst_avail.addItem(item)
            else:
                for sub_idx, sub in sorted(obj.subindices.items()):
                    if sub_idx == 0 or not sub.pdo_mapping:
                        continue
                    dname, bits = CIA301_DATATYPES.get(sub.data_type, ("?", 0))
                    if bits > 0:
                        item = QListWidgetItem(
                            f"0x{idx:04X}:{sub_idx:02X}  {sub.parameter_name} ({dname}, {bits}b)"
                        )
                        item.setData(Qt.UserRole, (idx, sub_idx, bits, sub.parameter_name))
                        self.lst_avail.addItem(item)

    def _on_pdo_changed(self) -> None:
        kind, num, comm_idx, map_idx = self._current_indices()
        comm_obj = self.doc.objects.get(comm_idx)
        map_obj = self.doc.objects.get(map_idx)
        exists = (comm_obj is not None) and (map_obj is not None)

        self.btn_enable_pdo.setEnabled(not exists)
        self.btn_remove_pdo.setEnabled(exists)
        self.comm_group.setEnabled(exists)
        self.map_group.setEnabled(exists)
        self.avail_group.setEnabled(exists)

        is_tpdo = (kind == "TPDO")
        self.spn_inhibit.setEnabled(exists and is_tpdo)
        self.spn_event_timer.setEnabled(exists and is_tpdo)

        if not exists:
            self.txt_cob_id.clear()
            self.tbl_mapped.setRowCount(0)
            self.bar_bits.setValue(0)
            self.lbl_bits.setText("PDO not configured (click 'Enable / Create PDO')")
            return

        # Populate communication fields
        self.txt_cob_id.setText(comm_obj.subindices[1].default_value if 1 in comm_obj.subindices else "")
        ttype = comm_obj.subindices[2].default_value if 2 in comm_obj.subindices else "254"
        self.cmb_trans_type.setCurrentText(ttype)
        self.spn_inhibit.setValue(int(comm_obj.subindices[3].default_value, 0) if 3 in comm_obj.subindices else 0)
        self.spn_event_timer.setValue(int(comm_obj.subindices[5].default_value, 0) if 5 in comm_obj.subindices else 0)

        # Populate mapped slots table
        count = int(map_obj.subindices[0].default_value, 0) if 0 in map_obj.subindices else 0
        self.tbl_mapped.setRowCount(count)
        total_bits = 0

        for slot in range(1, count + 1):
            sub = map_obj.subindices.get(slot)
            if not sub:
                continue
            t_idx, t_sub, bits = EdsDocument.decode_pdo_mapping(sub.default_value)
            total_bits += bits
            t_name = self._lookup_name(t_idx, t_sub)
            self.tbl_mapped.setItem(slot - 1, 0, QTableWidgetItem(str(slot)))
            self.tbl_mapped.setItem(slot - 1, 1, QTableWidgetItem(f"0x{t_idx:04X}:{t_sub:02X}"))
            self.tbl_mapped.setItem(slot - 1, 2, QTableWidgetItem(t_name))
            self.tbl_mapped.setItem(slot - 1, 3, QTableWidgetItem(f"{bits}b  ({sub.default_value})"))

        self.bar_bits.setValue(min(total_bits, 64))
        bytes_used = (total_bits + 7) // 8
        self.lbl_bits.setText(f"Payload: {total_bits} / 64 bits ({bytes_used} / 8 bytes)")
        if total_bits > 64:
            self.lbl_bits.setStyleSheet("font-weight: bold; color: #b00020;")
        else:
            self.lbl_bits.setStyleSheet("font-weight: bold; color: #1b5e20;")

    def _lookup_name(self, idx: int, sub_idx: int) -> str:
        obj = self.doc.objects.get(idx)
        if not obj:
            return "(Missing Object)"
        if obj.is_var or sub_idx == 0:
            return obj.parameter_name
        sub = obj.subindices.get(sub_idx)
        return sub.parameter_name if sub else "(Missing SubIndex)"

    def _on_enable_pdo(self) -> None:
        kind, num, comm_idx, map_idx = self._current_indices()
        base_cob = (0x200 if kind == "RPDO" else 0x180) + (num - 1) * 0x100
        if comm_idx not in self.doc.objects:
            subs = {
                0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "5" if kind == "TPDO" else "2"),
                1: SubObject(1, f"COB-ID Used by {kind}{num}", 0x0007, "rw", f"$NODEID+0x{base_cob:X}"),
                2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
            }
            if kind == "TPDO":
                subs[3] = SubObject(3, "Inhibit Time", 0x0006, "rw", "100")
                subs[5] = SubObject(5, "Event Timer", 0x0006, "rw", "0")
            self.doc.add_object(CanObject(comm_idx, f"{kind}{num} Communication Parameter", 0x09, subindices=subs))

        if map_idx not in self.doc.objects:
            self.doc.add_object(CanObject(
                map_idx,
                f"{kind}{num} Mapping Parameter",
                0x09,
                subindices={0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", "0")},
            ))

        self._sync_pdo_counts()
        self._on_pdo_changed()
        self.document_modified.emit()

    def _on_remove_pdo(self) -> None:
        _, _, comm_idx, map_idx = self._current_indices()
        self.doc.remove_object(comm_idx)
        self.doc.remove_object(map_idx)
        self._sync_pdo_counts()
        self._on_pdo_changed()
        self.document_modified.emit()

    def _on_apply_comm(self) -> None:
        kind, _, comm_idx, _ = self._current_indices()
        comm_obj = self.doc.objects.get(comm_idx)
        if not comm_obj:
            return
        comm_obj.subindices[1].default_value = self.txt_cob_id.text().strip()
        ttype_raw = self.cmb_trans_type.currentText().split("-")[0].strip()
        comm_obj.subindices[2].default_value = ttype_raw
        if kind == "TPDO":
            if 3 in comm_obj.subindices:
                comm_obj.subindices[3].default_value = str(self.spn_inhibit.value())
            if 5 in comm_obj.subindices:
                comm_obj.subindices[5].default_value = str(self.spn_event_timer.value())
        self.document_modified.emit()

    def _get_mapped_entries(self, map_obj: CanObject) -> List[Tuple[int, int, int, str]]:
        count = int(map_obj.subindices[0].default_value, 0) if 0 in map_obj.subindices else 0
        entries = []
        for slot in range(1, count + 1):
            if slot in map_obj.subindices:
                idx, sub, bits = EdsDocument.decode_pdo_mapping(map_obj.subindices[slot].default_value)
                entries.append((idx, sub, bits, self._lookup_name(idx, sub)))
        return entries

    def _write_mapped_entries(self, map_obj: CanObject, entries: List[Tuple[int, int, int, str]]) -> None:
        map_obj.subindices = {
            0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", str(len(entries)))
        }
        for slot, (idx, sub, bits, name) in enumerate(entries, start=1):
            map_obj.subindices[slot] = SubObject(
                slot,
                f"Mapped {name}",
                0x0007,
                "rw",
                EdsDocument.encode_pdo_mapping(idx, sub, bits),
            )

    def _on_add_selected_var(self) -> None:
        item = self.lst_avail.currentItem()
        if not item:
            return
        _, _, _, map_idx = self._current_indices()
        map_obj = self.doc.objects.get(map_idx)
        if not map_obj:
            return

        idx, sub, bits, name = item.data(Qt.UserRole)
        entries = self._get_mapped_entries(map_obj)
        used_bits = sum(e[2] for e in entries)
        if used_bits + bits > 64:
            QMessageBox.warning(
                self,
                "64-Bit CAN Frame Limit Exceeded",
                f"Cannot add {name} ({bits} bits): {used_bits + bits} bits exceeds the 64-bit Classic CAN limit.",
            )
            return

        entries.append((idx, sub, bits, name))
        self._write_mapped_entries(map_obj, entries)
        self._on_pdo_changed()
        self.document_modified.emit()

    def _on_remove_slot(self) -> None:
        row = self.tbl_mapped.currentRow()
        if row < 0:
            return
        _, _, _, map_idx = self._current_indices()
        map_obj = self.doc.objects.get(map_idx)
        if not map_obj:
            return
        entries = self._get_mapped_entries(map_obj)
        if 0 <= row < len(entries):
            entries.pop(row)
            self._write_mapped_entries(map_obj, entries)
            self._on_pdo_changed()
            self.document_modified.emit()

    def _on_move_slot(self, delta: int) -> None:
        row = self.tbl_mapped.currentRow()
        if row < 0:
            return
        _, _, _, map_idx = self._current_indices()
        map_obj = self.doc.objects.get(map_idx)
        if not map_obj:
            return
        entries = self._get_mapped_entries(map_obj)
        new_row = row + delta
        if 0 <= new_row < len(entries):
            entries[row], entries[new_row] = entries[new_row], entries[row]
            self._write_mapped_entries(map_obj, entries)
            self._on_pdo_changed()
            self.tbl_mapped.selectRow(new_row)
            self.document_modified.emit()

    def _sync_pdo_counts(self) -> None:
        self.doc.device_info.nr_of_rx_pdo = sum(
            1 for idx in self.doc.objects if 0x1600 <= idx <= 0x17FF
        )
        self.doc.device_info.nr_of_tx_pdo = sum(
            1 for idx in self.doc.objects if 0x1A00 <= idx <= 0x1BFF
        )

