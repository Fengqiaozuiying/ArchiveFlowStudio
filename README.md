# Auto Archive Manager

Auto Archive Manager 按配置遍历日志目录，并通过模块流水线处理文件夹中的文件；支持任务管理、循环调度、运行日志和加密的局域网状态共享。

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

需要 Python 和项目依赖。Windows PowerShell 示例：

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

在仓库根目录启动 GUI：

```powershell
python src\main.py
```

命令行模式执行已保存的任务：

```powershell
python src\main.py --help
python src\main.py --name "任务名称"
```

任务名称必须对应 GUI 中已保存的任务。命令行模式不打开主窗口。

## 配置与资源

开发环境默认从 `src/resources/` 读取资源；打包环境由统一路径解析器依次检查可执行文件旁的 `resources/`、`_internal/resources/` 和 `src/resources/`。

- `src/resources/configs/settings.json`：应用设置，包括语言、主题模式（系统/浅色/深色）、主题颜色（无/绛红/珊瑚/琥珀/苔绿/青岚）、并发数和数据共享选项。共享口令用于认证与加密，并以明文保存在该文件中；请勿分享此文件。
- `src/resources/configs/machines.json`：机器模板，由模板管理界面维护。
- `src/resources/configs/tasks/*.json`：已保存任务；任务配置包含 `schema_version`，无版本号的旧配置会按旧版格式读取并在保存时升级。
- `src/resources/configs/tasks/_groups.json`、`_loop_state.json`：任务分组顺序和循环运行状态。
- `src/resources/configs/modules/`：模块默认设置、模块顺序和统计数据。
- `src/core/core_Modules/`：随程序提供的内置模块；`src/resources/Modules/`：安装的扩展模块。

通常应通过应用界面修改配置，不建议手动编辑正在使用的任务或运行状态文件。

## 测试

在仓库根目录运行：

```powershell
python tools\run_tests.py
python tools\run_gui_tests.py
```

第一个入口运行非 GUI 单元测试；第二个入口默认在 offscreen Qt 平台运行 GUI 集成测试。GUI 手动演示位于 `tools/gui_demos/`，不会在测试发现时启动。

## 依赖

运行依赖列于 [`requirements.txt`](requirements.txt)。
