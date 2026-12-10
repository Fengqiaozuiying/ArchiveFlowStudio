# LogFiles_Auto_CleanZip — 代码审查问题清单

> 生成时间：2026-11-13
> 审查范围：src/ 下全部核心模块、控制器、数据模型

---

## 审查一

### 一、致命问题 (Critical) — 必须优先修复

#### ✅C1. `main.py` — `is_gui_mode()` 逻辑完全冗余

- **位置**: `src/main.py:313-319`
- **问题**: 无论什么参数只要 `len(sys.argv) > 1` 就返回 `False`，导致 `-h/--help` 的 if 判断成了死分支。方法名暗示"判断是否 GUI 模式"，但本质逻辑就是"有命令行参数则非 GUI"。
- **代码**:

  ```python
  def is_gui_mode() -> bool:
      if len(sys.argv) > 1:
          args = sys.argv[1:]
          if "-h" in args or "--help" in args:  # ← 永远不会走到
              return False
          return False  # ← 有参数就非 GUI
      return True
  ```

- **修复**: 简化为

  ```python
  def is_gui_mode() -> bool:
      return len(sys.argv) <= 1
  ```

---

#### ✅C2. `archive_manager.py` — 锁文件竞争条件

- **位置**: `src/core/archive_manager.py:430-449`
- **问题**: 在 `__enter__` 中先 `os.path.exists()` 检查锁文件，再尝试 `open()` 创建。两个进程可能同时检测到锁文件不存在，然后同时进入。这是经典的 TOCTOU (Time-of-Check to Time-of-Use) 竞态。
- **修复**: 用文件锁替代，或使用 `os.open(path, os.O_CREAT | os.O_EXCL)` 原子创建，若抛出 `FileExistsError` 则说明有另一个实例已在运行。

---

#### ✅C3. `file_archiver.py` — 7-Zip 子进程阻塞期间无法响应停止请求

- **位置**: `src/core/core_Modules/file_archiver.py:713` (`subprocess.Popen` 启动 7z)
- **问题**: 7-Zip 压缩过程可能持续数分钟甚至更久。当前实现通过 `subprocess.Popen` 启动后在 stdout 读取循环中解析进度，但整个压缩过程中**没有检查任何 stop_event / interrupt 标志**。用户点击"停止"后必须等到当前文件夹的压缩完成才能响应，长压缩场景下体验极差。
- **修复**: 在 7z 输出解析循环中每隔几秒检查一次 `manager._check_interrupted()`，若已中断则调用 `proc.terminate()` / `proc.kill()` 强制结束子进程。

---

### C4. `module_api.py` — 模块升级时"备份后立即删除"逻辑错误

- **位置**: `src/core/core_Modules/module_api.py:556-558`
- **问题**: 备份目录移走后立刻删除，备份毫无意义。原本设计意图应该是：移走旧模块 → 安装新模块 → 验证成功 → 删备份（失败则回滚）。现在变成了：移走旧模块 → 立刻删备份 → 安装新模块。
- **代码**:

  ```python
  backup = self._install_dir / f"{target_name}.bak_{uuid.uuid4().hex[:6]}"
  shutil.move(str(existing_dir), str(backup))      # 移走旧模块到备份
  shutil.rmtree(str(backup), ignore_errors=True)    # ← 立刻删了！
  shutil.copytree(str(module_src), str(existing_dir))  # 然后才装新模块
  ```

- **修复**: 删除第二行 `shutil.rmtree`，改为在 `copytree` 成功之后再清理备份目录；`copytree` 失败时应恢复备份。

---

### 二、严重问题 (High) — 尽快修复

#### ✅H1. `task_runner.py` — `stop()` 同时设置暂停标志造成状态冲突

- **位置**: `src/controllers/task_runner.py:68-78`
- **问题**: `stop()` 方法中同时调用了 `self._pause_flag.set()`。暂停标志在 `_on_folder_module_status` 回调中被用来判断"当前模块完成后进入暂停等待"，条件是 `self._pause_flag.is_set() and not self._stop_event.is_set()`。虽然目前这个 `and not stop_event` 保护了不进入暂停等待，但设置 pause_flag 是**多余且误导**的，会给维护者带来困惑。
- **修复**: `stop()` 里删掉 `self._pause_flag.set()`，仅保留 `_stop_event.set()` 和 `_resume_event.set()`（后者确保如果当前处于暂停等待状态能够跳出）。

---

### H2. `file_archiver.py` — `is_renamed` 判断逻辑有 Bug

- **位置**: `src/core/core_Modules/file_archiver.py:973-974`
- **问题**: 当 `parent_prefix` 非空时只检查 `startswith(parent_prefix + sep)`，没有验证是否真的等于预期的 `new_name`。如果文件夹名碰巧以 `parent_prefix + sep` 开头但不是预期名，会错误进入"分支 A：已经重命名"的逻辑。
- **代码**:

  ```python
  is_renamed = (self_name.startswith(parent_prefix + sep)
                if parent_prefix else self_name == self.new_name)
  ```

- **修复**: 应该始终做精确匹配

  ```python
  is_renamed = (parent_prefix + sep + self_name) == parent_prefix + sep + self.new_name
  # 更简洁: is_renamed = self_name == self.new_name
  ```

---

