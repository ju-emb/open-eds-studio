'''
Created on Dec 15, 2026

@author: jgnoss
'''
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Tuple, Optional
from eds_studio.core.eds_model import EdsDocument

@dataclass
class TemplateParam:
    key: str                          # Passed into build(**params)
    label: str                        # Human-readable label in Wizard UI
    kind: str                         # "int", "bool", or "choice"
    default: Any
    min_val: int = 0
    max_val: int = 65535
    suffix: str = ""
    choices: List[Tuple[str, Any]] = field(default_factory=list)

class DeviceTemplatePlugin(ABC):
    """Base contract for any built-in or external CANopen device template."""

    @property
    @abstractmethod
    def plugin_id(self) -> str: ...

    @property
    @abstractmethod
    def title(self) -> str: ...

    @property
    def default_product_name(self) -> str:
        return "CANopen Device"

    @property
    def default_product_code(self) -> str:
        return "0x00000001"

    def parameters(self) -> List[TemplateParam]:
        return []

    @abstractmethod
    def build(self, product_name: str, heartbeat_ms: int, **kwargs: Any) -> EdsDocument: ...

@dataclass
class ExportResult:
    success: bool
    message: str
    generated_files: List[Path] = field(default_factory=list)

class ExporterPlugin(ABC):
    """Base contract for target CANopen stack exporters (Lely, CANopenNode, etc.)."""

    @property
    @abstractmethod
    def plugin_id(self) -> str: ...

    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def file_filter(self) -> str: ...

    def default_filename(self, stem: str) -> str:
        return f"{stem}_out"

    def is_available(self, tool_overrides: dict | None = None) -> bool:
        return True

    def unavailable_reason(self) -> str:
        return ""

    @abstractmethod
    def export(
        self,
        doc: EdsDocument,
        output_path: Path,
        tool_overrides: dict | None = None,
        **options: Any,
    ) -> ExportResult: ...
    
    
class FunctionalBlockPlugin(ABC):
    """Contract for draggable hardware/software blocks in the Visual Device Builder."""

    @property
    @abstractmethod
    def plugin_id(self) -> str: ...

    @property
    @abstractmethod
    def title(self) -> str: ...

    @property
    def icon_badge(self) -> str:
        return "[BLK]"

    @property
    def description(self) -> str:
        return ""

    @property
    def singleton(self) -> bool:
        return False

    @property
    def sort_order(self) -> int:
        return 50
    
    @property
    def icon_svg_path(self) -> Optional[str]:
        """Optional path to a custom .svg icon for this block plugin."""
        return None

    def parameters(self) -> List[TemplateParam]:
        return []

    def summary(self, config: dict[str, Any]) -> str:
        return "Enabled"

    @abstractmethod
    def apply_to_document(
        self,
        doc: EdsDocument,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> None:
        """
        Inject this block's CANopen objects & PDO mappings into `doc`.
        `context` carries shared state across blocks on the board:
          - 'has_402': bool (True if a CiA 402 motion axis is present)
          - 'next_mfg_index': int (starts at 0x2000; increment when claiming 0x2000+ objects)
          - 'product_name': str
          - 'heartbeat_ms': int
        """
 
