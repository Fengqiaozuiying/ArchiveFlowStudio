# src/main.py
"""
Auto Archive Manager - 主入口

统一启动器 - 支持命令行模式和GUI模式
- 命令行模式: -n <任务名称> 执行已保存的任务
- GUI模式:   双击运行时启动可视化界面
"""

import os
import sys
import argparse
import time
import traceback
import json
from pathlib import Path

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

SRC_PATH = os.path.join(PROJECT_ROOT, 'src')
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)


def _add_user_libs_to_path():
    resource_roots = []
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).parent
        for candidate in [
                base / "resources",
                base / "_internal" / "resources",
                Path(getattr(sys, "_MEIPASS", base)) / "resources",
        ]:
            if candidate.exists():
                resource_roots.append(candidate)
                break
        else:
            resource_roots.append(base / "resources")
    else:
        resource_roots.append(
            Path(__file__).resolve().parents[1] / "resources")

    for root in resource_roots:
        for folder in ("Lib", "Modules"):
            target = root / folder
            if not target.exists():
                continue
            target_str = str(target)
            if target_str not in sys.path:
                sys.path.insert(0, target_str)
            for item in target.iterdir():
                if item.is_dir() and not item.name.endswith(".dist-info"):
                    sub = str(item)
                    if sub not in sys.path:
                        sys.path.insert(0, sub)


_add_user_libs_to_path()

from src.utils.path_utils import MACHINES_CONFIG_PATH
from src.utils.path_utils import get_resources_dir, get_config_path

APP_USER_MODEL_ID = "Yingest.AutoArchiveManager.GUI"


def _set_windows_app_user_model_id():
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            APP_USER_MODEL_ID)
    except Exception:
        pass


def _set_app_icon(app):
    try:
        from PySide6.QtGui import QIcon

        icons_dir = get_resources_dir() / "icons"
        ico_path = icons_dir / "app_icon.ico"
        if ico_path.exists():
            icon = QIcon(str(ico_path))
            app.setWindowIcon(icon)
            app.setProperty("appIconPath", str(ico_path))
    except Exception:
        pass


def _load_saved_task_config(task_name: str):
    """
    根据任务名称加载已保存的 TaskConfig 和机器列表。
    """
    from src.models.task import TaskConfig

    task_dir = get_config_path("tasks").parent / "tasks"
    if not task_dir.exists():
        raise FileNotFoundError(f"任务目录不存在: {task_dir}")

    from src.controllers.task_controller import TaskController
    safe_name = TaskController._safe_task_filename(task_name)
    task_path = task_dir / f"{safe_name}.json"

    if not task_path.exists():
        available = [p.stem for p in task_dir.glob("*.json")]
        raise FileNotFoundError(f"任务 '{task_name}' 不存在。可用任务: {available}")

    data = json.loads(task_path.read_text(encoding="utf-8"))
    task_config = TaskConfig.from_dict(data)

    machines_path = get_config_path("machines.json")
    machines = []
    if machines_path.exists():
        machines_data = json.loads(machines_path.read_text(encoding="utf-8"))
        templates = machines_data.get("templates", machines_data)
        if isinstance(templates, dict):
            machines = [{
                "machine": name,
                **template
            } for name, template in templates.items()]

    return task_config, machines


def run_command_line_mode(task_name: str):
    """
    命令行模式 - 执行已保存的任务
    """
    print("""
    -<-<-<-<                                >->->->-  
  ->->->->    Auto Archive Tool is RUNNING    <-<-<-<-
    -<-<-<-<                  -- by Yingest >->->->-
    """)

    from src.utils.logger import configure_logging
    from src.utils.constants import LOG_DIR_NAME
    from src.utils.path_utils import get_project_root
    configure_logging(get_project_root() / LOG_DIR_NAME, debug=False)

    try:
        from src.core.archive_manager import LogArchiveManager

        task_config, _ = _load_saved_task_config(task_name)

        with LogArchiveManager(task_config) as lam:
            lam.run()
    except FileNotFoundError as e:
        print(f"错误: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n任务被用户中断")
        sys.exit(0)
    except Exception as e:
        print(f"错误: {e}")
        traceback.print_exc()
        time.sleep(5)
        sys.exit(1)