#### ✅H3. `task_controller.py` — COMPLETED 状态进度修正逻辑语义错误

- **位置**: `src/controllers/task_controller.py:843-847`
- **问题**: 任务完成时用 `max(total, done)` 来修正进度，看似"让进度条走到 100%"，但掩盖了一个根本问题：**总模块数的估算可能不准**（比如 `_estimate_total_modules` 没考虑文件夹数量，或者中途模块启用状态变化）。在非 COMPLETED 的终态（FAILED / INTERRUPTED）则没有这个修正，导致终态进度行为不一致。
- **代码**:

  ```python
  if status == TaskStatus.COMPLETED:
      task.current_run_total_modules = max(
          task.current_run_total_modules,
          task.current_run_modules_done)
      task.current_run_modules_done = task.current_run_total_modules
  ```

- **修复**: 估算逻辑要更精确（考虑 folder_len × enabled_modules 数量）；或者在 COMPLETED 终态直接显示 100% 而不是修正数据本身。

---

#### ✅H4. `task_controller.py` — 暂停/停止状态机分散维护

- **位置**: `task_runner.py` + `task_controller.py` + `task.py`
- **问题**: 暂停/停止状态散落在三处维护：
  - `TaskRunner`: `_pause_flag`, `_resume_event`, `_pause_ack`, `_stop_event`
  - `TaskInfo`: `pause_requested`, `stop_requested`
  - `TaskStatus` 枚举: PAUSING, WAITING_RESUME, STOPPING
  三者之间没有统一的状态转换验证，容易出现不一致（例如 `pause_requested=True` 但实际 `TaskRunner` 并没有发出暂停请求）。
- **修复**: 考虑引入单一的状态管理器，或在 `TaskController.update_status` 中集中维护所有状态字段的一致性。

---

#### ✅H5. `module_api.py` — 全局缓存无线程安全保护

- **位置**: `src/core/core_Modules/module_api.py:139, 183-194`
- **问题**: `ModuleRegistry._global_cache` 和 `_global_loaded` 是类级变量（全局共享），`discover()` 中的读写和 `invalidate_cache()` 的清空之间没有锁保护。如果 GUI 线程（模块安装/卸载）和命令行线程（任务执行）同时访问，可能读到半写状态的缓存。
- **修复**: 加 `threading.Lock` 保护全局缓存访问。

---

### H6. `archive_manager.py` — `_report_progress` 共享字段无锁

- **位置**: `src/core/archive_manager.py:613-617`
- **问题**: `self._progress_current += 1` 使用普通整数自增，在 CPython 中因 GIL 保护通常安全，但如果未来加入并发文件夹处理逻辑就会出问题。目前串行执行暂时安全，但属于"埋雷"。
- **修复**: 用 `threading.Lock` 或至少在注释里声明"必须在单线程调用"。

---

### 三、死代码 (Dead Code) — 可直接移除

#### ✅D1. `enums.py` — `FolderStatus` 和 `ArchiveStatus` 未被任何地方使用

- **位置**: `src/models/enums.py:130-176`
- **证据**: 全项目 grep 只在 enums.py 自身和 `__init__.py` 导出处出现，没有业务逻辑引用。
- **建议**: 直接删除。如果后续确实需要文件夹/压缩状态追踪，用现有的 `FolderOverallStatus` 或新增的专用枚举。

---

#### ✅D2. `task_runner.py` — `_create_save_file_handler()` 从未被调用

- **位置**: `src/controllers/task_runner.py:409-441`
- **问题**: 定义了一个为指定 `save_path` 创建额外日志 handler 的方法，但 `TaskRunner.run()` 中实际使用的是 `create_task_log_handler()`，从未调用这个方法。
- **建议**: 删除；或者如果原本计划实现自定义日志路径功能，在 `TaskConfig` 中加 `log_save_path` 并接上调用。

---

#### ✅D3. `task.py` — `TaskInfo.to_dict()` 从未被外部调用

- **位置**: `src/models/task.py:330-346`
- **证据**: grep `TaskInfo.*to_dict` 只有定义处。内部 `f.to_dict()` 调用的是 `FolderInfo.to_dict()`，`self.stats.to_dict()` 是 `FolderStats.to_dict()`。
- **建议**: 删除；原 Web 监控服务已移除，不再需要为其保留序列化入口。

---

#### ✅D4. `archive_manager.py` — 注释掉的代码块

- **位置**: `src/core/archive_manager.py:573-576`
- **代码**:

  ```python
  # save_depth = int(archive_mod.get("save_depth", 1))
  # arc_dir_str = archive_mod.get("target_directory")
  # arc_directory = Path(arc_dir_str) if arc_dir_str else None
  ```

- **建议**: 删除。这些变量是曾经设计残留，现在由 `file_archiver.py` 内部从 settings 读取。

---

### 四、架构优化建议 (Optimizations)

#### ✅O1. 统一 stop/pause 控制流

当前 `TaskRunner` 和 `LogArchiveManager` 都各自维护一套 stop/pause 事件，`ModuleContext` 又有独立的动画停止事件。建议：

- 把停止/暂停信号统一下沉到一个 `ControlEvent` 对象
- 各模块通过 `manager.control.stop_requested` / `manager.control.pause_requested` 来查询
- 避免 `stop()` 中要手动操作 `lam.interrupted = True`、`lam.stop_event = ...` 等多处赋值

