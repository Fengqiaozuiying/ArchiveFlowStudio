# ArchiveFlow Studio

ArchiveFlow Studio is a Windows desktop tool for log archiving and file processing. It walks directories according to saved tasks, runs ordered module pipelines, and provides task grouping, recurring schedules, run logs, statistics, and encrypted LAN status sharing.

## Version and latest updates

- **Current application version: `0.9.1.25`.**
- This release adds archive-integrity verification with a source-deletion safety gate, second-level task interruption and residue cleanup, seamless one-shot/recurring transitions, task JSON import/export with conflict handling, and global shortcuts/accessibility actions. It also refines configuration compatibility and the help/settings UI, and fixes menu, stop-interaction, and runtime issues.

### Version history

The historical versions and revision numbers below are summarized from the project SVN log:

- **0.9.1.25**: Added post-compression 7-Zip integrity checks and only permit source deletion after verification; implemented immediate task interruption and residue cleanup, including the image-compressor and test modules; added seamless one-shot/recurring transitions and single-task JSON import/export with overwrite/rename/skip conflict strategies; added global shortcuts (`Ctrl+Shift+A/R/Q`) and accessibility actions; refined stop confirmation, context menus, and help/settings; simplified legacy configuration migration and updated the operation guide, roadmap, and related tests.
- **0.9.1.24**: Renamed the machine-template configuration to `config/template.json` and updated template persistence and command-line task loading; stopped reading `machines.json`, individual task files, and old configuration layouts while retaining `tasks.json` version upgrades and backups.
- **0.9.1.23**: Filtered unusable interfaces from the sticky-window network list and refined the drive-capacity chart; themed waiting states; aligned completed-records controls and tables with the file list; refined task-settings hints, template buttons, and navigation states; renamed the label to “Mode opacity.”
- **0.9.1.22**: Added task-configuration version migration, legacy backups, and a startup summary; global settings now track the application version; removed the completed-task limit and unused persisted run-end time; fixed LAN data sharing and limited sends to a 300-second window.
- **0.9.1.21**: Added template deletion; improved machine-name input and sticky-window task display; fixed transparent backgrounds in group context menus.
- **0.9.1.20**: Updated the bundled 7-Zip executable name and added `rclone copy`.
- **0.9.1.19**: Improved the global log-directory control.
- **0.9.1.18**: Fixed a brief window flash in the upper-right corner when enabling multiple tasks while sticky-window tasks were open.
- **0.9.1.17**: Fixed several discovered issues.
- **0.9.1.16**: Improved system prompts, added a folder-scan exclusion list, and refined settings display.
- **0.9.1.15**: Improved archive time-status display, module-install success prompts, copy/move path validation, folder-status prompts, and localization support.
- **0.9.1.14**: Added skipping of empty folders during scans.
- **0.9.1.13**: Improved log structure for easier archiving.
- **0.9.1.12**: Added crash logs.
- **0.9.1.11**: Fixed duplicate checkboxes.
- **0.9.1.10**: Refactored file-handling and image-compression modules; added failure actions and retries; improved module display and translations.
- **0.9.1.9**: Fixed several issues.
- **0.9.1.8**: Fixed several issues.
- **0.9.1.7**: Added a maximum file-scan limit to prevent scans from stalling.
- **0.9.1.6**: Improved the UI.
- **0.9.1.5**: Added retry-on-failure.
- **0.9.1.4**: Fixed known issues.
- **0.9.1.3**: Fixed an image-compression issue.
- **0.9.1.2**: Fixed a window flicker issue.
- **0.9.1.1**: First recorded Beta version.

## Features

- Task management: create, duplicate, group, start, stop, and run saved archive tasks in loops.
- File processing: copy, move, or delete files and folders using regular-expression rules and processing markers.
- File archiving: create 7z or zip archives with age thresholds, save depth, renaming, and engine selection.
- File transfer: built-in support for local targets, FTP, FTPS, and SFTP. Remote transfers use the bundled rclone executable.
- Module extensions: use built-in modules or install and remove `.ygtpkg` extension packages.
- Scheduling: configure per-task or global loop intervals and restore loop state after restart.
- UI and logs: inspect task progress, module status, statistics, operation logs, and system-tray actions.
- LAN sharing: discover machines and share runtime status over an encrypted LAN connection. The shared password provides authentication and encryption.
- Localization and themes: Chinese and English, system/light/dark appearance, and accent-color settings.
- Shortcuts: shortcuts work while any ArchiveFlow Studio window is in the foreground, but not after switching to another app. Enter a sequence such as `Ctrl+Alt+S` under Settings → Shortcut Settings, then save.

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

