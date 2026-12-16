# 2. Recommended CANopen Project Layout & Workflow

Keeping your `.eds` device descriptions in a shared top-level folder allows both your **embedded firmware** (`dcf2c`) and your **CANopen master** (`dcfgen`) to reference the exact same single source of truth:

```text
my-canopen-project/
├── devices/                     # Single source of truth for all CANopen nodes
│   ├── io_4in_4out.eds          # Created with Open EDS Studio
│   └── servo_drive.eds
├── firmware/                    # Bare-metal microcontroller projects (e.g. STM32)
│   └── io_node/
│       └── Core/Src/
│           └── io_4in_4out_sdev.c   # Generated via Tools -> Export C Device (dcf2c)
└── master/                      # CANopen Master configuration & HMI
    ├── master.yml               # Generated via Tab 4 (Bus Configurator)
    └── master.dcf               # Compiled via dcfgen -r master.yml
```

## End-to-End Engineering Workflow

1. **Create Your Slave Device (Tab 5 or `Ctrl+N` Wizard):**
   - Use **5. Visual Device Builder** to drag functional blocks (*Digital I/O*, *Analog I/O*, *CiA 402 Motion Axis*, *EEPROM Save/Restore*, *Custom `0x2000+` Parameters*) onto a virtual board, or start from a template via **File → New Device Wizard (`Ctrl+N`)**.
2. **Refine Objects, PDOs & Identity (Tabs 1–3):**
   - Inspect or customize individual objects in **1. Object Dictionary**.
   - Pack multi-variable 64-bit CAN frames in **2. Visual PDO Mapping (64-Bit)**.
   - Set Vendor ID, Product Code, Revision, and supported bitrates in **3. Device & File Info** (automatically synchronized with Object `0x1018`).
   - Save the `.eds` into `devices/` and register it in the **Product Catalog (`Ctrl+P`)**.
3. **Export Firmware Object Dictionary (`Tools → Export`):**
   - Export `*_sdev.c` via `dcf2c` directly into your microcontroller firmware project and flash the target board.
4. **Assemble Network & Peer-to-Peer Links (Tab 4):**
   - Open **4. Bus Configurator (`master.yml`)**, add your registered slave nodes from the catalog, assign their Node-IDs, wire any direct **Sender TPDO → Receiver RPDO** peer-to-peer links, and click **Generate `master.dcf` (`dcfgen`)** into `master/`.