---

#### ✅O2. `file_handler.py` 的 `_cc_lookup` 职责过重

- **位置**: `src/core/core_Modules/file_handler.py:500+`
- **问题**: 一个递归函数同时负责路径遍历、正则匹配、任务更新、标记文件写入、异常处理。超过 80 行且内部有 6 层嵌套。
- **建议**: 拆分为：
  1. `_traverse_directory()` — 纯递归遍历 yielding 文件/目录
  2. `_match_tasks()` — 对单路径匹配所有任务
  3. `_apply_match()` — 对匹配到的路径执行标记/更新

---

#### ✅O3. `file_handler.py` 时间戳键可能覆盖历史记录

- **问题**: 代码中使用时间戳作为字典键（`{timestamp_str: file_path}` 模式），同一天内同一文件的多次处理记录会互相覆盖，导致历史追溯丢失。
- **修复**: 使用复合键 `(timestamp, filepath)` 或改用 list 存储。

---

#### ✅O4. `task_controller.py` 硬编码配置文件路径

- **位置**: `src/controllers/task_controller.py:38-43`

  ```python
  def _loop_state_path() -> str:
      return str(get_config_path("tasks").parent / "tasks" / "_loop_state.json")
  def _groups_path() -> str:
      return str(get_config_path("tasks").parent / "tasks" / "_groups.json")
  ```

- **问题**: "tasks" 目录名硬编码，且 `get_config_path("tasks").parent / "tasks"` 看起来路径拼装冗余，可能产生意外路径。
- **修复**: 统一在 `path_utils.py` 中提供常量或函数。

---

#### ✅O5. `ModuleRegistry.discover()` 全局缓存与实例状态分离不彻底

- **问题**: `discover()` 从全局缓存恢复时只拷贝了 `_modules` 和 `_loaded_order`，但没有拷贝其他可能的实例状态（比如 `_loaded_modules`、已调用的 discover 次数等）。如果有人在实例上调用了 `invalidate_cache()` 但忘了重建，缓存不一致的风险依然存在。
- **建议**: 彻底把 `ModuleRegistry` 做成无状态的工厂类，或做成单例。

---

#### ✅O6. 缺少任务取消/超时的整体策略

- **现状**: 暂停和停止是合作式的，各模块自行检查中断标志。但如果某个第三方模块忘了检查，整个任务就"死"了——GUI 显示 STOPPING 但线程永远不退出。
- **建议**: 在 `TaskRunner.stop()` 中引入**硬超时兜底**：发出合作式停止请求后，若 N 秒后线程仍未结束，打 Error 日志并调用 `thread.join(timeout)`，超时则强制 kill（虽然 Python 无法 kill 线程，但至少要标记状态为 INTERRUPTED 并释放资源）。

---

#### ✅O7. `main.py` 启动流程中模块发现了两次

- **位置**: `run_gui_mode()` L265 和 `archive_manager.run()` L761
- **问题**: GUI 启动时 `ModuleRegistry().discover()` 做了一次模块发现，任务运行时 `LogArchiveManager.run()` 内部又 `ModuleRegistry().discover()` 一次。虽然有全局缓存保护不产生实际开销，但设计上重复。
- **建议**: 把模块发现下沉到 `TaskController.__init__` 或全局应用初始化，`LogArchiveManager` 直接从缓存获取。

---

### 五、优先级修复路线图

| 阶段 | 问题编号 | 说明 |
| ------ | ---------- | ------ |
| **P0 立即** | C2, C4 | 锁文件竞态可能导致多实例同时处理同一目录；备份后删备份是逻辑硬伤 |
| **P1 本周** | C1, C3, H1 | GUI 判断逻辑要清晰；7-Zip 长任务停止响应；stop 方法清理 |
| **P2 下个迭代** | H2, H3, H5, H6 | is_renamed Bug、进度修正语义、缓存线程安全 |
| **P3 随时可做** | D1~D4 | 纯死代码删除，不影响功能 |
| **P4 长期重构** | O1~O7 | 架构优化，按团队精力选择性推进 |

---

### 六、项目亮点（值得保留的设计）

1. **合作式暂停/停止**: 避免硬中断导致资源泄漏，设计理念正确
2. **插件化模块系统**: `ModuleDefinition` + `ModuleRegistry` + `settings` dataclass，扩展新模块零侵入
3. **ModuleContext 统一输出通道**: log / tick / store_log / status 四通道分离，CLI + GUI 后端统一
4. **11 种 TaskStatus 状态机**: 覆盖空闲/队列/倒计时/运行/暂停/停止/终态全场景，UI 能精准反馈
5. **结构化日志 + 进度动画**: tick 线程 0.15s 恒定帧率渲染，避免高频调用阻塞主线程
6. **并行任务队列调度**: max_parallel_tasks 控制并发，队列 + 执行槽位模型清晰
7. **7-Zip 返回码深入解析**: 不仅解析标准码，还识别 Windows SEH 异常码并给出提示，运维体验好

## 审查二

