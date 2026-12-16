# 1. Lely & Python Environment Setup

Open EDS Studio runs standalone on Linux, macOS, and Windows using **Python 3.10+**, **PySide6**, and **PyYAML**. To export C Object Dictionaries (`dcf2c`) or generate Master DCF files (`dcfgen`), install the Lely CANopen tools into your Python virtual environment (or configure their paths in `config.yaml`).

## Step 1: Build & Install Lely CANopen Tools
Follow the official Lely CANopen installation guide to build `lely-core` and its Python `dcf-tools` (`dcf2c`, `dcfgen`):
* Official guide: https://lely.com

When configuring `lely-core`, pass your virtual environment's `PYTHON` binary so `dcf2c` and `dcfgen` install directly into your environment:
```bash
python3 -m venv ~/canopen-venv
source ~/canopen-venv/bin/activate

# Inside your lely-core build directory:
../configure PYTHON=\$(which python3)
make -j\$(nproc)
sudo make install
```

## Step 2: Verify Lely CLI Tools
Confirm that both generators are available on your `PATH`:
```bash
which dcf2c dcfgen
dcf2c --version
dcfgen --version
```

## Step 3: Install & Launch Open EDS Studio
```bash
pip install -e .
open-eds-studio
```

### Launching from an IDE or AppImage (`config.yaml`)
On first launch, Open EDS Studio generates a cross-platform `config.yaml` with `dev`, `prod`, and `test` profiles:
* **Linux:** `~/.config/open-eds-studio/config.yaml`
* **macOS:** `~/Library/Application Support/open-eds-studio/config.yaml`
* **Windows:** `%LOCALAPPDATA%\open-eds-studio\config.yaml`

If `dcf2c` and `dcfgen` are not on your global `PATH` (for example, when launching from an IDE), set their explicit paths in `config.yaml` (using spaces, not tabs):
```yaml
tools:
  dcf2c_path: /path/to/canopen-venv/bin/dcf2c
  dcfgen_path: /path/to/canopen-venv/bin/dcfgen
```
