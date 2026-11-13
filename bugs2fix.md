# LogFiles_Auto_CleanZip — 代码审查问题清单

> 生成时间：2026-11-13
> 审查范围：src/ 下全部核心模块、控制器、数据模型

---

## 一、致命问题 (Critical) — 必须优先修复

### C1. `main.py` — `is_gui_mode()` 逻辑完全冗余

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

### C2. `archive_manager.py` — 锁文件竞争条件

- **位置**: `src/core/archive_manager.py:430-449`
- **问题**: 在 `__enter__` 中先 `os.path.exists()` 检查锁文件，再尝试 `open()` 创建。两个进程可能同时检测到锁文件不存在，然后同时进入。这是经典的 TOCTOU (Time-of-Check to Time-of-Use) 竞态。
- **修复**: 用文件锁替代，或使用 `os.open(path, os.O_CREAT | os.O_EXCL)` 原子创建，若抛出 `FileExistsError` 则说明有另一个实例已在运行。

---

### C3. `file_archiver.py` — 7-Zip 子进程阻塞期间无法响应停止请求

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

## 二、严重问题 (High) — 尽快修复

### H1. `task_runner.py` — `stop()` 同时设置暂停标志造成状态冲突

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

### H3. `task_controller.py` — COMPLETED 状态进度修正逻辑语义错误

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

### H4. `task_controller.py` — 暂停/停止状态机分散维护

- **位置**: `task_runner.py` + `task_controller.py` + `task.py`
- **问题**: 暂停/停止状态散落在三处维护：
  - `TaskRunner`: `_pause_flag`, `_resume_event`, `_pause_ack`, `_stop_event`
  - `TaskInfo`: `pause_requested`, `stop_requested`
  - `TaskStatus` 枚举: PAUSING, WAITING_RESUME, STOPPING
  三者之间没有统一的状态转换验证，容易出现不一致（例如 `pause_requested=True` 但实际 `TaskRunner` 并没有发出暂停请求）。
- **修复**: 考虑引入单一的状态管理器，或在 `TaskController.update_status` 中集中维护所有状态字段的一致性。

---

### H5. `module_api.py` — 全局缓存无线程安全保护

- **位置**: `src/core/core_Modules/module_api.py:139, 183-194`
- **问题**: `ModuleRegistry._global_cache` 和 `_global_loaded` 是类级变量（全局共享），`discover()` 中的读写和 `invalidate_cache()` 的清空之间没有锁保护。如果 GUI 线程（模块安装/卸载）和命令行线程（任务执行）同时访问，可能读到半写状态的缓存。
- **修复**: 加 `threading.Lock` 保护全局缓存访问。

---

### H6. `archive_manager.py` — `_report_progress` 共享字段无锁

- **位置**: `src/core/archive_manager.py:613-617`
- **问题**: `self._progress_current += 1` 使用普通整数自增，在 CPython 中因 GIL 保护通常安全，但如果未来加入并发文件夹处理逻辑就会出问题。目前串行执行暂时安全，但属于"埋雷"。
- **修复**: 用 `threading.Lock` 或至少在注释里声明"必须在单线程调用"。

---

## 三、死代码 (Dead Code) — 可直接移除

### D1. `enums.py` — `FolderStatus` 和 `ArchiveStatus` 未被任何地方使用

- **位置**: `src/models/enums.py:130-176`
- **证据**: 全项目 grep 只在 enums.py 自身和 `__init__.py` 导出处出现，没有业务逻辑引用。
- **建议**: 直接删除。如果后续确实需要文件夹/压缩状态追踪，用现有的 `FolderOverallStatus` 或新增的专用枚举。

---

### D2. `task_runner.py` — `_create_save_file_handler()` 从未被调用

- **位置**: `src/controllers/task_runner.py:409-441`
- **问题**: 定义了一个为指定 `save_path` 创建额外日志 handler 的方法，但 `TaskRunner.run()` 中实际使用的是 `create_task_log_handler()`，从未调用这个方法。
- **建议**: 删除；或者如果原本计划实现自定义日志路径功能，在 `TaskConfig` 中加 `log_save_path` 并接上调用。

---

### D3. `task.py` — `TaskInfo.to_dict()` 从未被外部调用

- **位置**: `src/models/task.py:330-346`
- **证据**: grep `TaskInfo.*to_dict` 只有定义处。内部 `f.to_dict()` 调用的是 `FolderInfo.to_dict()`，`self.stats.to_dict()` 是 `FolderStats.to_dict()`。
- **建议**: 删除，或者如果 Web 监控服务需要序列化整个 TaskInfo 时使用（目前 web_server 手动拼装了字典）。

---

### D4. `archive_manager.py` — 注释掉的代码块

- **位置**: `src/core/archive_manager.py:573-576`
- **代码**:
  ```python
  # save_depth = int(archive_mod.get("save_depth", 1))
  # arc_dir_str = archive_mod.get("target_directory")
  # arc_directory = Path(arc_dir_str) if arc_dir_str else None
  ```