- **总体结论**

  项目已经有清晰的功能分区：GUI、任务控制、归档核心、数据模型和可插拔模块相互区分；`TaskConfig`、状态枚举、模块注册机制以及合作式暂停/停止，也为后续扩展打下了基础。

  目前最大的风险不在目录结构，而在**安全边界、并发状态归属和任务规模增长后的成本**。建议优先处理以下问题。

### 1. 优先级最高

#### ✅C1. **高危：Windows 命令行注入**  

   `archive_manager.py:418` 将任务名和目录拼入字符串，再通过 `os.system()` 执行。任务配置中的 `&` 等 shell 元字符可能改变命令含义。  
   **建议：**删除这项控制台标题功能，或改用不经过 shell 的 Windows API；不要把配置值插入 shell 命令。

#### ✅C2. **高危：Web 看板默认配置可能暴露在局域网**  

  `settings.json:27` 开启了 Web 服务，并监听 `0.0.0.0`；`server.py:103` 启用了全域 CORS，接口没有认证。任务名、任务错误信息、磁盘及性能数据可通过 API 获取。虽然模型默认关闭服务，但仓库中的配置文件会覆盖默认值。  
   **建议：**默认关闭服务并绑定 `127.0.0.1`；若要支持局域网访问，应增加认证和访问控制，并限制 CORS 来源。

#### ✅C3. **高风险：文件处理可能沿符号链接越出源目录**  

  `file_handler.py:582` 用 `os.path.isdir()` 判断目录并递归；该判断会跟随目录符号链接。匹配到链接目标内的文件后，`file_handler.py:454` 等操作可能删除或移动配置源目录以外的文件。  
   **建议：**默认不跟随链接；执行破坏性操作前解析真实路径，并确认仍位于配置的源目录内。

#### ✅C4. **插件包是进程内可执行代码，且安装路径需校验**  

  `module_api.py:672` 会在安装时执行模块代码，启动时也会导入用户模块；这是插件机制的设计特性，但目前没有明显的签名或隔离边界。此外，清单中的 `entry_dir_name` 被用于路径拼接和安装目标，见 `module_api.py:605`、`module_api.py:637`。  
   **建议：**明确只允许安装可信来源的包；对清单路径做规范化和目录边界校验，限制压缩包大小与解压文件数。

### 2. 架构与质量改进

### ✅O1 **并发状态由工作线程直接修改。**

`task_controller.py:231` 创建后台任务线程，但回调直接修改共享的 `TaskInfo`，如 `task_controller.py:790`、`task_controller.py:847`。这会让 GUI 线程读取模型时与后台写入并发。建议通过 Qt queued signals 将状态更新统一投递到控制器所属线程，或明确加锁并限制共享访问。

### O2 **启动成本随任务数增长。** -- 待优化，因为该软件打开之后一直运行，启动成本影响不大

`main.py:351` 启动时预热所有任务页；每个日志页又连接全局日志信号，见 `task_logs_tab.py:75`。任务多时，启动耗时、界面对象数量和日志信号分发成本都会增长。建议只创建当前打开的任务页，并按任务路由日志。

### ✅O3 **核心类职责过重。**

`TaskController` 同时负责任务生命周期、队列、调度、分组和持久化；`LogArchiveManager` 同时负责遍历、模块编排、锁、清理和进度。建议渐进拆分，避免一次性大重构。

**TaskController 已完成的拆分：**

- `TaskScheduler`：FIFO 队列、延迟启动和循环倒计时；Qt 定时器在所属线程执行。
- `TaskStore`：任务配置读写、删除及文件名处理；CLI 加载也复用该组件。
- `TaskGroupManager`：分组加载、持久化、任务归组和排序。
- `TaskRunReporter`：Runner 日志、进度、文件夹变更、tick 与统计回调，通过 Qt queued signals 处理。
- `TaskLifecycleCoordinator`：启动、暂停/继续/停止、队列状态迁移、循环倒计时（含 tick）和生命周期清理。
- `TaskTemplateManager`：机器模板读写、缓存和模块版本序列化。
- `TaskMaintenanceManager`：任务注册、恢复、克隆/重命名、配置保存/删除及完成任务清理。
- `TaskConfigurationManager`：全局设置加载和包含启用模块参数校验的任务配置验证。
- `TaskQueryManager`：按运行状态筛选任务、读取任务集合及统计任务数量。

`TaskController` 保留既有 GUI 信号和公开 API，作为门面协调各组件；任务查询、设置、校验、倒计时回调及克隆/重命名均委托给专用组件。删除任务和更新运行中任务配置仍由门面串联调度、运行器、持久化和分组等组件，这些属于跨组件用例编排，不再为其增加只转发调用的协调类。组件单元测试及控制器集成测试覆盖设置加载与任务校验、查询筛选、倒计时、队列、状态线程、模板、任务新增/恢复/删除/克隆/重命名和完成任务清理。

**LogArchiveManager 拆分进展：**

