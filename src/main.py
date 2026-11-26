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
import signal
import faulthandler
import atexit
from pathlib import Path

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

SRC_PATH = os.path.join(PROJECT_ROOT, 'src')
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)

from src.utils.path_utils import MACHINES_CONFIG_PATH
from src.utils.path_utils import get_resources_dir, get_config_path

APP_USER_MODEL_ID = "Yingest.AutoArchiveManager.GUI"


def _set_windows_app_user_model_id():
    """声明已注册快捷方式对应的 Windows AppUserModelID。

    AUMID 用于任务栏分组，不负责直接加载图标；窗口图标仍由
    QApplication/QWindow 提供，打包程序也可回退到 exe 图标。
    未注册该 AUMID 时不声明，避免将开发进程归入未知应用分组。
    """
    if sys.platform != "win32":
        return
    try:
        import winreg
        key_path = r"Software\Classes\AppUserModelId\%s" % APP_USER_MODEL_ID
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path):
            pass
    except OSError:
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


def _set_app_font(app):
    """设置应用默认字体，避免继承 Windows 失效的 Fixedsys 系统字体。"""
    if sys.platform != "win32":
        return

    try:
        from PySide6.QtGui import QFont, QFontDatabase

        families = set(QFontDatabase.families())
        preferred = next(
            (name for name in ("Microsoft YaHei", "Microsoft YaHei UI",
                               "Segoe UI", "Noto Sans CJK SC")
             if name in families),
            "Segoe UI",
        )
        font = QFont(preferred)
        font.setPointSize(9)
        font.setStyleStrategy(QFont.PreferDefault)
        app.setFont(font)
    except Exception:
        pass


_crash_faulthandler_file = None


def _install_fault_handlers():
    """
    安装崩溃诊断设施 —— 确保不管程序怎么死，日志里都能留下线索。

    覆盖场景:
    1. C 层崩溃 (segfault / PySide6 非法内存访问) → faulthandler 写入独立 crash 文件
    2. Python 未捕获异常 → sys.excepthook 写入 App 日志
    3. 任务管理器 / taskkill / Ctrl+C → signal handler 写入 App 日志
    4. 正常退出 → atexit 写入 App 日志
    """
    global _crash_faulthandler_file

    import logging
    from src.utils.path_utils import get_logs_dir

    logger = logging.getLogger()

    crash_file_path = get_logs_dir() / f'crash_{os.getpid()}.log'
    try:
        _crash_faulthandler_file = open(str(crash_file_path),
                                        'a',
                                        encoding='utf-8')
        faulthandler.enable(file=_crash_faulthandler_file, all_threads=True)
        logger.info("[System] 诊断设施已安装 — faulthandler→%s", crash_file_path.name)
    except Exception as _e:
        logger.warning("[System] faulthandler 安装失败: %s", _e)

    _original_excepthook = sys.excepthook

    def _excepthook(exc_type, exc_value, exc_tb):
        logger.error(
            "[System] ❌ 未捕获异常 — %s: %s\n%s", exc_type.__name__, exc_value,
            ''.join(traceback.format_exception(exc_type, exc_value, exc_tb)))
        try:
            for h in logger.handlers:
                h.flush()
        except Exception:
            pass
        if _original_excepthook is not None:
            _original_excepthook(exc_type, exc_value, exc_tb)

    sys.excepthook = _excepthook

    def _sigterm_handler(signum, frame):
        logger.warning(
            "[System] ⚠️ 收到终止信号 (signum=%s) — 可能被任务管理器/taskkill 强制结束", signum)
        try:
            for h in logger.handlers:
                h.flush()
        except Exception:
            pass
        sys.exit(128 + signum)

    def _sigint_handler(signum, frame):
        logger.warning("[System] ⚠️ 收到 SIGINT (Ctrl+C, signum=%s)", signum)
        try:
            for h in logger.handlers:
                h.flush()
        except Exception:
            pass
        sys.exit(128 + signum)

    try:
        signal.signal(signal.SIGTERM, _sigterm_handler)
    except Exception as _e:
        logger.debug("SIGTERM 注册失败: %s", _e)

    try:
        signal.signal(signal.SIGINT, _sigint_handler)
    except Exception as _e:
        logger.debug("SIGINT 注册失败: %s", _e)

    def _atexit_handler():
        try:
            logger.info("[System] 程序正常退出 — PID=%s", os.getpid())
            for h in logger.handlers:
                h.flush()
        except Exception:
            pass

    atexit.register(_atexit_handler)


