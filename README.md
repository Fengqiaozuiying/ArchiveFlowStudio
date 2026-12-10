# ArchiveFlow Studio

ArchiveFlow Studio 是面向 Windows 的日志归档与文件处理桌面工具。它按任务配置遍历目录，通过可排序的模块流水线处理文件，并提供任务分组、循环调度、运行日志、统计和加密局域网状态共享。

## 版本与最近更新

- **当前应用版本：`0.9.1.25`。**
- 本版本新增压缩包完整性验证与源文件安全删除门禁、秒级停止及残余文件清理、单次/循环运行切换、任务 JSON 导入导出与冲突处理，以及全局快捷键和可访问性操作。同步整理配置路径与帮助/设置界面，并修复菜单、停止交互和运行时问题。

### 版本历史

以下历史版本与修订号整理自项目 SVN 记录：

- **0.9.1.25**：增加 7-Zip 压缩后完整性测试，验证通过后才允许删除源文件；实现任务即时中断和残余清理，并接入图像压缩及测试模块；支持单次运行与循环运行无缝切换、单任务 JSON 导入导出和覆盖/重命名/跳过冲突策略；增加全局快捷键（`Ctrl+Shift+A/R/Q`）与无障碍操作，优化停止确认、右键菜单、帮助/设置界面；精简旧配置迁移逻辑并补充操作说明、功能规划和对应测试。
- **0.9.1.24**：机器模板配置文件统一改为 `config/template.json`，更新模板读写和命令行任务加载入口；不再读取旧 `machines.json`、单任务文件或旧配置目录布局；保留 `tasks.json` 版本升级与备份。
- **0.9.1.23**：过滤悬浮窗网卡列表中的无效接口并调整磁盘容量条；等待状态跟随主题色；统一完成记录与文件列表的控件尺寸和表格样式；优化任务设置页提示布局与背景、模板按钮和导航高亮样式，并将“离开时透明度”更名为“模式透明度”。
- **0.9.1.22**：增加任务配置版本迁移、旧配置备份与启动汇总提示；全局配置版本跟随应用版本自动更新；移除已完成任务数量上限和无用的结束时间持久化，解决数据分享不显示的问题。
- **0.9.1.21**：增加模板删除按钮；优化机器名称输入和悬浮窗任务显示；修复组右键菜单背景透明问题。
- **0.9.1.20**：调整内置 7-Zip 文件名，增加 `rclone copy`。
- **0.9.1.19**：优化全局日志路径控件显示。
- **0.9.1.18**：修复批量启用任务且悬浮窗任务打开时，窗口右上角闪现的问题。
- **0.9.1.17**：修复已发现的问题。
- **0.9.1.16**：优化系统提示文案，增加文件夹扫描黑名单，优化设置显示。
- **0.9.1.15**：优化压缩文件时间状态、模块安装成功提示、复制/剪切路径校验和文件夹状态提示，并增强本地化支持。
- **0.9.1.14**：增加扫描时跳过空文件夹。
- **0.9.1.13**：优化日志结构，便于归档。
- **0.9.1.12**：增加崩溃日志。
- **0.9.1.11**：修复复选框重复显示的问题。
- **0.9.1.10**：重构文件处理和图像压缩模块，增加失败动作与重试机制，优化模块显示和翻译。
- **0.9.1.9**：修复若干问题。
- **0.9.1.8**：修复若干问题。
- **0.9.1.7**：增加最大文件扫描数限制，避免扫描卡顿。
- **0.9.1.6**：优化界面显示。
- **0.9.1.5**：增加失败重试。
- **0.9.1.4**：修复已知问题。
- **0.9.1.3**：修复图像压缩问题。
- **0.9.1.2**：修复窗口闪烁问题。
- **0.9.1.1**：首个记录的 Beta 版本。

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
- 快捷键：快捷键在 ArchiveFlow Studio 的任一窗口处于前台时生效，切换到其他程序后不响应；在「设置 → 快捷键设置」输入如 `Ctrl+Alt+S` 的组合并保存。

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
python -m PyInstaller --clean --noconfirm ArchiveFlowStudio.spec
```

## 配置与资源

开发环境默认从 `src/resources/` 读取只读资源，配置保存在 `src/resources/configs/`。打包环境的只读资源由统一路径解析器从可执行文件旁的 `resources/`、`_internal/resources/` 或 `src/resources/` 查找；可变配置独立保存在 exe 同级的 `config/`。

- `config/settings.json`：应用设置，包括语言、主题模式（系统/浅色/深色）、主题颜色（无/绛红/珊瑚/琥珀/苔绿/青岚）、并发数和数据共享选项。设置文件版本随应用版本自动更新，不提示升级；写入前会保留 `.bak` 备份。开发环境对应 `src/resources/configs/settings.json`。共享口令用于认证与加密，并以明文保存在该文件中；请勿分享此文件。
- `config/template.json`：机器模板，由模板管理界面维护；缺少时保存模板会创建该文件。
- `config/tasks.json`：所有已保存任务以 `task_id` 为键保存在同一文件中，`config_version` 位于文件首项；旧版 `config/Tasks/*.json` 不会导入。后续版本升级仍会执行配置迁移，写入失败不会破坏现有文件，并保留 `.bak` 备份。
- `config/groups.json`、`config/loop_state.json`：任务分组顺序和循环运行状态。
- `config/modules.json`：模块默认设置与加载顺序；旧版 `config/modules/*.json` 和 `_Order.json` 不会导入。
- `config/statistics.json`：模块运行统计数据。
- 首次启动会将当前程序随包提供的默认配置复制到 `config/`。旧配置目录和文件名不会自动迁移；程序仅使用当前路径，配置文件按各自的创建规则生成。
- 更新打包版时保留 exe 同级的 `config/`，只替换程序文件和 `_internal/` 内容。
- `src/core/core_Modules/`：随程序提供的内置模块；`src/resources/Modules/`：安装的扩展模块。
- 内置模块包括“文件处理模块”和“文件压缩模块”；模块通过 `ModuleRegistry` 自动发现。
- `.ygtpkg` 模块包由 `tools/module_packager.py` 创建，可在应用的模块管理界面安装。默认输出到仓库根目录的 `modpkg/`，文件名附加应用版本号；可通过 `--output` 指定其他路径。

例如，打包内置扩展模块：

```powershell
python tools\module_packager.py src\resources\Modules\Test_Module
python tools\module_packager.py src\resources\Modules\Image_Compressor
```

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