- `ArchiveFileTraversal` 接管按配置深度枚举待处理目录和清理空目录；`LogArchiveManager` 直接调用该组件，并提供中断检查、启动校验和日志回调。`LogFolderDir` 已移至遍历模块，核心模块和内置模块从新位置导入。该步骤保持原有遍历/清理策略，不包含符号链接策略变更。
- `ArchiveDirectoryLock` 接管原子锁文件创建、PID 存活检查、过期锁清理和释放；`LogArchiveManager` 在上下文生命周期中直接调用锁组件，锁文件句柄继续由管理器用于处理状态记录。
- `ModuleDependencyResolver` 接管模块执行前的成功、完整性和文件新鲜度依赖判断；`LogArchiveManager.run()` 直接调用解析器，不再持有这项策略。
- `ArchiveFolderExecutor` 接管单个文件夹内按序执行模块、依赖跳过、失败策略、中断/暂停处理及对应的状态和进度回报；跨文件夹遍历与总体运行仍由 `LogArchiveManager` 协调。`ArchiveInterruptedError` 与捕获该异常的执行器共置，确保中断异常类型一致。
- `ModuleContext` 从 `archive_manager.py` 移至 `module_context.py`，独立管理模块的日志、翻译、状态和动画 tick；控制器、内置模块和示例插件统一从新模块导入。

**拆分结论：**`LogArchiveManager` 保留跨文件夹运行编排、运行级进度/状态、日志桥接、锁生命周期和清理编排；这些逻辑共同依赖同一轮运行状态，继续拆分会增加转发层而没有清晰的新职责边界。`TaskController` 保留跨组件用例协调和公开 API 门面。核心类职责拆分到此完成，后续仅在出现独立变化原因或新行为需求时再新增组件。

`StatisticsManager` 的 JSON 读写、备份恢复和原子替换由 `StatisticsStore` 接管；单条统计数据模型 `ModuleStatistics` 独立于管理器，管理器保留单例内存数据及统计查询、更新操作。任务统计写入后经 `TaskRunReporter` 和 `TaskController` 的信号通知 `StatisticsTab` 即时刷新，避免必须重新进入页面。

### ✅O4 **任务配置缺少可靠的版本化保存。**

任务配置由 `TaskStore` 在同目录临时文件中完成 JSON 序列化、flush/fsync 后使用 `os.replace` 原子替换；失败时保留旧文件并清理临时文件。`TaskConfig` 写入 `schema_version=1`，无版本的旧配置按 v0 迁移；不支持的未来版本会被拒绝，批量加载跳过时记录具体文件和原因。对应的存储测试覆盖旧配置迁移、未来版本拒绝和替换失败保护。

### ✅O5 **测试目前不适合作为稳定自动化门禁。**

纯单元测试保留在 `tests/` 并由 `python tools/run_tests.py` 统一发现和执行；依赖 `QApplication` 的测试移至 `tests/gui_integration/`，通过 `python tools/run_gui_tests.py` 在 offscreen Qt 平台显式运行。`pytest.ini` 限定默认发现范围为 `tests/` 下的 `test_*.py`，GUI 集成测试使用 `gui_test_*.py`，不会被默认单元测试收集。原 `test_real_app.py`、`test_langchange.py` 和 `test_translate.py` 的手动演示移至 `tools/gui_demos/`，且仅在直接运行时创建 GUI。当前仓库没有根目录 `test.py`。

### ✅O6 **文档和当前实现不一致。**

`README.md` 和 `README.en.md` 已按当前源码更新架构图、入口和启动命令、全局/任务/模块配置位置、模块目录及测试入口；移除旧 YAML 配置、旧 launcher 和已不存在目录的说明。

## 第三次审查

### ✅[中] 7-Zip 停止检查可能被持续输出阻塞

停止请求目前仅在 queue.Empty 分支检查；若 7-Zip 持续输出进度行，循环可能不会进入该分支，停止响应会延迟。位置：file_archiver.py

**修复状态：**已在读取每一行输出后立即检查 `stop_requested`，发现停止请求会立即终止 7-Zip 子进程并返回中断码。

### ✅[中] 插件包缺少压缩包大小和文件数量限制

虽然已有路径穿越、符号链接和可执行代码确认保护，但未限制解压前后的压缩包大小、解压后总大小或文件数量，可能被带来磁盘资源耗尽风险。位置：module_api.py

**修复状态：**已限制安装包 64 MB、解压文件数 2000、解压后总大小 512 MB，并添加超限回归测试。

### ✅[低] 停止等待会阻塞调用线程

TaskRunner.stop() 最长等待 30 秒并直接调用 thread.join()。若由 GUI 主线程调用，可能短暂冻结界面。位置：task_runner.py

**修复状态：**`stop()` 立即发出停止请求并由后台监督线程执行超时等待，不再阻塞调用线程；同时增加外部回调安全保护，避免 Qt 对象销毁后继续调用回调。

### ✅[安全] 已移除 LAN Web 监控

旧 Web 监控页面及其 Flask 服务已移除，改为使用共享口令认证和加密的局域网遥测广播。共享口令按用户选择明文保存在本机设置文件中，界面和文档均提示不要分享该文件。

### 当前目视已经发现的BUG