- **建议**: 删除。这些变量是曾经设计残留，现在由 `file_archiver.py` 内部从 settings 读取。

---

## 四、架构优化建议 (Optimizations)

### O1. 统一 stop/pause 控制流

当前 `TaskRunner` 和 `LogArchiveManager` 都各自维护一套 stop/pause 事件，`ModuleContext` 又有独立的动画停止事件。建议：
- 把停止/暂停信号统一下沉到一个 `ControlEvent` 对象
- 各模块通过 `manager.control.stop_requested` / `manager.control.pause_requested` 来查询
- 避免 `stop()` 中要手动操作 `lam.interrupted = True`、`lam.stop_event = ...` 等多处赋值

---

### O2. `file_handler.py` 的 `_cc_lookup` 职责过重

- **位置**: `src/core/core_Modules/file_handler.py:500+`
- **问题**: 一个递归函数同时负责路径遍历、正则匹配、任务更新、标记文件写入、异常处理。超过 80 行且内部有 6 层嵌套。
- **建议**: 拆分为：
  1. `_traverse_directory()` — 纯递归遍历 yielding 文件/目录
  2. `_match_tasks()` — 对单路径匹配所有任务
  3. `_apply_match()` — 对匹配到的路径执行标记/更新

---

### O3. `file_handler.py` 时间戳键可能覆盖历史记录

- **问题**: 代码中使用时间戳作为字典键（`{timestamp_str: file_path}` 模式），同一天内同一文件的多次处理记录会互相覆盖，导致历史追溯丢失。
- **修复**: 使用复合键 `(timestamp, filepath)` 或改用 list 存储。

---

### O4. `task_controller.py` 硬编码配置文件路径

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

### O5. `ModuleRegistry.discover()` 全局缓存与实例状态分离不彻底

- **问题**: `discover()` 从全局缓存恢复时只拷贝了 `_modules` 和 `_loaded_order`，但没有拷贝其他可能的实例状态（比如 `_loaded_modules`、已调用的 discover 次数等）。如果有人在实例上调用了 `invalidate_cache()` 但忘了重建，缓存不一致的风险依然存在。
- **建议**: 彻底把 `ModuleRegistry` 做成无状态的工厂类，或做成单例。

---

### O6. 缺少任务取消/超时的整体策略

- **现状**: 暂停和停止是合作式的，各模块自行检查中断标志。但如果某个第三方模块忘了检查，整个任务就"死"了——GUI 显示 STOPPING 但线程永远不退出。
- **建议**: 在 `TaskRunner.stop()` 中引入**硬超时兜底**：发出合作式停止请求后，若 N 秒后线程仍未结束，打 Error 日志并调用 `thread.join(timeout)`，超时则强制 kill（虽然 Python 无法 kill 线程，但至少要标记状态为 INTERRUPTED 并释放资源）。

---

### O7. `main.py` 启动流程中模块发现了两次

- **位置**: `run_gui_mode()` L265 和 `archive_manager.run()` L761
- **问题**: GUI 启动时 `ModuleRegistry().discover()` 做了一次模块发现，任务运行时 `LogArchiveManager.run()` 内部又 `ModuleRegistry().discover()` 一次。虽然有全局缓存保护不产生实际开销，但设计上重复。
- **建议**: 把模块发现下沉到 `TaskController.__init__` 或全局应用初始化，`LogArchiveManager` 直接从缓存获取。

---

## 五、优先级修复路线图

| 阶段 | 问题编号 | 说明 |
|------|----------|------|
| **P0 立即** | C2, C4 | 锁文件竞态可能导致多实例同时处理同一目录；备份后删备份是逻辑硬伤 |
| **P1 本周** | C1, C3, H1 | GUI 判断逻辑要清晰；7-Zip 长任务停止响应；stop 方法清理 |
| **P2 下个迭代** | H2, H3, H5, H6 | is_renamed Bug、进度修正语义、缓存线程安全 |
| **P3 随时可做** | D1~D4 | 纯死代码删除，不影响功能 |
| **P4 长期重构** | O1~O7 | 架构优化，按团队精力选择性推进 |

---

## 六、项目亮点（值得保留的设计）

1. **合作式暂停/停止**: 避免硬中断导致资源泄漏，设计理念正确
2. **插件化模块系统**: `ModuleDefinition` + `ModuleRegistry` + `settings` dataclass，扩展新模块零侵入
3. **ModuleContext 统一输出通道**: log / tick / store_log / status 四通道分离，CLI + GUI 后端统一
4. **11 种 TaskStatus 状态机**: 覆盖空闲/队列/倒计时/运行/暂停/停止/终态全场景，UI 能精准反馈
5. **结构化日志 + 进度动画**: tick 线程 0.15s 恒定帧率渲染，避免高频调用阻塞主线程
6. **并行任务队列调度**: max_parallel_tasks 控制并发，队列 + 执行槽位模型清晰
7. **7-Zip 返回码深入解析**: 不仅解析标准码，还识别 Windows SEH 异常码并给出提示，运维体验好