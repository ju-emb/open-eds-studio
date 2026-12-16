# Writing Plugins for Open EDS Studio

Open EDS Studio supports three plugin types, discovered automatically at startup with **zero edits to core application files**:

| Plugin Type | Base Contract (`eds_studio.plugins.contracts`) | Built-In Location | User Plugin Folder |
| :--- | :--- | :--- | :--- |
| **Device Templates** | `DeviceTemplatePlugin` | `src/eds_studio/plugins/templates/` | `<config>/plugins/templates/` |
| **Visual Builder Blocks** | `FunctionalBlockPlugin` | `src/eds_studio/plugins/blocks/` | `<config>/plugins/blocks/` |
| **Stack Exporters** | `ExporterPlugin` | `src/eds_studio/plugins/exporters/` | `<config>/plugins/exporters/` |

*(Where `<config>` is `~/.config/open-eds-studio` on Linux, `~/Library/Application Support/open-eds-studio` on macOS, and `%LOCALAPPDATA%\open-eds-studio` on Windows).*

---

## Example 1: Adding a Visual Device Builder Block (`FunctionalBlockPlugin`)

Drop a `.py` file into `<config>/plugins/blocks/` (or `src/eds_studio/plugins/blocks/` for a Pull Request):

```python
from typing import Any, List
from eds_studio.core.eds_model import CanObject, EdsDocument, SubObject
from eds_studio.plugins.contracts import FunctionalBlockPlugin, TemplateParam

class TemperatureSensorBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "cia404_temp_sensor"

    @property
    def title(self) -> str:
        return "Temperature Sensor (PT100)"

    @property
    def icon_badge(self) -> str:
        return "[TMP]"

    @property
    def description(self) -> str:
        return "Adds 16-bit temperature channels at 0x6401."

    def parameters(self) -> List[TemplateParam]:
        # The UI renders native Qt inputs automatically from TemplateParam!
        return [
            TemplateParam("channels", "Sensor Channels (1..4):", "int", 2, 1, 4),
        ]

    def apply_to_document(
        self, doc: EdsDocument, config: dict[str, Any], context: dict[str, Any]
    ) -> None:
        ch = int(config.get("channels", 2))
        subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(ch))}
        for i in range(1, ch + 1):
            subs[i] = SubObject(i, f"Temperature Channel {i}", 0x0003, "ro", "0", True)
        doc.add_object(CanObject(0x6401, "Read Analog Input 16-Bit", 0x08, subindices=subs))
```

Click **Reload Block Plugins** in Tab 5 (`5. Visual Device Builder`)—your block appears immediately in the draggable palette.

---

## Example 2: Adding a Target Stack Exporter (`ExporterPlugin`)

To export `.eds` files to another CANopen stack (such as **CANopenNode `OD.h` / `OD.c`**), implement `ExporterPlugin` in `<config>/plugins/exporters/`:

```python
from pathlib import Path
from typing import Any
from eds_studio.core.eds_model import EdsDocument
from eds_studio.plugins.contracts import ExporterPlugin, ExportResult

class MyStackExporter(ExporterPlugin):
    @property
    def plugin_id(self) -> str:
        return "my_stack_exporter"

    @property
    def name(self) -> str:
        return "My CANopen Stack C Source"

    @property
    def file_filter(self) -> str:
        return "C Source File (*.c)"

    def default_filename(self, stem: str) -> str:
        return f"{stem}_od.c"

    def export(
        self,
        doc: EdsDocument,
        output_path: Path,
        tool_overrides: dict | None = None,
        **options: Any,
    ) -> ExportResult:
        # Read doc.device_info and doc.objects, write output_path, and return ExportResult
        output_path.write_text(f"// Generated for {doc.device_info.product_name}\n", encoding="utf-8")
        return ExportResult(True, f"Exported to {output_path}", [output_path])
```

It will automatically appear under **Tools → Export: My CANopen Stack C Source...** on the next startup.
