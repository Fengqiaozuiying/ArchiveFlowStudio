# ArchiveFlow Studio

ArchiveFlow Studio 是面向 Windows 的日志归档与文件处理桌面工具。它按任务配置遍历目录，通过可排序的模块流水线处理文件，并提供任务分组、循环调度、运行日志、统计和加密局域网状态共享。

## 功能

- 任务管理：创建、复制、分组、启停和循环运行保存的归档任务。
- 文件处理：按正则规则复制、剪切或删除文件与文件夹，并记录处理标记。
- 文件压缩：支持 7z / zip，具备时间阈值、保存深度、重命名和压缩引擎选择。
- 文件传输：内置本地、FTP、FTPS 和 SFTP 目标支持，远程传输使用随包 rclone。
- 模块扩展：内置模块可直接使用，第三方模块通过 `.ygtpkg` 安装或卸载。
- 定时执行：支持任务级循环周期和全局循环周期，重启后可恢复循环状态。
- 可视化与日志：提供任务进度、模块状态、统计、运行日志和系统托盘操作。
- 系统共享：可在局域网中发现机器并加密共享运行状态；共享口令同时用于认证和加密。
- 国际化与主题：支持中英文、跟随系统/浅色/深色主题和主题色设置。

## 架构

```text
src/main.py
├── GUI 模式
│   └── MainWindow
│       └── TaskController                 # GUI 信号与用例协调门面
│           ├── TaskScheduler / TaskLifecycleCoordinator
│           ├── TaskMaintenanceManager / TaskStore / TaskGroupManager
│           ├── TaskRunReporter / TaskTemplateManager
│           └── TaskRunner                 # 后台执行任务
├── 命令行模式
│   └── TaskStore → LogArchiveManager
│       ├── ArchiveFileTraversal           # 目录遍历与空目录清理
│       ├── ArchiveDirectoryLock           # 目录处理锁
│       ├── ModuleDependencyResolver       # 模块依赖判断
│       └── ArchiveFolderExecutor          # 单目录内的模块执行
└── ModuleRegistry / ModuleContext         # 模块发现及模块运行上下文

src/
├── controllers/       # 任务生命周期、存储、调度及 GUI 协调
├── core/              # 归档运行时、模块 API 与执行组件
│   └── core_Modules/  # 内置模块
├── gui/               # 主窗口、导航、页面、对话框和通用控件
├── models/            # 任务、分组、设置、文件夹及统计数据模型
├── resources/
│   ├── configs/       # 全局设置、机器模板、任务和模块配置
│   ├── Modules/       # 已安装的扩展模块
│   ├── icons/
│   └── locales/
├── utils/             # 路径、日志、翻译等通用工具
└── network/           # 加密的局域网状态共享

tests/                 # 非 GUI 单元测试
tests/gui_integration/ # 需要 Qt 的集成测试
tools/                 # 测试入口、打包/翻译工具及 GUI 手动演示
```

GUI 运行时由 `TaskController` 协调专用任务组件；实际归档由 `TaskRunner` 在后台执行。命令行模式直接从任务存储加载配置并运行 `LogArchiveManager`。归档管理器使用遍历、锁、依赖解析和单文件夹执行组件完成处理。

## 安装和启动

环境要求：Windows 和兼容的 Python 运行环境（打包产物不需要安装 Python）。Windows PowerShell 示例：

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

在仓库根目录启动 GUI：

```powershell
python src\main.py
```

双击启动时不会传入参数，因此会进入 GUI 模式；GUI 同时限制为单实例运行。

命令行模式执行已保存的任务：

```powershell
python src\main.py --help
python src\main.py --name "任务名称"
```

任务名称必须对应 GUI 中已保存的任务。命令行模式不打开主窗口；任务配置无效、源目录无效或模块参数不合法时会返回错误并退出。

打包后的可执行文件位于 `dist/ArchiveFlowStudio/ArchiveFlowStudio.exe`：

```powershell
python -m PyInstaller --clean --noconfirm LogArchiveManager.spec
```

## 配置与资源

开发环境默认从 `src/resources/` 读取只读资源，配置保存在 `src/resources/configs/`。打包环境的只读资源由统一路径解析器从可执行文件旁的 `resources/`、`_internal/resources/` 或 `src/resources/` 查找；可变配置独立保存在 exe 同级的 `config/`。

- `config/settings.json`：应用设置，包括语言、主题模式（系统/浅色/深色）、主题颜色（无/绛红/珊瑚/琥珀/苔绿/青岚）、并发数和数据共享选项。设置文件版本随应用版本自动更新，不备份也不提示。开发环境对应 `src/resources/configs/settings.json`。共享口令用于认证与加密，并以明文保存在该文件中；请勿分享此文件。
- `config/machines.json`：机器模板，由模板管理界面维护。
- `config/tasks/*.json`：已保存任务。`schema_version` 标识 JSON 结构版本，`config_version` 标识应用配置版本（当前为 `1.a`）。启动时会自动迁移兼容的旧配置，迁移前备份至 `config/tasks/OldVersion/` 并汇总提示；不兼容的配置会移入该目录且不加载。无 `config_version` 的旧配置会迁移到 `1.a`，并移除已废弃的 `last_run_end_time` 字段。
- `config/tasks/_groups.json`、`_loop_state.json`：任务分组顺序和循环运行状态。
- `config/modules/`：模块默认设置、模块顺序和统计数据。
- 首次启动会将随程序打包的默认配置复制到 `config/`；从旧版升级时，也会从原 `resources/configs/`（或 `_internal/resources/configs/`）迁移配置。
- 更新打包版时保留 exe 同级的 `config/`，只替换程序文件和 `_internal/` 内容。
- `src/core/core_Modules/`：随程序提供的内置模块；`src/resources/Modules/`：安装的扩展模块。
- 内置模块包括“文件处理模块”和“文件压缩模块”；模块通过 `ModuleRegistry` 自动发现。
- `.ygtpkg` 模块包由 `tools/module_packager.py` 创建，可在应用的模块管理界面安装。

通常应通过应用界面修改配置，不建议手动编辑正在使用的任务或运行状态文件。

## 测试

在仓库根目录运行：

```powershell
python tools\run_tests.py
python tools\run_gui_tests.py
```

第一个入口运行非 GUI 单元测试；第二个入口默认在 offscreen Qt 平台运行 GUI 集成测试。GUI 手动演示位于 `tools/gui_demos/`，不会在测试发现时启动。

也可以直接使用 Python unittest：

```powershell
python -m unittest discover -s tests -p "test_*.py"
$env:QT_QPA_PLATFORM = "offscreen"
python -m unittest discover -s tests/gui_integration -p "gui_test_*.py"
```

## 依赖

运行依赖列于 [`requirements.txt`](requirements.txt)。

## 致谢与版权声明

- 本项目中的部分图标（如 `home.svg`）修改自 **Solar Icons** 发布的 [Solar Broken Line Icons](https://www.svgrepo.com/collection/solar-broken-line-icons/)（获取自 SVG Repo），采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 协议授权。我们对图标的颜色、尺寸或部分路径进行了调整。
