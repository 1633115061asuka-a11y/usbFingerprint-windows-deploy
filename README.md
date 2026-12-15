# USB Fingerprint Access System

A desktop fingerprint access-control application written in Python. It combines a Tkinter GUI, a vendor USB fingerprint SDK, MySQL persistence and a local template cache to support fingerprint enrolment, identification and employee mapping.

**Author:** Luna — personal project.

## Features

- **Fingerprint enrolment** — capture a fingerprint, assign it an ID and store the template.
- **Identification** — verify a fingerprint against the local template cache or the device buffer and resolve it to an employee record.
- **Employee mapping** — link fingerprint IDs to employee IDs and names in a local JSON file, with automatic backup.
- **MySQL persistence** — store card number, fingerprint ID and feature data in `sys_st_fingerprint`.
- **Local file cache** — mirror fingerprint feature files under `fp/` for fast reload and offline recovery.
- **GUI** — Tkinter interface with employee table, enrolment controls, device connection/status and an event log.
- **Background service mode** — `serviceMode/fingerprint_service.py` provides a headless verification service with callbacks.
- **Multi-language UI** — English, Simplified Chinese and Vietnamese resources under `locales/`.
- **Cross-platform helpers** — Windows/Linux platform detection, SDK library selection, process helpers and safe UI messaging across threads.

## Architecture

| Module | Responsibility |
|---|---|
| `mainFP.py` | Application entry point; starts logging, signal handling and the GUI |
| `gui.py` | Tkinter UI; runs device/task operations without blocking the UI |
| `device.py` | Enrolment/identification operations against the vendor SDK; local template cache |
| `database.py` | MySQL connection management and fingerprint CRUD |
| `config_manager.py` | Fingerprint-to-employee mapping, ID allocation and config backup |
| `task_manager.py` | Priority queue and worker threads for background tasks |
| `text_queue.py` | Message queue for thread-safe UI updates |
| `timer_manager.py` | Named timers used for device/UI housekeeping |
| `language_manager.py` | Locale loading, translation lookup and runtime language switching |
| `platform_utils.py` | Windows/Linux detection, SDK library paths, file locks, temporary paths |
| `fpsdk/` | Python wrapper around the vendor fingerprint SDK (ctypes) |
| `serviceMode/` | Headless verification service, with a sample consumer |

## Project layout

```
usbFingerprint-windows-deploy/
├── mainFP.py                # GUI application entry point
├── gui.py                   # Tkinter interface
├── device.py                # fingerprint device operations
├── database.py              # MySQL persistence
├── config_manager.py        # employee/fingerprint mapping JSON
├── task_manager.py          # background task queue
├── timer_manager.py         # named timers
├── text_queue.py            # thread-safe UI messages
├── language_manager.py      # runtime i18n
├── platform_utils.py        # cross-platform helpers
├── fpsdk/                   # vendor SDK wrapper (Python source only)
├── locales/                 # en / zh / vi translation resources
├── serviceMode/             # headless fingerprint verification service
├── sql/create_st_fingerprint_simple.sql
└── requirements.txt
```

## Setup

1. **Install the fingerprint driver and SDK.** This repository does not distribute the vendor's binaries, Windows driver installer or fingerprint data. Install them from the device supplier and place the shared libraries where `fpsdk/` expects them (`fpsdk/lib/<platform>/`).
2. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```
3. **Create the database table** with `sql/create_st_fingerprint_simple.sql` (MySQL 5.7+/8).
4. **Set the database connection** (the source reads these environment variables; defaults are local placeholders):
   ```
   FP_DB_HOST=127.0.0.1
   FP_DB_PORT=3306
   FP_DB_USER=root
   FP_DB_PASSWORD=
   FP_DB_NAME=sharptoolsdb
   ```
5. **Run the application**
   ```bash
   python mainFP.py
   ```
   On first run the application creates a default `fingerprint.json` mapping file and a local `fp/` directory.

For headless verification, see `serviceMode/sampleUse.py` as an example consumer of the service.

## Engineering highlights

- Split the application into a UI layer, device layer, persistence layer and several small singleton services, with clear responsibilities.
- Uses a priority task queue and worker threads so long-running device/DB operations do not freeze the Tkinter event loop.
- Thread-safe UI updates through a message queue, with logging to rotating files.
- Writes the employee mapping atomically with backup, and keeps a local copy of fingerprint templates for fast identification.
- Runtime language switching with observer notification, verified with English, Chinese and Vietnamese resource files.
- Supports both Windows and Linux through platform helpers and per-platform SDK library discovery.

## Known limitations

- Requires a supported fingerprint reader and the vendor's proprietary SDK libraries; neither the hardware nor the binaries are included.
- The desktop app is single-machine; there is no HTTP API or multi-user server.
- The GUI uses Tkinter and is intended for Windows desktop deployment; Linux support exists in the code but is less exercised.
- The repository contains no sample fingerprint templates or real employee records.

## Repository contents

This is a source-code repository. Compiled `.pyc` files, the vendor driver installer, proprietary SDK libraries, fingerprint templates, logs and local configuration files are excluded.