- ✅设置的框颜色不能覆盖一圈
- ✅颜色主题下执行按钮不能保持绿色
- 报错：
  [22:03:08] [INFO] [System] 全局设置加载完成 | debug_mode=True | language=zh_cn | theme=dark | max_parallel=4
  [22:03:09] [INFO] [System] 主题切换耗时 470.9ms — emit_signal=187.7ms | title_bar=1.9ms | qss=259.8ms | refresh_icons=12.9ms | finally=7.2ms
  [22:03:10] [INFO] [System] 主窗口构建完成 — 任务总数=4
  [22:03:10] [INFO] [System] 载入机器模板 — 8 个, path=machines.json
  qt.qpa.fonts: DirectWrite: CreateFontFaceFromHDC() failed (指示输入文件 (例如字体文件) 中的错误。) for QFontDef(Family="Fixedsys", stylename=Regular, pointsize=9, pixelsize=16, styleHint=5, weight=400, stretch=100, hintingPreference=0) LOGFONT("Fixedsys", lfWidth=0, lfHeight=-16) dpi=96
  qt.qpa.fonts: DirectWrite: CreateFontFaceFromHDC() failed (指示输入文件 (例如字体文件) 中的错误。) for QFontDef(Family="Fixedsys", stylename=Bold, pointsize=9, pixelsize=16, styleHint=5, weight=700, stretch=100, hintingPreference=0) LOGFONT("Fixedsys", lfWidth=0, lfHeight=-16) dpi=96
  [22:03:11] [INFO] [System] 应用启动完成 — 进入主事件循环
  [22:03:20] [INFO] [Operator] 托盘操作 — 点击退出菜单 (active_tasks=0)

- ✅悬浮窗口的硬盘在非容量模式下显示的图例名字不为C./D 等且没排序
- ✅总览界面的时时tick与任务时时不一致（总览行 tick 帧保留 HTML 富文本渲染以显示进度色块；进度口径补模块→文件夹回退，色块按任务状态着色）
- ✅导成exe文件后执行压缩会弹出cmd窗口（7z/rclone/powershell/wmic 子进程统一注入 CREATE_NO_WINDOW + 隐藏 STARTUPINFO，不再分配控制台黑窗）
- ✅优化：复制拷贝文件需要向压缩文件一样反馈进度，rclone应该有类似功能吧（rclone copy/copyto 增加 Popen 流式读取，`--stats 1s --stats-one-line` 解析统计行百分比，经回调驱动 tick 进度条与模块内进度上报；单文件成功提示不计入失败详情，密码照常脱敏；无回调时保留原 ERROR 级别一次性 run 路径）
- ✅安装模块后不能立马刷新任务的模块设置，保存也没有用，只有重启才能生效（任务设置页在刷新时比对注册表模块集合，安装/卸载后自动重建模块分组并回灌配置；模块变更回调同时刷新已缓存的任务视图）
- ✅悬浮窗执行进度的下方的数据是小数，这个只需要显示已完成模块就可以了（环下计数对模块完成数向下取整，不再显示模块内部分进度小数；模块口径优先、文件夹口径回退）
- ✅优化：被标记为跳过的任务行（超时跳过还是强制关闭后跳过），新一轮任务启动时直接删除上一轮整轮被跳过/无模块结果的文件夹条目数据，其余历史行保留、本轮新行在其后追加；不重排、不做视图隐藏
- 优化：下拉菜单和stuck tray 邮件的窗口圆角化
- ✅优化：载入界面使用圆角（启动画面开启透明背景，背景渐变与光晕裁剪到 18px 圆角路径内，补一圈淡色描边，四角透出桌面）
- ✅优化：mini模式下，导航栏透明度由0.1->0（迷你模式侧边导航 `_nav_opacity` 置 0.0 完全透明，标题栏仍保留 0.00；悬停/退出迷你模式时恢复 1.0）
- ✅bugfix：悬浮窗 mini 模式下更改主题颜色后配色滞后到鼠标进入才刷新（两处根因：① `StickyNavButton.set_theme` 原先只翻转深浅标记不重算样式，选中态不变时 `set_selected` 直接返回，背景/图标沿用旧调色板——改为 `set_theme` 内主动 `_apply_style()` + `_load_icon()`；② 主题变更的 mini 分支只调 `_apply_mini_chrome()`，跳过了刷新内容区/标题栏底色与文字色的 `_apply_border_style()`——改为先 `_apply_border_style()` 按新调色板刷新基础边框配色，再叠加迷你透明背景/弱边框/透明度）
- ✅优化，设置界面GUI优化
- ✅更新关于及帮助的描述，去除不是内置模块相关的描述

## 第四次审查（主题设置与整体架构）

> 审查日期：2026-11-26
> 范围：主题调色板 / 样式应用链、全局设置加载，以及应用和任务架构入口。

### 总体结论

GUI、任务控制、归档运行时、模型和扩展模块已有明确分层；`TaskController` 的专用组件拆分及归档执行组件化值得保留，不建议大规模重写。后续以修复设置一致性、继续主题迁移和减少重复配置逻辑为主。

### 一、设置行为与配置可靠性

#### ✅[中] `GlobalSettings` 并发默认值不一致

- **位置**：`src/models/settings.py` 的 `GlobalSettings.max_parallel_tasks` 和 `from_dict()`。
- **问题**：模型默认值为 `5`，但旧配置缺少该字段时反序列化得到 `1`，新旧配置行为不一致。
- **修复状态**：默认值已抽为 `_DEFAULT_MAX_PARALLEL_TASKS`，模型构造、反序列化共用；启动日志改为读取设置模型的实际值，并添加回归测试。

#### ✅[中] GUI 启动静默忽略全局设置加载错误

