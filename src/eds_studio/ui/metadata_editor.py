'''
Created on Dec 15, 2026

@author: jgnoss
'''
from __future__ import annotations
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox,
    QTextEdit, QVBoxLayout, QWidget,
)
from eds_studio.core.eds_model import EdsDocument

class MetadataEditorWidget(QWidget):
    """Visual editor for [FileInfo], [DeviceInfo], BaudRates, and 0x1018 Identity sync."""

    document_modified = Signal()

    def __init__(self, doc: EdsDocument, parent=None):
        super().__init__(parent)
        self.doc = doc
        self._build_ui()
        self.refresh_from_doc()

    def set_document(self, doc: EdsDocument) -> None:
        self.doc = doc
        self.refresh_from_doc()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)
        root = QVBoxLayout(container)

        top_row = QHBoxLayout()

        # Left Column: [DeviceInfo] & Identity
        dev_group = QGroupBox("[DeviceInfo] & Object 0x1018 Identity")
        dev_form = QFormLayout(dev_group)

        self.txt_vendor_name = QLineEdit()
        self.txt_vendor_num = QLineEdit()
        self.txt_product_name = QLineEdit()
        self.txt_product_num = QLineEdit()
        self.txt_rev_num = QLineEdit()
        self.txt_order_code = QLineEdit()

        self.spn_granularity = QSpinBox()
        self.spn_granularity.setRange(1, 64)
        self.chk_boot_slave = QCheckBox("Simple Boot-Up Slave")
        self.chk_boot_master = QCheckBox("Simple Boot-Up Master")
        self.chk_lss = QCheckBox("LSS Supported (Layer Setting Services)")
        self.chk_group_msg = QCheckBox("Group Messaging Supported")

        self.lbl_pdo_counts = QLabel("RPDOs: 0  |  TPDOs: 0")
        self.lbl_pdo_counts.setStyleSheet("font-weight: bold; color: #333;")

        dev_form.addRow("Vendor Name:", self.txt_vendor_name)
        dev_form.addRow("Vendor Number (0x1018:01):", self.txt_vendor_num)
        dev_form.addRow("Product Name:", self.txt_product_name)
        dev_form.addRow("Product Number (0x1018:02):", self.txt_product_num)
        dev_form.addRow("Revision Number (0x1018:03):", self.txt_rev_num)
        dev_form.addRow("Order Code:", self.txt_order_code)
        dev_form.addRow("Mapping Granularity (bits):", self.spn_granularity)
        dev_form.addRow("Active PDO Channels:", self.lbl_pdo_counts)
        dev_form.addRow("", self.chk_boot_slave)
        dev_form.addRow("", self.chk_boot_master)
        dev_form.addRow("", self.chk_lss)
        dev_form.addRow("", self.chk_group_msg)
        top_row.addWidget(dev_group, stretch=1)

        # Right Column: [FileInfo] & Comments
        file_group = QGroupBox("[FileInfo] & Notes")
        file_form = QFormLayout(file_group)

        self.txt_file_name = QLineEdit()
        self.spn_file_ver = QSpinBox()
        self.spn_file_ver.setRange(0, 255)
        self.spn_file_rev = QSpinBox()
        self.spn_file_rev.setRange(0, 255)
        self.txt_eds_ver = QLineEdit()
        self.txt_desc = QLineEdit()
        self.txt_created_by = QLineEdit()
        self.txt_modified_by = QLineEdit()
        self.lbl_timestamps = QLabel("-")
        self.lbl_timestamps.setStyleSheet("color: #555;")
        self.txt_comments = QTextEdit()
        self.txt_comments.setPlaceholderText("Optional [Comments] lines stored in the .eds header...")
        self.txt_comments.setMaximumHeight(90)

        file_form.addRow("File Name:", self.txt_file_name)
        file_form.addRow("File Version:", self.spn_file_ver)
        file_form.addRow("File Revision:", self.spn_file_rev)
        file_form.addRow("EDS Version:", self.txt_eds_ver)
        file_form.addRow("Description:", self.txt_desc)
        file_form.addRow("Created By:", self.txt_created_by)
        file_form.addRow("Modified By:", self.txt_modified_by)
        file_form.addRow("Timestamps:", self.lbl_timestamps)
        file_form.addRow("Comments:", self.txt_comments)
        top_row.addWidget(file_group, stretch=1)

        root.addLayout(top_row)

        # Supported CAN Baud Rates Matrix
        baud_group = QGroupBox("Supported CAN Bitrates (kbps)")
        baud_grid = QGridLayout(baud_group)
        self.baud_checks: dict[str, QCheckBox] = {}
        bauds = [
            ("baud_10", "10 kbps"),
            ("baud_20", "20 kbps"),
            ("baud_50", "50 kbps"),
            ("baud_125", "125 kbps"),
            ("baud_250", "250 kbps"),
            ("baud_500", "500 kbps"),
            ("baud_800", "800 kbps"),
            ("baud_1000", "1000 kbps (1 Mbps)"),
        ]
        for idx, (attr, label) in enumerate(bauds):
            chk = QCheckBox(label)
            self.baud_checks[attr] = chk
            baud_grid.addWidget(chk, idx // 4, idx % 4)
        root.addWidget(baud_group)

        # Apply Button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_apply = QPushButton("Apply Metadata & Sync 0x1018 Identity")
        btn_apply.setStyleSheet("font-weight: bold; padding: 6px 14px;")
        btn_apply.clicked.connect(self._on_apply)
        btn_row.addWidget(btn_apply)
        root.addLayout(btn_row)
        
    def refresh_from_doc(self) -> None:
        di = self.doc.device_info
        fi = self.doc.file_info

        self.txt_vendor_name.setText(di.vendor_name)
        self.txt_vendor_num.setText(di.vendor_number)
        self.txt_product_name.setText(di.product_name)
        self.txt_product_num.setText(di.product_number)
        self.txt_rev_num.setText(di.revision_number)
        self.txt_order_code.setText(di.order_code)
        self.spn_granularity.setValue(di.granularity)
        self.chk_boot_slave.setChecked(di.simple_boot_up_slave)
        self.chk_boot_master.setChecked(di.simple_boot_up_master)
        self.chk_lss.setChecked(di.lss_supported)
        self.chk_group_msg.setChecked(di.group_messaging)
        self.lbl_pdo_counts.setText(
            f"RPDOs: {di.nr_of_rx_pdo}  |  TPDOs: {di.nr_of_tx_pdo}"
        )

        for attr, chk in self.baud_checks.items():
            chk.setChecked(bool(getattr(di, attr, False)))

        self.txt_file_name.setText(fi.file_name)
        self.spn_file_ver.setValue(fi.file_version)
        self.spn_file_rev.setValue(fi.file_revision)
        self.txt_eds_ver.setText(fi.eds_version)
        self.txt_desc.setText(fi.description)
        self.txt_created_by.setText(fi.created_by)
        self.txt_modified_by.setText(fi.modified_by)
        self.lbl_timestamps.setText(
            f"Created: {fi.creation_date} {fi.creation_time}  |  Modified: {fi.modification_date} {fi.modification_time}"
        )
        self.txt_comments.setPlainText("\n".join(self.doc.comments))

    def _on_apply(self) -> None:
        di = self.doc.device_info
        fi = self.doc.file_info

        di.vendor_name = self.txt_vendor_name.text().strip() or "Open Hardware"
        di.vendor_number = self.txt_vendor_num.text().strip() or "0x00000000"
        di.product_name = self.txt_product_name.text().strip() or "CANopen Device"
        di.product_number = self.txt_product_num.text().strip() or "0x00000001"
        di.revision_number = self.txt_rev_num.text().strip() or "0x00010000"
        di.order_code = self.txt_order_code.text().strip() or "0"
        di.granularity = self.spn_granularity.value()
        di.simple_boot_up_slave = self.chk_boot_slave.isChecked()
        di.simple_boot_up_master = self.chk_boot_master.isChecked()
        di.lss_supported = self.chk_lss.isChecked()
        di.group_messaging = self.chk_group_msg.isChecked()

        for attr, chk in self.baud_checks.items():
            setattr(di, attr, chk.isChecked())

        fi.file_name = self.txt_file_name.text().strip() or fi.file_name
        fi.file_version = self.spn_file_ver.value()
        fi.file_revision = self.spn_file_rev.value()
        fi.eds_version = self.txt_eds_ver.text().strip() or "4.0"
        fi.description = self.txt_desc.text().strip()
        fi.created_by = self.txt_created_by.text().strip() or "Open EDS Studio"
        fi.modified_by = self.txt_modified_by.text().strip() or "Open EDS Studio"

        raw_comments = self.txt_comments.toPlainText().splitlines()
        self.doc.comments = [line for line in raw_comments if line.strip()]

        # Keep Object 0x1018 (Identity Object) synchronized with [DeviceInfo]
        if 0x1018 in self.doc.objects:
            subs = self.doc.objects[0x1018].subindices
            if 1 in subs:
                subs[1].default_value = di.vendor_number
            if 2 in subs:
                subs[2].default_value = di.product_number
            if 3 in subs:
                subs[3].default_value = di.revision_number

        self.document_modified.emit()

