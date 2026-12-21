'''
Created on Dec 13, 2026

@author: jgnoss
'''
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QMainWindow, QMessageBox, QPushButton, QSplitter, QToolBar,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, QTabWidget, 
)
from eds_studio.config.settings_manager import load_system_config, save_system_config
from eds_studio.core.eds_model import (
    ACCESS_TYPES, CIA301_DATATYPES, CanObject, EdsDocument, SubObject,
)
from eds_studio.core.product_catalog import (
    CatalogSchemaError, ProductCatalog, ProductRecord,
)
from importlib.metadata import PackageNotFoundError, version as pkg_version
from eds_studio.core.validator import validate_eds
from eds_studio.plugins.loader import load_exporter_plugins
from eds_studio.plugins.templates.cia401 import create_cia401_io_device
from eds_studio.ui.catalog_dialog import ProductCatalogDialog
from eds_studio.ui.wizard_dialog import NewDeviceWizardDialog
from eds_studio.ui.pdo_mapper import PdoMapperWidget
from eds_studio.ui.metadata_editor import MetadataEditorWidget
from eds_studio.ui.bus_configurator import BusConfiguratorWidget
from eds_studio.ui.device_builder import GraphicalDeviceBuilderWidget
from eds_studio.ui.schematic_canvas import BusSchematicTabWidget
from eds_studio.ui.symbol_editor import SymbolEditorTabWidget
from eds_studio.ui.icon_resolver import get_tab_icon
from eds_studio.ui.welcome_tab import WelcomeTabWidget

