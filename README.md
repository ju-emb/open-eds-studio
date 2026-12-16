
# Open EDS Studio

> **Status: `v0.1.0-alpha`** — Functional alpha release. Bug reports, hardware profiles, and stack exporter plugins are warmly welcomed!

**Open EDS Studio** is an open-source, cross-platform (Linux, macOS, Windows) desktop workbench for creating, validating, and assembling **CANopen Electronic Data Sheets (`.eds`)**, **Device Configuration Files (`.dcf`)**, and multi-node **CANopen bus topologies**.

Designed for embedded engineers working with open-source CANopen stacks (such as **Lely CANopen** and **CANopenNode**), Open EDS Studio replaces manual hex editing of CiA 306 INI files with visual builders, automated validation, and a plugin-extensible architecture.

---

## Key Features

1. **Object Dictionary Inspector & Editor:**
   - Full support for `VAR`, `ARRAY`, and `RECORD` objects (`0x1000`–`0x9FFF`), subindices, access types (`ro`, `rw`, `rww`, `const`), and CiA 301 data types.
2. **Visual 64-Bit PDO Mapping (`RPDO1..4` & `TPDO1..4`):**
   - Pack multi-variable application objects into 8-byte (64-bit) Classic CAN frames with a live bit-usage meter and automatic `0xIIIISSLL` hex encoding.
3. **Device & File Metadata Synchronizer:**
   - Edits `[FileInfo]`, `[DeviceInfo]`, supported CAN bitrates, and keeps Object `0x1018` (*Identity Object*) synchronized automatically.
4. **Bus Configurator & Peer-to-Peer PDO Router (`master.yml` / `dcfgen`):**
   - Assemble multi-node CANopen networks from your product catalog, wire **Sender TPDO → Receiver RPDO** peer-to-peer links visually, export `master.yml`, and invoke Lely's `dcfgen` directly from the UI.
5. **Visual Drag-and-Drop Device Builder:**
   - Drag functional hardware blocks (*Digital Inputs/Outputs*, *16-Bit Analog I/O*, *CiA 402 Servo Axis*, *EEPROM Save/Restore*, *Custom `0x2000+` Parameters*) onto a virtual device board to synthesize a complete, validated `.eds` automatically.
6. **SQLite Product & Revision Catalog:**
   - Track Vendor IDs, Product Codes, Revisions, and `.eds` paths locally in SQLite (with customizable table/view support for ERP/PLM integration).
7. **Zero-Core-Edit Plugin System:**
   - Extend device templates, visual builder blocks, and target stack exporters by dropping a single `.py` file into your user plugin folder.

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


## Acknowledgments

* **[Lely CANopen](https://lely.com):** Built around Lely's open-source CANopen stack, `dcf2c`, and `dcfgen` toolchain.
* **AI-Assisted Development:** Architected, tested on physical STM32 CANopen hardware, and maintained by the project author, with code generation and refactoring assistance from Google's AI assistant.
ju-emb