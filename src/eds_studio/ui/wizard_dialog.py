'''
Created on Dec 13, 2026

@author: jgnoss
'''
from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFormLayout, QGroupBox, QLineEdit, QSpinBox, QVBoxLayout, QWidget,
)
from eds_studio.core.eds_model import EdsDocument
from eds_studio.plugins.contracts import DeviceTemplatePlugin
from eds_studio.plugins.loader import load_template_plugins

class NewDeviceWizardDialog(QDialog):
    """Auto-discovers built-in and external template plugins to build a valid EDS."""

    def __init__(self, user_plugins_dir: str | Path | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New CANopen Device Wizard")
        self.setMinimumWidth(460)
        self.result_doc: EdsDocument | None = None

        self.templates: List[DeviceTemplatePlugin] = load_template_plugins(user_plugins_dir)
        self._param_widgets: Dict[str, QWidget] = {}

        layout = QVBoxLayout(self)

        # 1. Auto-discovered Profile Dropdown
        prof_group = QGroupBox("1. Select Device Template")
        prof_form = QFormLayout(prof_group)
        self.cmb_profile = QComboBox()
        for tpl in self.templates:
            self.cmb_profile.addItem(tpl.title, tpl)
        self.cmb_profile.currentIndexChanged.connect(self._on_template_changed)
        prof_form.addRow("Template:", self.cmb_profile)
        layout.addWidget(prof_group)

        # 2. Common Device Identity
        id_group = QGroupBox("2. Device Identity & Heartbeat")
        id_form = QFormLayout(id_group)
        self.txt_product_name = QLineEdit()
        self.txt_vendor_name = QLineEdit("Open Hardware")
        self.txt_product_code = QLineEdit()
        self.spn_heartbeat = QSpinBox()
        self.spn_heartbeat.setRange(0, 60000)
        self.spn_heartbeat.setSingleStep(100)
        self.spn_heartbeat.setValue(1000)
        self.spn_heartbeat.setSuffix(" ms")

        id_form.addRow("Product Name:", self.txt_product_name)
        id_form.addRow("Vendor Name:", self.txt_vendor_name)
        id_form.addRow("Product Code:", self.txt_product_code)
        id_form.addRow("Producer Heartbeat:", self.spn_heartbeat)
        layout.addWidget(id_group)

        # 3. Dynamic Template Parameters Box
        self.param_group = QGroupBox("3. Template Parameters")
        self.param_form = QFormLayout(self.param_group)
        layout.addWidget(self.param_group)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self.templates:
            self._on_template_changed(0)

    def _on_template_changed(self, idx: int):
        tpl: DeviceTemplatePlugin | None = self.cmb_profile.itemData(idx)
        if not tpl:
            return

        self.txt_product_name.setText(tpl.default_product_name)
        self.txt_product_code.setText(tpl.default_product_code)

        # Clear previous dynamic rows
        while self.param_form.rowCount() > 0:
            self.param_form.removeRow(0)
        self._param_widgets.clear()

        params = tpl.parameters()
        self.param_group.setVisible(bool(params))
        for p in params:
            if p.kind == "int":
                w = QSpinBox()
                w.setRange(p.min_val, p.max_val)
                w.setValue(int(p.default))
                if p.suffix:
                    w.setSuffix(p.suffix)
                self.param_form.addRow(p.label, w)
            elif p.kind == "bool":
                w = QCheckBox(p.label)
                w.setChecked(bool(p.default))
                self.param_form.addRow("", w)
            elif p.kind == "choice":
                w = QComboBox()
                for text, val in p.choices:
                    w.addItem(text, val)
                self.param_form.addRow(p.label, w)
            else:
                continue
            self._param_widgets[p.key] = w

    def _on_accept(self):
        tpl: DeviceTemplatePlugin | None = self.cmb_profile.currentData()
        if not tpl:
            return

        kwargs: Dict[str, Any] = {}
        for p in tpl.parameters():
            w = self._param_widgets.get(p.key)
            if isinstance(w, QSpinBox):
                kwargs[p.key] = w.value()
            elif isinstance(w, QCheckBox):
                kwargs[p.key] = w.isChecked()
            elif isinstance(w, QComboBox):
                kwargs[p.key] = w.currentData()

        doc = tpl.build(
            product_name=self.txt_product_name.text().strip() or tpl.default_product_name,
            heartbeat_ms=self.spn_heartbeat.value(),
            **kwargs,
        )
        doc.device_info.vendor_name = self.txt_vendor_name.text().strip() or "Open Hardware"
        doc.device_info.product_number = self.txt_product_code.text().strip() or tpl.default_product_code
        if 0x1018 in doc.objects and 2 in doc.objects[0x1018].subindices:
            doc.objects[0x1018].subindices[2].default_value = doc.device_info.product_number

        self.result_doc = doc
        self.accept()