- **位置**：`src/main.py` 的 GUI 设置加载。
- **问题**：捕获所有异常后无日志地保留默认设置。非法枚举值、损坏 JSON 或 I/O 错误都会表现为“设置恢复默认”，且用户无法知道原因；后续保存可能覆盖原设置。
- **修复状态**：启动入口复用 `TaskConfigurationManager` 的设置加载和根节点校验；加载失败时记录原因、向用户显示回退提示并使用默认设置。增加损坏 JSON、非对象根节点的回归测试。按字段恢复部分有效配置仍可作为后续增强。

### 二、主题设置统一

#### ✅[中] “跟随系统”主题解析逻辑重复

- **位置**：`src/gui/main_window.py` 的 `_apply_global_settings()`；`src/gui/content/settings_tab.py` 的设置保存流程。
- **问题**：两处分别读取 Windows `AppsUseLightTheme` 并提供回退逻辑，容易产生行为差异。
- **修复状态**：统一为 `src/gui/theme.py` 的 `resolve_theme_mode()`；Windows 注册表读取、非 Windows 回退和读取失败回退由同一实现处理。系统主题变化的运行时监听仍是单独的后续增强项。

#### ✅[中] 强调色映射在设置页重复定义

- **位置**：`src/utils/theme_palette.py` 的 `_THEME_ACCENTS`；`src/gui/content/settings_tab.py` 的 `_refresh_theme_color_icons()`。
- **问题**：主题色值在调色板和设置页预览各维护一份，新增或修改颜色时可能不一致。
- **修复状态**：设置页预览改为读取 `palette_for()` 的 `accent` / `window` 令牌，并添加测试确保预览与实际调色板一致。

#### ✅[中] 部分状态颜色仍绕过主题令牌

- **位置示例**：`src/gui/main_window.py` 中传给状态栏的硬编码十六进制颜色；其他残留页面见 `docs/theme-and-styling.md` 的迁移状态。
- **问题**：硬编码状态色绕过 `current_colors()`，主题色或语义状态调整时需要在多个页面同步修改。
- **修复状态**：主窗口状态提示统一使用 `current_colors()` 的语义状态令牌；任务状态到令牌的映射由 `status_color_token()` 共享，避免继续从模型获取硬编码状态色。其他页面的颜色迁移仍按主题文档逐步处理。

#### ✅[低] `apply_style()` 的主题信号连接生命周期

- **位置**：`src/gui/styles/__init__.py` 的 `apply_style()`。
- **问题**：主题回调使用弱引用，但控件回收后信号仍持有回调；弱引用失效时直接返回，连接会残留。
- **修复状态**：控件销毁时通过 `destroyed` 信号断开主题刷新回调；增加接收者数量回归测试。文档中的自动断开说明与实现一致。

### 三、其他架构优化空间

#### ✅[低] 全局设置在启动时由多个对象分别加载

- **位置**：`src/main.py` 启动初始化；`src/controllers/task_controller.py` 初始化 `TaskConfigurationManager`。
- **观察**：GUI 启动阶段需要提前读取语言、主题和日志设置，任务控制器随后也维护设置快照。
- **修复状态**：GUI bootstrap 创建并加载单一 `TaskConfigurationManager`，将同一管理器和设置快照注入主窗口、任务控制器及全局设置页；后续显式 `get_global_settings()` 仍保留原有重载行为。

#### ✅[低] `main.py` 同时承载多种启动职责

- **位置**：`src/main.py`。
- **观察**：命令行分派、GUI 初始化、崩溃诊断、单实例检查和启动预热集中在入口模块。
- **修复状态**：GUI 启动编排移至 `src/gui/application.py`，进程崩溃/异常处理移至 `src/utils/crash_handlers.py`；`src/main.py` 只保留 CLI 入口与 GUI 的延迟分派，CLI 帮助仍不加载 Qt。

### 当前目视已经发现的BUG2

- ✅ frozen 版本中倒计时任务点击“直接运行”时任务卡片闪烁。`TasksView` 原先在每次状态变化时清空并重建任务卡片；现在对仍在当前分组中的任务原位更新 `TaskWidget`，仅在任务显示集合或分组发生变化时重建。增加状态切换复用卡片的回归测试。
- ✅当前运行TestAA， 显示已完成压缩，但是事实上图片并没有被处理

- ✅优化：GUI动画显示宽度会变，同时需要主题颜色
- ✅优化：添加一些html 支持的字符可以显示的颜表情
- ✅需要解决压缩图片失败的后续处理问题

### 当前需要优化

- ✅任务排序功能-任务组右键菜单：排序->按任务名/按创建时间/按状态
            - 任务行右键菜单，上移一行/下移一行
- ✅文件最大扫描数量设置范围为10-200
- ✅创建文件列表右键菜单：打开文件所在目录/优先处理/处理前暂停/此次跳过/恢复处理
- ✅添加新功能：- 文件列表左上角添加按钮：清空文件列表，排在筛选左边，主题等同日志界面上的清空按钮

- ✅单次运行任务时，循环运行按钮可用，点击后待此次任务完成后进入循环运行
- ✅总览界面更新
  - ✅每个条目上添加执行的文件夹及其当前执行的模块名称
  - ✅总览界面每个条目上进度条右上角添加当前处理的文件数量/总文件数量
  - ✅全局设置增加选项：总览按照任务名/创建时间/状态排序