def _load_saved_task_config(task_name: str):
    """
    根据任务名称加载已保存的 TaskConfig 和机器列表。
    """
    from src.controllers.task_store import TaskStore

    task_config = TaskStore().load_config(task_name)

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
    configure_logging(debug=False)
    _install_fault_handlers()

    try:
        from src.core.archive_manager import LogArchiveManager

        task_config, _ = _load_saved_task_config(task_name)

        from src.controllers.task_configuration_manager import (
            TaskConfigurationManager)
        if not TaskConfigurationManager.validate_task_config(task_config):
            print(f"错误: 任务 [{task_name}] 配置无效 — 源目录为空或不存在, "
                  f"或启用模块的参数不合法。")
            print(f"      源目录: {task_config.directory or '(未配置)'}")
            sys.exit(1)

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
        from PySide6.QtCore import Qt, QSharedMemory, QCoreApplication
    except ImportError:
        print("Error: PySide6 is not installed.")
        sys.exit(1)

    from src.utils.logger import configure_logging
    from src.utils.path_utils import get_resources_dir
    from src.utils.performance_profiler import profiler
    from src.utils.user_operation_logger import operation_logger
    import logging
    configure_logging(debug=False)
    _install_fault_handlers()

    logging.getLogger().info("[System] ════软件启动 | PID=%s════", os.getpid())

    operation_logger.log_dbg("日志系统初始化完成")
    profiler.info("configure_logging Done")

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    _set_windows_app_user_model_id()

    app = QApplication(sys.argv)
    app.setApplicationName("Auto Archive Manager")
    app.setOrganizationName("Yingest")
    app.setStyle("Fusion")
    _set_app_font(app)

    _set_app_icon(app)

    profiler.info("QApplication Created")

    # ========== 启动画面 ==========
    from src.gui.splash_screen import SplashScreen
    svg_path = get_resources_dir() / "icons" / "archive_Yingest.svg"
    splash = SplashScreen(svg_path=svg_path if svg_path.exists() else None)
    splash.show()
    app.processEvents()

    def step(msg: str, progress: int):
        splash.show_message(msg, progress)
        app.processEvents()

    step("Initializing global settings...", 4)

    from src.controllers.task_configuration_manager import (
        TaskConfigurationManager)
    from src.controllers.task_controller import TaskController
    from src.utils.translator import init_default_translator, tr
    from src.core.core_Modules import ModuleRegistry
    from src.utils.logger import update_root_logging_level

    settings_manager = TaskConfigurationManager()
    global_settings = settings_manager.load_global_settings()
    if settings_manager.last_load_error is not None:
        QMessageBox.warning(
            None,
            "全局设置加载失败",
            "全局设置文件无法读取，当前将使用默认设置。"
            "详细原因已记录到日志，请检查 settings.json。")

    operation_logger.set_enabled(getattr(global_settings, 'debug_mode', False))
    update_root_logging_level(getattr(global_settings, 'debug_mode', False))

    import logging as _logging
    _logging.getLogger().info(
        "[System] 全局设置加载完成 | debug_mode=%s | language=%s | theme=%s | max_parallel=%s",
        getattr(global_settings, 'debug_mode', False),
        global_settings.language.value, global_settings.theme.value,
        global_settings.max_parallel_tasks)

    step("Loading translations...", 8)

    with profiler.trace_block("加载翻译 init_default_translator"):
        init_default_translator(global_settings.language.value)

    step("Initializing application...", 12)

    APP_INSTANCE_KEY = "AutoArchiveManager_Yingest_SingleInstance"
    shared_mem = QSharedMemory(APP_INSTANCE_KEY)

    if shared_mem.attach():
        splash.close()
        QMessageBox.critical(
            None,
            QCoreApplication.translate("Main", "程序已在运行"),
            QCoreApplication.translate("Main", "检测到该软件正在运行。\n"
                                       "本程序不支持多开，请先关闭已运行的程序。"),
            QMessageBox.Ok,
        )
        sys.exit(1)

    if not shared_mem.create(1):
        splash.close()
        err_msg = QCoreApplication.translate(
            "Main", "无法创建单实例锁 (错误码: %1)。\n"
            "如果程序确实未运行，请尝试删除残留的锁文件或重启电脑。").replace("%1",
                                                   str(shared_mem.error()))
        QMessageBox.critical(
            None,
            QCoreApplication.translate("Main", "启动失败"),
            err_msg,
            QMessageBox.Ok,
        )
        sys.exit(1)

    step("Discovering core modules...", 20)

    with profiler.trace_block("模块发现 ModuleRegistry.discover()"):
        ModuleRegistry().discover()

    step("Building main window...", 30)

    from src.gui.main_window import MainWindow

    with profiler.trace_block("MainWindow 构建"):
        cfg = str(MACHINES_CONFIG_PATH)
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
    window.apply_startup_behavior()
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


def main():
    try:
        # 无命令行参数 → GUI 模式；有参数（如 -n"任务名"、-h）→ 命令行模式
        if len(sys.argv) <= 1:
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
