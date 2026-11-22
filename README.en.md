# Auto Archive Manager

Auto Archive Manager walks configured log directories and processes files through an ordered module pipeline. It provides task management, recurring schedules, run logs, and encrypted LAN telemetry sharing.

## Architecture

```text
src/main.py
├── GUI mode
│   └── MainWindow
│       └── TaskController                 # GUI signals and use-case facade
│           ├── TaskScheduler / TaskLifecycleCoordinator
│           ├── TaskMaintenanceManager / TaskStore / TaskGroupManager
│           ├── TaskRunReporter / TaskTemplateManager
│           └── TaskRunner                 # Background task execution
├── Command-line mode
│   └── TaskStore → LogArchiveManager
│       ├── ArchiveFileTraversal           # Directory traversal and empty-folder cleanup
│       ├── ArchiveDirectoryLock           # Processing lock
│       ├── ModuleDependencyResolver       # Module dependency checks
│       └── ArchiveFolderExecutor          # Per-folder module execution
└── ModuleRegistry / ModuleContext         # Module discovery and runtime context

src/
├── controllers/       # Task lifecycle, persistence, scheduling, and GUI coordination
├── core/              # Archive runtime, module API, and execution components
│   └── core_Modules/  # Built-in modules
├── gui/               # Main window, navigation, pages, dialogs, and widgets
├── models/            # Task, group, settings, folder, and statistics models
├── resources/
│   ├── configs/       # Global settings, machine templates, tasks, and module settings
│   ├── Modules/       # Installed extension modules
│   ├── icons/
│   └── locales/
├── utils/             # Paths, logging, translation, and shared utilities
└── network/           # Encrypted LAN telemetry sharing

tests/                 # Non-GUI unit tests
tests/gui_integration/ # Qt integration tests
tools/                 # Test runners, packaging/translation tools, GUI demos
```

In GUI mode, `TaskController` coordinates task components and `TaskRunner` executes work in the background. Command-line mode loads a saved task and runs `LogArchiveManager` directly. The archive manager delegates traversal, locking, dependency checks, and per-folder execution to focused components.

## Install and run

Create a virtual environment and install the project dependencies. Windows PowerShell example:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Start the GUI from the repository root:

```powershell
python src\main.py
```

Run a saved task in command-line mode:

```powershell
python src\main.py --help
python src\main.py --name "Task name"
```

The task name must match a task saved in the GUI. Command-line mode does not open the main window.

## Configuration and resources

In development, resources are read from `src/resources/`. In packaged builds, the resource resolver checks `resources/`, `_internal/resources/`, and `src/resources/` beside the executable.

- `src/resources/configs/settings.json`: Application settings, including language, theme mode (system/light/dark), accent color (none/garnet/coral/amber/moss/Ying), concurrency, and data sharing. The shared password is used for authentication and encryption and is stored in plaintext in this file; do not share it.
- `src/resources/configs/machines.json`: Machine templates managed by the template UI.
- `src/resources/configs/tasks/*.json`: Saved tasks. Task files include `schema_version`; older unversioned files are loaded as the legacy format and upgraded when saved.
- `src/resources/configs/tasks/_groups.json` and `_loop_state.json`: Task grouping/order and recurring-run state.
- `src/resources/configs/modules/`: Module defaults, module order, and statistics.
- `src/core/core_Modules/`: Built-in modules. `src/resources/Modules/` contains installed extensions.

Use the application UI to edit configuration where possible. Avoid manually editing task or runtime-state files while the application is using them.

## Tests

Run from the repository root:

```powershell
python tools\run_tests.py
python tools\run_gui_tests.py
```

The first command runs non-GUI unit tests. The second defaults to running GUI integration tests using Qt's offscreen platform. Manual GUI demos are in `tools/gui_demos/` and are not executed during test discovery.

## Dependencies

Runtime dependencies are listed in [`requirements.txt`](requirements.txt).
