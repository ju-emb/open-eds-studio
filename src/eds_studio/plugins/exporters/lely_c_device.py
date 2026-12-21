'''
Created on Dec 15, 2026

@author: jgnoss
'''

from __future__ import annotations
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any
from eds_studio.core.eds_model import EdsDocument
from eds_studio.plugins.contracts import ExporterPlugin, ExportResult

def _sanitize_c_identifier(raw: str) -> str:
    """Converts a filename or product string into a valid C identifier."""
    cleaned = re.sub(r"[^0-9A-Za-z_]", "_", raw.strip())
    if not cleaned:
        return "canopen_sdev"
    if cleaned[0].isdigit():
        return f"dev_{cleaned}"
    return cleaned

class LelyCDeviceExporter(ExporterPlugin):
    """Exports a static C Object Dictionary via Lely's dcf2c CLI tool."""

    @property
    def plugin_id(self) -> str:
        return "lely_c_static_device"

    @property
    def name(self) -> str:
        return "Lely CANopen C Static Device (dcf2c)"

    @property
    def file_filter(self) -> str:
        return "C Source File (*.c)"

    def default_filename(self, stem: str) -> str:
        return f"{stem}_sdev.c"

    def _find_dcf2c(self, tool_overrides: dict | None = None) -> str | None:
        custom = (tool_overrides or {}).get("dcf2c_path", "").strip()
        if custom and Path(custom).is_file():
            return custom
        return shutil.which("dcf2c")

    def is_available(self, tool_overrides: dict | None = None) -> bool:
        return self._find_dcf2c(tool_overrides) is not None

    def unavailable_reason(self) -> str:
        return "Lely 'dcf2c' CLI not found on PATH (configure in config.yaml -> tools.dcf2c_path)."

    def export(
        self,
        doc: EdsDocument,
        output_path: Path,
        tool_overrides: dict | None = None,
        **options: Any,
    ) -> ExportResult:
        dcf2c_bin = self._find_dcf2c(tool_overrides)
        if not dcf2c_bin:
            return ExportResult(False, self.unavailable_reason())

        raw_symbol = options.get("symbol_name") or output_path.stem
        symbol_name = _sanitize_c_identifier(str(raw_symbol))

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_eds = Path(tmpdir) / f"{output_path.stem}.eds"
            doc.save(tmp_eds)

            cmd = [dcf2c_bin, str(tmp_eds), symbol_name, "-o", str(output_path)]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                err = proc.stderr.strip() or proc.stdout.strip() or "Unknown dcf2c error"
                return ExportResult(False, f"dcf2c failed:\n{err}")

        return ExportResult(
            True,
            f"Generated Lely C device '{symbol_name}' at:\n{output_path}",
            [output_path],
        )