- ✅任务运行状态图标闪烁只是里面图形变化，外面灰色圈不闪
- ✅文件列表序号只能显示两位数
- ✅任务右键菜单需要重新排序
  - ✅组右键：开始循环组，停止循环组，第一组；上移一组，下移一组，组内排序，第二组；重命名组，组内创建任务，在下方创建新组，删除组，第三组
  - ✅任务右键：立即运行，开始循环，立即停止，第一组；上移一行，下移一行，移动到组，第二组；重命名，创建副本，删除任务，第三组，
  - ✅注意上移下移是否能点要取决于该组当前排序
-✅上移一组下移一组不生效
- 创建文件列表右键菜单：
  - ✅打开文件夹所在目录（即文件夹上级文件夹）/优先处理（点击后，运行完当前文件夹后会处理该文件夹，之后会回到之前的下一个，回处理到这个之后会跳过）/处理前暂停（顺序运行到该文件夹后程序暂停）/此次跳过（此次该文件夹直接跳过，列表直接标记为此次不处理）/恢复处理（对应上一个按钮，取消跳过） 
  - 特别要求，如果点击已近运行完成或者正在运行的，除了打开文件夹目录可用之外其他的都不可点击，而如果点击了跳过某个未执行的文件夹，然后有点急立即运行，会取消跳过的状态
- ✅日志路径格式增加日文件夹，里面的每个日志增加时间戳，

## 第五次优化（任务运行性能与完成记录）

> 日期：2026-12-01
> 范围：任务文件夹扫描、运行数据推送、文件夹列表、完成记录持久化与分页界面。

### 一、任务扫描与文件夹列表

- ✅ 新增全局“串行扫描任务文件夹”开关，默认启用。启用时使用共享线程锁，确保同一时刻只有一个任务线程扫描文件夹；扫描结束立即释放锁，后续模块处理仍按“同时运行的任务数量”并行。关闭开关后允许多个任务同时扫描。
- ✅ 每个任务的扫描文件夹数量默认值调整为 50，范围限制为 10–99；任务配置、模板及旧配置读取使用相同默认值和范围。
- ✅ 新一轮任务启动时清空上一轮运行时文件夹列表及相关进度、统计和索引，避免旧记录持续累积在运行列表中。
- ✅ 修复批量推送文件夹新增和模块状态更新时，文件列表可能显示空白行或状态不更新的问题：界面按文件夹索引回查任务模型中的权威对象，并维护索引缓存。
- ✅ 文件列表的完成、失败、跳过统计按状态变化增量更新，避免频繁刷新时反复扫描全部文件夹。

### 二、任务运行数据统一推送

- ✅ Runner 的进度、模块进度通过线程安全队列合并，只保留最新进度，并合并重复的跨线程唤醒。
- ✅ 文件夹、进度等 UI 更新由 `TaskRunReporter` 在 Qt 所属线程批量派发；更新定时器以约 33 ms 间隔合并短时间内的变更，供总览和文件列表统一消费。
- ✅ 统计数据更新通过统一信号通知界面刷新，避免各页面分别轮询或重复读取运行状态。

### 三、每任务完成记录

- ✅ 在任务详情页新增“完成记录”页，记录实际执行过的文件夹；完整跳过、未执行的文件夹不写入。任务删除时同步清理该任务的记录。
- ✅ 每个任务独立保存完成记录；全局保留数量默认 100 行，设置范围为 0–200。超出数量时删除最旧记录，设为 0 时不保存。
- ✅ 批次以 A–Z 循环标记，批次内文件夹增加序号（如 `A-1`）；批次总结行记录本批次开始和结束时间。
- ✅ 文件夹总结改为逐模块显示执行结果，例如“模块A：pass, 模块B：跳过”。完成记录使用同目录临时文件和原子替换写入。
- ✅ 完成记录按当前表格可用高度动态计算每页行数，关闭水平和垂直滚动条；工具栏显示当前记录范围和总数，例如 `18-36/51`。
- ✅ 完成记录页采用手动刷新；处于其他页面时记录更新只标记为过期，重新显示页面时刷新并定位最新页。
- ✅ 兼容旧完成记录：读取时补齐批次序号，并可根据旧记录补齐批次总结的时间范围。

### 四、设置与可靠性

- ✅ 修复已完成任务保留数量设置为 0 时仍被默认值覆盖的问题，使 0 按“不限制”处理。
- ✅ 英文翻译源与 `en_us.qm` 已更新，包含新增设置项、完成记录页及分页范围文本。

### 五、验证

- ✅ 完成记录存储与全局设置测试：11 项通过。
- ✅ 完成记录分页界面测试：3 项通过。
- ✅ 任务控制器完成记录生成测试：2 项通过。
- ✅ 文件扫描、任务生命周期及归档相关测试：34 项通过。
- ✅ 修改文件 Python 语法检查及 `git diff --check` 通过。
  
## 第五次优化（任务运行性能与完成记录）

> 日期：2026-12-09
> 范围：任务文件夹扫描、运行数据推送、文件夹列表、完成记录持久化与分页界面。

### 一、GUI

- ✅全局设置增加的快捷键需要在侧边栏增加导航
- 设置上方增加账号管控