class MainWindow(QMainWindow):
    def __init__(self, workenv: str = "prod", parent=None):
        super().__init__(parent)

        # 1. Load configuration mappings
        self.sys_settings = load_system_config()

        # 2. Extract profile context branch (defaults to "prod")
        self.workenv = workenv if workenv in self.sys_settings else "prod"
        self.sysconfig = self.sys_settings[self.workenv]

        # 3. Initialize SQLite Product Catalog with schema fallback
        cat_cfg = self.sysconfig["catalog"]
        try:
            self.catalog = ProductCatalog(
                cat_cfg.get("db_path"), table_name=cat_cfg.get("table_name")
            )
        except CatalogSchemaError as exc:
            QMessageBox.warning(
                self,
                "Catalog Database Fallback",
                f"{exc}\n\nFalling back to default catalog.",
            )
            self.catalog = ProductCatalog()

        self.catalog_dialog: ProductCatalogDialog | None = None

        # 4. Load built-in + external exporter plugins
        self.user_plugins_dir = self.sysconfig.get("paths", {}).get("user_plugins_dir")
        self.exporters = load_exporter_plugins(self.user_plugins_dir)

        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)
        act_catalog = QAction("Product Catalog (SQLite)...", self)
        act_catalog.setShortcut("Ctrl+P")
        act_catalog.triggered.connect(self._on_open_catalog)
        toolbar.addAction(act_catalog)

        self.doc: EdsDocument = create_cia401_io_device("STM32G0B1 4-In 4-Out I/O", 4, 4)
        self.current_path: Path | None = None

        self.lbl_active_file = QLabel("Active File: Unsaved new.eds")
        self.lbl_active_file.setStyleSheet("color: #444; padding-right: 8px;")
        self.statusBar().addPermanentWidget(self.lbl_active_file)
        self._update_window_title()

        self.resize(1120, 700)

        self._build_menus()
        self._build_ui()
        self._refresh_tree()
        self._run_validation()

    def _build_menus(self):
        menubar = self.menuBar()

        # File Menu
        file_menu = menubar.addMenu("&File")
        act_wizard = QAction("&New Device Wizard...", self)
        act_wizard.setShortcut("Ctrl+N")
        act_wizard.triggered.connect(self._on_new_wizard)

        act_open = QAction("&Open EDS / DCF...", self)
        act_open.setShortcut("Ctrl+O")
        act_open.triggered.connect(self._on_open)

        act_save = QAction("&Save", self)
        act_save.setShortcut("Ctrl+S")
        act_save.triggered.connect(self._on_save)

        act_save_as = QAction("Save &As...", self)
        act_save_as.setShortcut("Ctrl+Shift+S")
        act_save_as.triggered.connect(self._on_save_as)

        file_menu.addAction(act_wizard)
        file_menu.addAction(act_open)
        file_menu.addSeparator()
        file_menu.addAction(act_save)
        file_menu.addAction(act_save_as)

        # Tools / Exporters Menu
        tools_menu = menubar.addMenu("&Tools")
        act_validate = QAction("&Validate Object Dictionary", self)
        act_validate.setShortcut("F7")
        act_validate.triggered.connect(self._run_validation)
        tools_menu.addAction(act_validate)
        tools_menu.addSeparator()

        tool_overrides = self.sysconfig.get("tools", {})
        for exp in self.exporters:
            act_exp = QAction(f"Export: {exp.name}...", self)
            avail = exp.is_available(tool_overrides)
            act_exp.setEnabled(avail)
            if not avail:
                act_exp.setToolTip(exp.unavailable_reason())
            act_exp.triggered.connect(lambda checked=False, e=exp: self._on_export(e))
            tools_menu.addAction(act_exp)
            
        # Help Menu
        help_menu = menubar.addMenu("&Help")
        act_about = QAction("&About Open EDS Studio...", self)
        act_about.triggered.connect(self._on_about)
        help_menu.addAction(act_about)



    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        self.tabs = QTabWidget()
        
        self.welcome_tab = WelcomeTabWidget(workenv=self.workenv, parent=self)
        self.welcome_tab.action_triggered.connect(self._on_welcome_action)
        
        splitter = QSplitter(Qt.Horizontal)

        self.pdo_mapper = PdoMapperWidget(self.doc, self)
        self.pdo_mapper.document_modified.connect(self._on_pdo_mapper_changed)
        
        self.metadata_editor = MetadataEditorWidget(self.doc, self)
        self.metadata_editor.document_modified.connect(self._on_metadata_changed)
        
        self.bus_configurator = BusConfiguratorWidget(self.catalog, self.sysconfig, self)

        self.device_builder = GraphicalDeviceBuilderWidget(
            user_plugins_dir=self.user_plugins_dir, parent=self
        )
        self.device_builder.device_generated.connect(self._on_device_built)

        self.schematic_tab = BusSchematicTabWidget(self.catalog, self.sysconfig, self)
        
        self.symbol_editor = SymbolEditorTabWidget(self)
        self.symbol_editor.device_generated.connect(self._on_device_built)
        
        self._add_studio_tab(
             self.welcome_tab, "Welcome", "welcome", "★", "#37474f",
             "Start screen with quick actions for creating or opening CANopen devices and bus schematics.",
        )
        self._add_studio_tab(
            self.symbol_editor, "Symbol Architect", "symbol", "SYM", "#1565c0",
            "KiCad-style Symbol & Object Dictionary Architect backed by the CiA specification database.",
        )
        self._add_studio_tab(
            self.device_builder, "Block Builder", "blocks", "BLK", "#2e7d32",
            "Snap functional hardware blocks (Digital/Analog I/O, CiA 402 Servo, EEPROM) onto a virtual board.",
        )
        self._add_studio_tab(
            self.schematic_tab, "Bus Schematic", "bus_cad", "CAD", "#ef6c00",
            "Visual multi-node CANopen bus schematic: place devices and draw peer-to-peer TPDO -> RPDO wires.",
        )
        self._add_studio_tab(
            self.pdo_mapper, "PDO Frame Map", "pdo", "64b", "#00838f",
            "Visual 8-byte (64-bit) CAN frame register diagram and RPDO/TPDO slot packer.",
        )
        self._add_studio_tab(
             self.metadata_editor, "Device Info", "info", "ID", "#5d4037",
             "Edit FileInfo, DeviceInfo, supported bitrates, and Object 0x1018 Identity registers.",
         )
        self._add_studio_tab(
            splitter, "Object Dictionary", "od_hex", "0x", "#455a64",
            "Expert Object Dictionary hex tree and raw subindex property inspector.",
        )
        self._add_studio_tab(
            self.bus_configurator, "Bus Table", "bus_tbl", "YML", "#6a1b9a",
            "Tabular master.yml network configurator and dcfgen compiler.",
        )

        self.tabs.currentChanged.connect(self._on_tab_changed)
        
        main_layout.addWidget(self.tabs, stretch=3)


        # Left Pane: Object Dictionary Tree
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        self.txt_filter = QLineEdit()
        self.txt_filter.setPlaceholderText("Filter by hex index (e.g. 6000) or name...")
        self.txt_filter.textChanged.connect(self._refresh_tree)
        left_layout.addWidget(self.txt_filter)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Index / Sub", "Parameter Name", "Type"])
        self.tree.setColumnWidth(0, 120)
        self.tree.setColumnWidth(1, 240)
        self.tree.currentItemChanged.connect(self._on_item_selected)
        left_layout.addWidget(self.tree)

        btn_row = QHBoxLayout()
        btn_add_obj = QPushButton("+ Add Object")
        btn_add_obj.clicked.connect(self._on_add_object)
        btn_add_sub = QPushButton("+ Add SubIndex")
        btn_add_sub.clicked.connect(self._on_add_subindex)
        btn_del = QPushButton("Delete")
        btn_del.clicked.connect(self._on_delete_item)
        btn_row.addWidget(btn_add_obj)
        btn_row.addWidget(btn_add_sub)
        btn_row.addWidget(btn_del)
        left_layout.addLayout(btn_row)

        splitter.addWidget(left_panel)

        # Right Pane: Property Inspector
        right_panel = QGroupBox("Object / SubIndex Inspector")
        form = QFormLayout(right_panel)

        self.lbl_coord = QLabel("-")
        self.lbl_coord.setStyleSheet("font-weight: bold;")
        self.txt_name = QLineEdit()
        self.cmb_dtype = QComboBox()
        for code, (dname, bits) in CIA301_DATATYPES.items():
            self.cmb_dtype.addItem(f"0x{code:04X} - {dname} ({bits}b)", code)

        self.cmb_access = QComboBox()
        self.cmb_access.addItems(ACCESS_TYPES)
        self.txt_default = QLineEdit()
        self.txt_low = QLineEdit()
        self.txt_high = QLineEdit()
        self.chk_pdo = QCheckBox("Allow PDO Mapping (PDOMapping=1)")

        btn_apply = QPushButton("Apply Changes")
        btn_apply.clicked.connect(self._on_apply_inspector)

        form.addRow("Address:", self.lbl_coord)
        form.addRow("Parameter Name:", self.txt_name)
        form.addRow("Data Type:", self.cmb_dtype)
        form.addRow("Access Type:", self.cmb_access)
        form.addRow("Default Value:", self.txt_default)
        form.addRow("Low Limit (opt):", self.txt_low)
        form.addRow("High Limit (opt):", self.txt_high)
        form.addRow("", self.chk_pdo)
        form.addRow("", btn_apply)

        splitter.addWidget(right_panel)
        splitter.setSizes([560, 520])

        # Bottom Pane: CiA 306 Validation Console
        val_group = QGroupBox("CiA 306 & Lely Validation Check")
        val_layout = QVBoxLayout(val_group)
        self.lst_issues = QListWidget()
        self.lst_issues.setMaximumHeight(130)
        val_layout.addWidget(self.lst_issues)
        main_layout.addWidget(val_group, stretch=1)
        
    def _update_window_title(self) -> None:
        file_label = self.current_path.name if self.current_path else "new.eds (unsaved)"
        prod_name = self.doc.device_info.product_name or "Untitled Device"
        self.setWindowTitle(
            f"Open EDS Studio [{self.workenv.upper()}] — {file_label} ({prod_name})"
        )
        if hasattr(self, "lbl_active_file"):
            full_path = str(self.current_path) if self.current_path else "Unsaved new.eds"
            self.lbl_active_file.setText(f"Active File: {full_path}")

    def _refresh_tree(self):
        query = self.txt_filter.text().strip().lower()
        self.tree.clear()

        for idx, obj in sorted(self.doc.objects.items()):
            idx_str = f"0x{idx:04X}"
            matches_obj = (not query) or (query in idx_str.lower()) or (query in obj.parameter_name.lower())

            obj_item = QTreeWidgetItem([idx_str, obj.parameter_name, f"0x{obj.object_type:02X}"])
            obj_item.setData(0, Qt.UserRole, (idx, -1))

            has_matching_sub = False
            for sub_idx, sub in sorted(obj.subindices.items()):
                sub_str = f"  :{sub_idx:02X}"
                matches_sub = (not query) or (query in f"{idx_str}:{sub_idx:02X}".lower()) or (query in sub.parameter_name.lower())
                if matches_obj or matches_sub:
                    dt_name = CIA301_DATATYPES.get(sub.data_type, ("?", 0))[0]
                    sub_item = QTreeWidgetItem([sub_str, sub.parameter_name, dt_name])
                    sub_item.setData(0, Qt.UserRole, (idx, sub_idx))
                    obj_item.addChild(sub_item)
                    has_matching_sub = True

            if matches_obj or has_matching_sub:
                self.tree.addTopLevelItem(obj_item)
                obj_item.setExpanded(True)

    def _on_item_selected(self, current: QTreeWidgetItem | None, _prev):
        if not current:
            return
        idx, sub_idx = current.data(0, Qt.UserRole)
        obj = self.doc.objects.get(idx)
        if not obj:
            return

        if sub_idx == -1:
            self.lbl_coord.setText(f"0x{idx:04X} ({obj.category})")
            self.txt_name.setText(obj.parameter_name)
            editable_var = obj.is_var
            self.cmb_dtype.setEnabled(editable_var)
            self.cmb_access.setEnabled(editable_var)
            self.txt_default.setEnabled(editable_var)
            self.txt_low.setEnabled(editable_var)
            self.txt_high.setEnabled(editable_var)
            self.chk_pdo.setEnabled(editable_var)
            if editable_var:
                self._select_dtype(obj.data_type or 0x0005)
                self.cmb_access.setCurrentText(obj.access_type or "rw")
                self.txt_default.setText(obj.default_value or "0")
                self.txt_low.setText(obj.low_limit or "")
                self.txt_high.setText(obj.high_limit or "")
                self.chk_pdo.setChecked(bool(obj.pdo_mapping))
        else:
            sub = obj.subindices[sub_idx]
            self.lbl_coord.setText(f"0x{idx:04X}:{sub_idx:02X}")
            self.txt_name.setText(sub.parameter_name)
            for w in (self.cmb_dtype, self.cmb_access, self.txt_default, self.txt_low, self.txt_high, self.chk_pdo):
                w.setEnabled(True)
            self._select_dtype(sub.data_type)
            self.cmb_access.setCurrentText(sub.access_type)
            self.txt_default.setText(sub.default_value)
            self.txt_low.setText(sub.low_limit or "")
            self.txt_high.setText(sub.high_limit or "")
            self.chk_pdo.setChecked(sub.pdo_mapping)

    def _select_dtype(self, code: int):
        for i in range(self.cmb_dtype.count()):
            if self.cmb_dtype.itemData(i) == code:
                self.cmb_dtype.setCurrentIndex(i)
                return 
                
    def _on_apply_inspector(self):
        item = self.tree.currentItem()
        if not item:
            return
        idx, sub_idx = item.data(0, Qt.UserRole)
        obj = self.doc.objects.get(idx)
        if not obj:
            return

        if sub_idx == -1:
            obj.parameter_name = self.txt_name.text().strip()
            if obj.is_var:
                obj.data_type = self.cmb_dtype.currentData()
                obj.access_type = self.cmb_access.currentText()
                obj.default_value = self.txt_default.text().strip()
                obj.low_limit = self.txt_low.text().strip() or None
                obj.high_limit = self.txt_high.text().strip() or None
                obj.pdo_mapping = self.chk_pdo.isChecked()
        else:
            sub = obj.subindices[sub_idx]
            sub.parameter_name = self.txt_name.text().strip()
            sub.data_type = self.cmb_dtype.currentData()
            sub.access_type = self.cmb_access.currentText()
            sub.default_value = self.txt_default.text().strip()
            sub.low_limit = self.txt_low.text().strip() or None
            sub.high_limit = self.txt_high.text().strip() or None
            sub.pdo_mapping = self.chk_pdo.isChecked()
        self._sync_all_views(doc_replaced=False)
        
    def _on_welcome_action(self, action_key: str) -> None:
        if action_key == "symbol_architect":
            self.tabs.setCurrentWidget(self.symbol_editor)
        elif action_key == "block_builder":
            self.tabs.setCurrentWidget(self.device_builder)
        elif action_key == "bus_schematic":
            self.tabs.setCurrentWidget(self.schematic_tab)
        elif action_key == "open_eds":
            self._on_open()
    
    def _on_tab_changed(self, idx: int) -> None:
        widget = self.tabs.widget(idx)
        if widget is self.bus_configurator:
            self.bus_configurator.refresh_catalog_combo()
        elif widget is self.schematic_tab:
            self.schematic_tab.refresh_palette()
    
        # Show the CiA 306 validation console only on device-editing tabs (4, 5, 6)
        if hasattr(self, "val_group"):
            self.val_group.setVisible(idx in (4, 5, 6))

    def _on_add_object(self):
        text, ok = QInputDialog.getText(self, "Add Object", "Hex Index (e.g. 0x2000):")
        if not ok or not text.strip():
            return
        try:
            idx = int(text.strip(), 16)
        except ValueError:
            QMessageBox.warning(self, "Invalid Index", "Enter a valid hexadecimal index such as 0x2000.")
            return
        if idx in self.doc.objects:
            QMessageBox.information(self, "Exists", f"Object 0x{idx:04X} already exists.")
            return
        self.doc.add_object(CanObject(idx, f"Manufacturer Object 0x{idx:04X}", 0x07, 0x0005, "rw", "0", False))
        self._sync_all_views(doc_replaced=False)

    def _on_add_subindex(self):
        item = self.tree.currentItem()
        if not item:
            return
        idx, _ = item.data(0, Qt.UserRole)
        obj = self.doc.objects[idx]
        if obj.is_var:
            obj.object_type = 0x09
            obj.subindices[0] = SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "1")
            obj.subindices[1] = SubObject(
                1, "SubIndex 1", obj.data_type or 0x0005,
                obj.access_type or "rw", obj.default_value or "0", bool(obj.pdo_mapping)
            )
            obj.data_type = None
        else:
            next_sub = max(obj.subindices.keys(), default=0) + 1
            obj.subindices[next_sub] = SubObject(next_sub, f"SubIndex {next_sub}", 0x0005, "rw", "0", False)
            if 0 in obj.subindices:
                obj.subindices[0].default_value = str(next_sub)
        self._refresh_tree()
        self.pdo_mapper.refresh_all()
        self._run_validation()

    def _on_delete_item(self):
        item = self.tree.currentItem()
        if not item:
            return
        idx, sub_idx = item.data(0, Qt.UserRole)
        if sub_idx == -1:
            self.doc.remove_object(idx)
        else:
            self.doc.objects[idx].subindices.pop(sub_idx, None)
        self._refresh_tree()
        self.pdo_mapper.refresh_all()
        self._run_validation()

    def _run_validation(self):
        self.lst_issues.clear()
        issues = validate_eds(self.doc)
        if not issues:
            self.lst_issues.addItem("[OK] No CiA 306 or Lely validation issues found.")
        else:
            for issue in issues:
                self.lst_issues.addItem(issue.format_text())

    def _on_new_wizard(self):
        dlg = NewDeviceWizardDialog(user_plugins_dir=self.user_plugins_dir, parent=self)
        if dlg.exec() and dlg.result_doc:
            self.doc = dlg.result_doc
            self.current_path = None
            self._sync_all_views(doc_replaced=True)
            
    def _sync_all_views(self, doc_replaced: bool = False) -> None:
        """Single entry point to keep every tab, title bar, and validator synchronized."""
        self._update_window_title()
        self._refresh_tree()
        if hasattr(self, "pdo_mapper"):
            if doc_replaced:
                self.pdo_mapper.set_document(self.doc)
            else:
                self.pdo_mapper.refresh_all()
        if hasattr(self, "metadata_editor"):
            if doc_replaced:
                self.metadata_editor.set_document(self.doc)
            else:
                self.metadata_editor.refresh_from_doc()
        self._run_validation()

    def _on_device_built(self, doc: EdsDocument) -> None:
        self.doc = doc
        self.current_path = None
        self._sync_all_views(doc_replaced=True)
        self.tabs.setCurrentIndex(0)
        self.statusBar().showMessage(
            f"Synthesized '{self.doc.device_info.product_name}' from visual blocks!", 4000
        )

    def _on_open(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open EDS / DCF", "", "CANopen EDS/DCF (*.eds *.dcf);;All Files (*)"
        )
        if not path:
            return
        self.doc = EdsDocument.load(path)
        self.current_path = Path(path)
        self._sync_all_views(doc_replaced=True)

    def _on_save(self):
        if not self.current_path:
            self._on_save_as()
            return
        self.doc.save(self.current_path)
        self.statusBar().showMessage(f"Saved {self.current_path}", 3000)
        self.metadata_editor.refresh_from_doc()

    def _on_save_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save EDS", "device.eds", "CANopen EDS (*.eds);;CANopen DCF (*.dcf)"
        )
        if not path:
            return
        self.current_path = Path(path)
        self.doc.save(self.current_path)
        self._update_window_title()
        self.statusBar().showMessage(f"Saved {self.current_path}", 3000)
        self.metadata_editor.refresh_from_doc()

    def _on_export(self, exporter):
        stem = self.current_path.stem if self.current_path else "device"
        default_name = exporter.default_filename(stem)
        path, _ = QFileDialog.getSaveFileName(
            self, exporter.name, default_name, exporter.file_filter
        )
        if not path:
            return
        tool_overrides = self.sysconfig.get("tools", {})
        res = exporter.export(self.doc, Path(path), tool_overrides=tool_overrides)
        if res.success:
            QMessageBox.information(self, "Export Successful", res.message)
        else:
            QMessageBox.critical(self, "Export Failed", res.message)

    def _on_open_catalog(self):
        if self.catalog_dialog is None:
            self.catalog_dialog = ProductCatalogDialog(self.catalog, self)
            self.catalog_dialog.apply_identity_requested.connect(self._on_apply_catalog_record)
            self.catalog_dialog.open_eds_requested.connect(self._on_open_catalog_eds)
            self.catalog_dialog.capture_current_requested.connect(self._on_capture_to_catalog)
            self.catalog_dialog.db_changed.connect(self._on_catalog_db_changed)
        self.catalog_dialog.show()
        self.catalog_dialog.raise_()
        self.catalog_dialog.activateWindow()

    def _on_capture_to_catalog(self):
        if not self.catalog_dialog:
            return
        di = self.doc.device_info
        self.catalog_dialog.load_from_document(
            vendor_name=di.vendor_name,
            vendor_id=di.vendor_number,
            product_name=di.product_name,
            product_code=di.product_number,
            revision=di.revision_number,
            eds_path=str(self.current_path) if self.current_path else "",
        )

    def _on_apply_catalog_record(self, rec: ProductRecord):
        di = self.doc.device_info
        di.vendor_name = rec.vendor_name
        di.vendor_number = f"0x{rec.vendor_id:08X}"
        di.product_name = rec.product_name
        di.product_number = f"0x{rec.product_code:08X}"
        di.revision_number = f"0x{rec.revision_number:08X}"

        # Keep Object 0x1018 (Identity Object) synchronized with [DeviceInfo]
        if 0x1018 in self.doc.objects:
            subs = self.doc.objects[0x1018].subindices
            if 1 in subs:
                subs[1].default_value = di.vendor_number
            if 2 in subs:
                subs[2].default_value = di.product_number
            if 3 in subs:
                subs[3].default_value = di.revision_number

        self._update_window_title()
        self._refresh_tree()
        self.metadata_editor.refresh_from_doc()
        self._run_validation()
        self.statusBar().showMessage(
            f"Applied catalog identity: {di.product_name} ({di.product_number})", 4000
        )

    def _on_open_catalog_eds(self, path: str):
        self.doc = EdsDocument.load(path)
        self.current_path = Path(path)
        self._sync_all_views(doc_replaced=True)

    def _on_catalog_db_changed(self, new_db_path: str):
        self.sysconfig["catalog"]["db_path"] = new_db_path
        save_system_config(self.sys_settings)

    def _on_pdo_mapper_changed(self):
        self._sync_all_views(doc_replaced=False)
        
    def _on_metadata_changed(self):
        self._sync_all_views(doc_replaced=False)



    def _sync_all_views(self, doc_replaced: bool = False) -> None:
        """Single entry point to keep every tab, title bar, and validator synchronized."""
        self._update_window_title()
        self._refresh_tree()
        if hasattr(self, "pdo_mapper"):
            if doc_replaced:
                self.pdo_mapper.set_document(self.doc)
            else:
                self.pdo_mapper.refresh_all()
        if hasattr(self, "metadata_editor"):
            if doc_replaced:
                self.metadata_editor.set_document(self.doc)
            else:
                self.metadata_editor.refresh_from_doc()
        self._run_validation()
        
        
    def _on_about(self) -> None:
        try:
            app_ver = pkg_version("open-eds-studio")
        except PackageNotFoundError:
            app_ver = "0.1.0-alpha"
    
        plugins_path = self.user_plugins_dir or "Not configured"
        db_path = self.sysconfig.get("catalog", {}).get("db_path", "Default")
    
        about_html = (
             f"<h3>Open EDS Studio <small>(v{app_ver})</small></h3>"
             "<p>Open-source, cross-platform desktop workbench for creating, validating, "
             "and assembling CANopen Electronic Data Sheets (<code>.eds</code>), "
             "Device Configuration Files (<code>.dcf</code>), and multi-node bus topologies.</p>"
             "<p><b>Repository:</b> <a href='https://github.com/ju-emb/open-eds-studio.git'>"
             "https://github.com</a><br>"
             "<b>License:</b> MIT License<br>"
             f"<b>Active Profile:</b> <code>{self.workenv.upper()}</code><br>"
             f"<b>User Plugins Folder:</b> <code>{plugins_path}</code><br>"
             f"<b>Catalog Database:</b> <code>{db_path}</code></p>"
             "<p><small>Built around Lely CANopen (<code>dcf2c</code> / <code>dcfgen</code>). "
             "Architected and maintained by ju-emb with AI-assisted development.</small></p>"
        )
        QMessageBox.about(self, "About Open EDS Studio", about_html)

    def _add_studio_tab(
        self, widget: QWidget, label: str, tab_key: str, badge: str, color: str, tooltip: str
    ) -> int:
        idx = self.tabs.addTab(widget, get_tab_icon(tab_key, badge, color), label)
        self.tabs.setTabToolTip(idx, tooltip)
        return idx


    def _on_tab_changed(self, idx: int) -> None:
        if idx == 3 and hasattr(self, "bus_configurator"):
            self.bus_configurator.refresh_catalog_combo()
        elif idx == 5 and hasattr(self, "schematic_tab"):
            self.schematic_tab.refresh_palette()