def run_gui_mode():
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        from PySide6.QtCore import Qt, QSharedMemory
    except ImportError:
        print("错误: 未安装PySide6，请运行: pip install PySide6")
        sys.exit(1)

    from src.utils.logger import configure_logging
    from src.utils.constants import LOG_DIR_NAME
    from src.utils.path_utils import get_project_root
    from src.utils.performance_profiler import profiler
    from src.utils.user_operation_logger import operation_logger
    configure_logging(get_project_root() / LOG_DIR_NAME, debug=False)

    _root = operation_logger._logger
    _root.info("════════════════════════════════════════════════════════════")
    _root.info("  新启动 | PID=%s | args=%s", os.getpid(), sys.argv[1:])
    _root.info("════════════════════════════════════════════════════════════")

    operation_logger.log_dbg("日志系统初始化完成")
    profiler.info("configure_logging 完成")

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    _set_windows_app_user_model_id()

    app = QApplication(sys.argv)
    app.setApplicationName("Auto Archive Manager")
    app.setOrganizationName("Yingest")
    app.setStyle("Fusion")

    _set_app_icon(app)

    profiler.info("QApplication 创建完成")

    # ========== 启动画面 ==========
    from src.gui.splash_screen import SplashScreen
    svg_path = get_resources_dir() / "icons" / "archive_Yingest.svg"
    splash = SplashScreen(svg_path=svg_path if svg_path.exists() else None)
    splash.show()
    app.processEvents()

    def step(msg: str, progress: int):
        splash.show_message(msg, progress)
        app.processEvents()

    step("Initializing application...", 4)

    APP_INSTANCE_KEY = "AutoArchiveManager_Yingest_SingleInstance"
    shared_mem = QSharedMemory(APP_INSTANCE_KEY)

    if shared_mem.attach():
        splash.close()
        QMessageBox.critical(
            None,
            "程序已在运行",
            "检测到该软件正在运行。\n\n本程序不支持多开，请先关闭已运行的程序。",
            QMessageBox.Ok,
        )
        sys.exit(1)

    if not shared_mem.create(1):
        splash.close()
        QMessageBox.critical(
            None,
            "启动失败",
            f"无法创建单实例锁 (错误码: {shared_mem.error()})。\n\n如果程序确实未运行，请尝试删除残留的锁文件或重启电脑。",
            QMessageBox.Ok,
        )
        sys.exit(1)

    step("Discovering core modules...", 8)

    from src.controllers.task_controller import TaskController
    from src.utils.translator import init_default_translator
    from src.core.core_Modules import ModuleRegistry

    with profiler.trace_block("模块发现 ModuleRegistry.discover()"):
        ModuleRegistry().discover()

    step("Loading task configuration...", 12)

    cfg = str(MACHINES_CONFIG_PATH)
    with profiler.trace_block("TaskController 创建"):
        temp_controller = TaskController(cfg)

    step("Initializing global settings...", 14)

    with profiler.trace_block("加载全局设置 get_global_settings"):
        global_settings = temp_controller.get_global_settings()

    operation_logger.set_enabled(getattr(global_settings, 'debug_mode', False))
    operation_logger.log_dbg(
        "全局设置加载完成",
        f"debug_mode={getattr(global_settings, 'debug_mode', False)} | language={global_settings.language.value} | theme={global_settings.theme.value} | max_parallel={getattr(global_settings, 'max_parallel_tasks', 1)}"
    )

    step("Loading translations...", 16)

    with profiler.trace_block("加载翻译 init_default_translator"):
        init_default_translator(global_settings.language.value)

    step("Building main window...", 18)

    from src.gui.main_window import MainWindow

    with profiler.trace_block("MainWindow 构建"):
        window = MainWindow(cfg, global_settings=global_settings)

    step("Preparing task views...", 50)

    all_tasks = window.content.task_controller.get_all_tasks()
    task_ids = list(all_tasks.keys())
    total_tasks = len(task_ids)
    operation_logger.log_dbg("主窗口构建完成", f"任务总数={total_tasks}")

    if total_tasks > 0:
        step(f"Warming up task views (0/{total_tasks})...", 50)

        def _warmup_progress(current: int, total: int):
            pct = 50 + int((current / total) * 42)
            step(f"Warming up task views ({current}/{total})...", pct)

        with profiler.trace_block(f"TaskView warmup — {total_tasks} 个"):
            window.content.warmup_tasks(task_ids,
                                        progress_callback=_warmup_progress)

    step("Starting up...", 95)

    profiler.info("▶ window.show() 调用")
    window.show()
    profiler.info("▶ splash.close() 调用")
    splash.close()
    profiler.info("▶ 进入 app.exec() — 事件循环启动")

    operation_logger.log_app_start()

    sys.exit(app.exec())


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Auto Archive Manager - 文件压缩与清理工具", add_help=False)
    parser.add_argument("-n", "--name", help="已保存的任务名称")
    parser.add_argument("-h", "--help", action="store_true", help="显示帮助信息")
    return parser.parse_args()


def is_gui_mode() -> bool:
    if len(sys.argv) > 1:
        args = sys.argv[1:]
        if "-h" in args or "--help" in args:
            return False
        return False
    return True


def main():
    try:
        if is_gui_mode():
            run_gui_mode()
        else:
            args = parse_arguments()

            if args.help or (not args.name):
                print("""
Auto Archive Manager - 命令行模式

用法:
    python main.py -n"任务名称"

选项:
    -n, --name      已保存的任务名称
    -h, --help      显示帮助信息

示例:
    python main.py -n"每周备份"
    python main.py -h
""")
                return

            run_command_line_mode(args.name)

    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
        sys.exit(0)
    except Exception as e:
        print(f"程序执行失败: {e}")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