Requirements: Windows and a compatible Python environment (Python is not required for the packaged application). Windows PowerShell example:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Start the GUI from the repository root:

```powershell
python src\main.py
```

Starting with no arguments opens GUI mode and the application is restricted to one running instance.

Run a saved task in command-line mode:

```powershell
python src\main.py --help
python src\main.py --name "Task name"
```

The task name must match a task saved in the GUI. Command-line mode does not open the main window and exits with an error for invalid task configuration, missing source directories, or invalid module settings.

Build the executable with:

```powershell
python -m PyInstaller --clean --noconfirm ArchiveFlowStudio.spec
```

The packaged application is written to `dist/ArchiveFlowStudio/ArchiveFlowStudio.exe`.

## Configuration and resources

In development, read-only resources are loaded from `src/resources/` and mutable configuration is stored in `src/resources/configs/`. In packaged builds, the resource resolver checks `resources/`, `_internal/resources/`, and `src/resources/` beside the executable; mutable configuration is stored separately in `config/` beside the executable.

- `config/settings.json`: Application settings, including language, theme mode (system/light/dark), accent color (none/garnet/coral/amber/moss/Ying), concurrency, and data sharing. Its version follows the application version and is updated automatically without an upgrade prompt; writes retain a `.bak` copy. In development, this is `src/resources/configs/settings.json`. The shared password is used for authentication and encryption and is stored in plaintext in this file; do not share it.
- `config/template.json`: Machine templates managed by the template UI; the file is created when a template is saved if it does not exist.
- `config/tasks.json`: All saved tasks are keyed by `task_id`, with `config_version` as the first entry. Legacy `config/Tasks/*.json` files are not imported. Future version upgrades remain enabled; writes are atomic and retain a `.bak` copy.
- `config/groups.json` and `config/loop_state.json`: Task grouping/order and recurring-run state.
- `config/modules.json`: Module defaults and load order. Legacy `config/modules/*.json` and `_Order.json` files are not imported.
- `config/statistics.json`: Module runtime statistics.
- On first launch, the current packaged defaults are copied to `config/`. Old configuration paths and filenames are not migrated; the application uses current paths and creates configuration files according to each handler's normal behavior.
- When updating a packaged build, keep the executable's sibling `config/` directory and replace only the program files and `_internal/` contents.
- `src/core/core_Modules/`: Built-in modules. `src/resources/Modules/` contains installed extensions.
- Built-in modules include file handling and file archiving. `ModuleRegistry` discovers modules automatically.
- Create `.ygtpkg` module packages with `tools/module_packager.py`; they can be installed from the module-management UI. By default, packages go to the repository's `modpkg/` directory and include the application version in the filename. Use `--output` to choose another path.

For example, package the built-in extension modules:

```powershell
python tools\module_packager.py src\resources\Modules\Test_Module
python tools\module_packager.py src\resources\Modules\Image_Compressor
```

Use the application UI to edit configuration where possible. Avoid manually editing task or runtime-state files while the application is using them.

## Tests

Run from the repository root:

```powershell
python tools\run_tests.py
python tools\run_gui_tests.py
```

The first command runs non-GUI unit tests. The second defaults to running GUI integration tests using Qt's offscreen platform. Manual GUI demos are in `tools/gui_demos/` and are not executed during test discovery.

Direct unittest equivalents:

```powershell
python -m unittest discover -s tests -p "test_*.py"
$env:QT_QPA_PLATFORM = "offscreen"
python -m unittest discover -s tests/gui_integration -p "gui_test_*.py"
```

## Dependencies

Runtime dependencies are listed in [`requirements.txt`](requirements.txt).

## Acknowledgments / Credits

- Some icons (e.g., `home.svg`) are modified from [Solar Broken Line Icons](https://www.svgrepo.com/collection/solar-broken-line-icons/) by **Solar Icons** (via SVG Repo), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes were made to color, size, and paths.
