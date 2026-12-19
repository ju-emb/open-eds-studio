'''
Created on Dec 13, 2026

@author: jgnoss
'''
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout,
)
from eds_studio.core.product_catalog import ProductCatalog, ProductRecord


class ProductCatalogDialog(QDialog):
    """Non-modal window to manage Vendor/ProductCode/Revision entries in SQLite."""

    apply_identity_requested = Signal(object)  # Emits ProductRecord -> MainWindow
    open_eds_requested = Signal(str)           # Emits file path -> MainWindow
    capture_current_requested = Signal()       # Requests MainWindow to populate form from active EDS
    db_changed = Signal(str)


    def __init__(self, catalog: ProductCatalog, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self._selected_id: int | None = None

        self.setWindowTitle("Product & Revision Catalog (SQLite)")
        self.setWindowModality(Qt.NonModal)
        self.resize(840, 540)

        self._build_ui()
        self._refresh_table()

    def _build_ui(self):
        root = QVBoxLayout(self)

        # Top Bar: Active DB path + Switch DB
        top_bar = QHBoxLayout()
        self.lbl_db = QLabel(f"Database: {self.catalog.db_path}")
        self.lbl_db.setStyleSheet("color: #666; font-size: 11px;")
        btn_db = QPushButton("Switch DB...")
        btn_db.clicked.connect(self._on_switch_db)
        top_bar.addWidget(self.lbl_db)
        top_bar.addStretch()
        top_bar.addWidget(btn_db)
        root.addLayout(top_bar)

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Filter catalog by product name, vendor, or notes...")
        self.txt_search.textChanged.connect(self._refresh_table)
        root.addWidget(self.txt_search)

        # Table of Registered Products
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Product Code", "Revision", "Product Name", "Vendor Name", "Linked EDS", "Updated"
        ])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(True)
        self.table.setColumnWidth(0, 110)  # Product Code
        self.table.setColumnWidth(1, 100)  # Revision
        self.table.setColumnWidth(2, 200)  # Product Name
        self.table.setColumnWidth(3, 150)  # Vendor Name
        self.table.setColumnWidth(4, 280)  # Linked EDS

        self.table.itemSelectionChanged.connect(self._on_row_selected)
        self.table.doubleClicked.connect(self._on_apply_to_eds)
        root.addWidget(self.table, stretch=2)


        # Editor Form for Selected / New Entry
        edit_box = QGroupBox("Product Entry Details")
        form = QFormLayout(edit_box)

        self.txt_vendor_name = QLineEdit("Open Hardware")
        self.txt_vendor_id = QLineEdit("0x00000000")
        self.txt_product_name = QLineEdit()

        code_row = QHBoxLayout()
        self.txt_product_code = QLineEdit(f"0x{self.catalog.next_product_code():08X}")
        btn_next_code = QPushButton("Auto Next ID")
        btn_next_code.clicked.connect(self._on_auto_next_code)
        code_row.addWidget(self.txt_product_code)
        code_row.addWidget(btn_next_code)

        self.txt_revision = QLineEdit("0x00010000")

        eds_row = QHBoxLayout()
        self.txt_eds_path = QLineEdit()
        btn_browse_eds = QPushButton("Browse...")
        btn_browse_eds.clicked.connect(self._on_browse_eds)
        eds_row.addWidget(self.txt_eds_path)
        eds_row.addWidget(btn_browse_eds)

        self.txt_notes = QLineEdit()

        form.addRow("Vendor Name:", self.txt_vendor_name)
        form.addRow("Vendor ID (0x1018:01):", self.txt_vendor_id)
        form.addRow("Product Name:", self.txt_product_name)
        form.addRow("Product Code (0x1018:02):", code_row)
        form.addRow("Revision (0x1018:03):", self.txt_revision)
        form.addRow("Linked .eds File:", eds_row)
        form.addRow("Notes:", self.txt_notes)
        root.addWidget(edit_box)

        # Action Buttons
        btn_bar = QHBoxLayout()
        btn_new = QPushButton("New Entry")
        btn_new.clicked.connect(self._on_clear_form)

        btn_capture = QPushButton("Import from Active EDS")
        btn_capture.clicked.connect(self.capture_current_requested.emit)
        
        btn_import_files = QPushButton("Import EDS Files...")
        btn_import_files.clicked.connect(self._on_import_eds_files)
        btn_bar.addWidget(btn_import_files)

        btn_save = QPushButton("Save to Catalog")
        btn_save.clicked.connect(self._on_save_record)

        btn_delete = QPushButton("Delete")
        btn_delete.clicked.connect(self._on_delete_record)

        btn_apply = QPushButton("Apply Identity to Active EDS")
        btn_apply.setStyleSheet("font-weight: bold;")
        btn_apply.clicked.connect(self._on_apply_to_eds)

        btn_open_eds = QPushButton("Open Linked EDS")
        btn_open_eds.clicked.connect(self._on_open_linked_eds)

        btn_bar.addWidget(btn_new)
        btn_bar.addWidget(btn_capture)
        btn_bar.addWidget(btn_save)
        btn_bar.addWidget(btn_delete)
        btn_bar.addStretch()
        btn_bar.addWidget(btn_apply)
        btn_bar.addWidget(btn_open_eds)
        root.addLayout(btn_bar)

    def load_from_document(
        self, vendor_name: str, vendor_id: str, product_name: str,
        product_code: str, revision: str, eds_path: str = ""
    ):
        """Populate the editor form from MainWindow's currently open EdsDocument."""
        self._selected_id = None
        self.txt_vendor_name.setText(vendor_name)
        self.txt_vendor_id.setText(vendor_id)
        self.txt_product_name.setText(product_name)
        self.txt_product_code.setText(product_code)
        self.txt_revision.setText(revision)
        self.txt_eds_path.setText(eds_path)

    def _refresh_table(self):
        records = self.catalog.list_products(self.txt_search.text())
        self.table.setRowCount(len(records))
        for row_idx, rec in enumerate(records):
            item_code = QTableWidgetItem(f"0x{rec.product_code:08X}")
            item_code.setData(Qt.UserRole, rec)
            self.table.setItem(row_idx, 0, item_code)
            self.table.setItem(row_idx, 1, QTableWidgetItem(f"0x{rec.revision_number:08X}"))
            self.table.setItem(row_idx, 2, QTableWidgetItem(rec.product_name))
            self.table.setItem(row_idx, 3, QTableWidgetItem(rec.vendor_name))
            self.table.setItem(row_idx, 4, QTableWidgetItem(rec.eds_path))
            self.table.setItem(row_idx, 5, QTableWidgetItem(rec.updated_at))

    def _on_row_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        rec: ProductRecord = self.table.item(row, 0).data(Qt.UserRole)
        self._selected_id = rec.id
        self.txt_vendor_name.setText(rec.vendor_name)
        self.txt_vendor_id.setText(f"0x{rec.vendor_id:08X}")
        self.txt_product_name.setText(rec.product_name)
        self.txt_product_code.setText(f"0x{rec.product_code:08X}")
        self.txt_revision.setText(f"0x{rec.revision_number:08X}")
        self.txt_eds_path.setText(rec.eds_path)
        self.txt_notes.setText(rec.notes)

    def _on_clear_form(self):
        self._selected_id = None
        self.table.clearSelection()
        self.txt_product_name.clear()
        self.txt_eds_path.clear()
        self.txt_notes.clear()
        self._on_auto_next_code()

    def _on_auto_next_code(self):
        try:
            vid = int(self.txt_vendor_id.text().strip(), 0)
        except ValueError:
            vid = 0
        nxt = self.catalog.next_product_code(vid)
        self.txt_product_code.setText(f"0x{nxt:08X}")

    def _on_browse_eds(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Linked EDS", "", "CANopen EDS (*.eds *.dcf)"
        )
        if path:
            self.txt_eds_path.setText(path)

    def _on_save_record(self):
        name = self.txt_product_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Name", "Please enter a Product Name.")
            return
        try:
            vid = int(self.txt_vendor_id.text().strip(), 0)
            pcode = int(self.txt_product_code.text().strip(), 0)
            rev = int(self.txt_revision.text().strip(), 0)
        except ValueError:
            QMessageBox.warning(
                self, "Invalid Hex",
                "Vendor ID, Product Code, and Revision must be valid hex/integers (e.g. 0x00000001)."
            )
            return

        rec = ProductRecord(
            id=self._selected_id,
            vendor_name=self.txt_vendor_name.text().strip() or "Open Hardware",
            vendor_id=vid,
            product_name=name,
            product_code=pcode,
            revision_number=rev,
            eds_path=self.txt_eds_path.text().strip(),
            notes=self.txt_notes.text().strip(),
        )
        self._selected_id = self.catalog.upsert_product(rec)
        self._refresh_table()

    def _on_delete_record(self):
        if self._selected_id is None:
            return
        self.catalog.delete_product(self._selected_id)
        self._on_clear_form()
        self._refresh_table()

    def _on_apply_to_eds(self):
        row = self.table.currentRow()
        if row < 0:
            return
        rec: ProductRecord = self.table.item(row, 0).data(Qt.UserRole)
        self.apply_identity_requested.emit(rec)

    def _on_open_linked_eds(self):
        path = self.txt_eds_path.text().strip()
        if not path or not Path(path).exists():
            QMessageBox.information(
                self, "No File", "No valid .eds file path is linked to this product entry."
            )
            return
        self.open_eds_requested.emit(path)

    def _on_switch_db(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Select or Create SQLite Catalog DB",
            str(self.catalog.db_path), "SQLite Database (*.db *.sqlite)"
        )
        if path:
            self.catalog = ProductCatalog(path)
            self.lbl_db.setText(f"Database: {self.catalog.db_path}")
            self._on_clear_form()
            self._refresh_table()
            self.db_changed.emit(str(self.catalog.db_path))

    def _on_import_eds_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select EDS / DCF Files to Import into Catalog",
            "",
            "CANopen EDS/DCF (*.eds *.dcf);;All Files (*)",
        )
        if not paths:
            return

        imported = 0
        errors = []
        for p in paths:
            try:
                self.catalog.import_eds_file(p)
                imported += 1
            except Exception as exc:
                errors.append(f"{Path(p).name}: {exc}")

        self._refresh_table()
        if errors:
            QMessageBox.warning(
                self,
                "Import Completed with Warnings",
                f"Imported {imported} file(s).\n\nErrors:\n" + "\n".join(errors),
            )
        else:
            QMessageBox.information(
                self,
                "Import Successful",
                f"Imported {imported} EDS/DCF file(s) into the product catalog.",
            )
