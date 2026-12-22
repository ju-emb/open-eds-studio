
# Open EDS Studio

> **Status: `v0.2.0-alpha`** — Functional alpha release. Bug reports, hardware profiles, and stack exporter plugins are warmly welcomed!
It is considered Work in Progress, under active development and field testing. Interfaces, templates, and documentation may continue to evolve.

**Open EDS Studio** is an open-source, cross-platform (Linux, macOS, Windows) desktop workbench for creating, validating, and assembling **CANopen Electronic Data Sheets (`.eds`)**, **Device Configuration Files (`.dcf`)**, and multi-node **CANopen bus topologies**.

Designed for embedded engineers working with open-source CANopen stacks (such as **Lely CANopen** and **CANopenNode**), Open EDS Studio replaces manual hex editing of CiA 306 INI files with visual builders, automated validation, and a plugin-extensible architecture.

---

## Visual Tour

### Guided Onboarding & Hardware Workflows
Start from a newcomer-friendly welcome hub with quick access to visual chip synthesis, CiA device templates, and recent `.eds` projects.

![Welcome Hub](docs/images/welcome.png)

### EDA Symbol & Object Dictionary Architect
Drag and drop CiA 301 / 401 / 402 / 404 registers onto an interactive chip package to synthesize a compliant Object Dictionary and initial PDO mappings automatically.

![Symbol & OD Architect](docs/images/symbol_architect.png)

### 64-Bit CANopen PDO Frame Mapper
Inspect and pack TPDO and RPDO payloads across a visual 8-byte CAN frame diagram with live bit-offset and overrun validation.

![PDO Frame Map](docs/images/pdo_frame_map.png)

### Multi-Node CAD Bus Schematic & `dcfgen` Integration
Wire multiple slave `.eds` nodes together on a visual CAN bus schematic, link TPDOs to RPDOs, and export a ready-to-build `master.yml` for Lely's `dcfgen` toolchain.

![Multi-Node Bus Schematic](docs/images/bus_schematic.png)


## Key Features

1. **Welcome Launcher & Visual-First Workflow:**
   - Starts with a clean, approachable quick-start screen and organizes tabs from visual CAD modeling down to raw hex inspection.
2. **EDA-Style Symbol & OD Architect (DB-Backed):**
   - Build custom CANopen devices visually by dragging standard CiA 301, 401, 402, and 404 objects from a normalized SQLite specification catalog onto a schematic chip package with automatic CiA guardrails.
3. **Visual Drag-and-Drop Device Builder:**
   - Snap functional hardware blocks (*Digital Inputs/Outputs*, *16-Bit Analog I/O*, *CiA 402 Servo Axis*, *EEPROM Save/Restore*, *Custom `0x2000+` Parameters*) onto a virtual device board to synthesize a complete, validated `.eds` automatically.
4. **Visual Bus Schematic (CAD) & Peer-to-Peer PDO Router:**
   - Place devices from your catalog onto an infinite zoomable grid, route orthogonal **Sender TPDO → Receiver RPDO** schematic wires between pins, save `.canproj` topologies, and generate `master.yml` / `master.dcf` in one click.
5. **Color-Coded 8-Byte CAN Frame Register Map (`RPDO1..4` & `TPDO1..4`):**
   - Pack multi-variable application objects into 64-bit Classic CAN frames with a live datasheet-style Byte 0–7 register diagram and automatic `0xIIIISSLL` hex encoding.
6. **Device & File Metadata Synchronizer:**
   - Edits `[FileInfo]`, `[DeviceInfo]`, supported CAN bitrates, and keeps Object `0x1018` (*Identity Object*) synchronized automatically.
7. **Object Dictionary Inspector & Editor (Expert):**
   - Full support for `VAR`, `ARRAY`, and `RECORD` objects (`0x1000`–`0x9FFF`), subindices, access types (`ro`, `rw`, `rww`, `const`), and CiA 301 data types.
8. **SQLite Product & Revision Catalog + Zero-Core-Edit Plugin System:**
   - Track Vendor IDs, Product Codes, Revisions, and `.eds` paths locally in SQLite, and extend templates, builder blocks, custom `.svg` icons, and stack exporters via single-file `.py` plugins.


---

## Quickstart

### Prerequisites
- Python **3.10+**
- Optional: [Lely CANopen](https://lely.com) (`dcf2c` and `dcfgen` CLI tools) for C static device export and `master.dcf` generation.

### Install & Run
```bash
git clone https://github.com/ju-emb/open-eds-studio.git
cd open-eds-studio
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# Launch (defaults to 'prod' profile)
open-eds-studio
# Or specify environment profile: dev | prod | test
open-eds-studio dev
```

### Run Automated Tests
```bash
pip install pytest
PYTHONPATH=src pytest -v
```

---

## Plugin Architecture

Open EDS Studio auto-discovers plugins from both its built-in packages and your OS-native user config directory:
- **Linux:** `~/.config/open-eds-studio/plugins/`
- **macOS:** `~/Library/Application Support/open-eds-studio/plugins/`
- **Windows:** `%LOCALAPPDATA%\open-eds-studio\plugins\`

See **[PLUGINS.md](PLUGINS.md)** for a complete guide and working example.

---

## License

Released under the **MIT License** — see [LICENSE](LICENSE) for details.

## Companion Firmware Starter (STM32 HAL_FDCAN)

Looking to run your generated `*_sdev.c` Object Dictionaries on bare-metal STM32 microcontrollers?

- **[lely-stm32-fdcan-starter](https://github.com/ju-emb/lely-stm32-fdcan-starter.git)** — Ready-to-import STM32CubeIDE workspace template integrating upstream `lely-core` via a portable `HAL_FDCAN` driver bridge (compatible with STM32G0B1, STM32G4, STM32H5, STM32H7, and STM32U5).


## Acknowledgments

* **[Lely CANopen](https://lely.com):** Built around Lely's open-source CANopen stack, `dcf2c`, and `dcfgen` toolchain.
* **AI-Assisted Development:** Architected, tested on physical STM32 CANopen hardware, and maintained by the project author, with code generation and refactoring assistance from Google's AI assistant.
