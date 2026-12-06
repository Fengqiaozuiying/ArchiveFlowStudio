"""GUI application bootstrap and startup orchestration."""

import logging
import os
import sys

from src.utils.crash_handlers import install_fault_handlers, set_monitor_task_controller
from src.utils.constants import APP_NAME
from src.utils.path_utils import MACHINES_CONFIG_PATH, get_resources_dir

APP_USER_MODEL_ID = "Yingest.AutoArchiveManager.GUI"


def _set_windows_app_user_model_id():
    """Set the registered Windows AppUserModelID for taskbar grouping."""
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

        ico_path = get_resources_dir() / "icons" / "app_icon.ico"
        if ico_path.exists():
            icon = QIcon(str(ico_path))
            app.setWindowIcon(icon)
            app.setProperty("appIconPath", str(ico_path))
    except Exception:
        pass


def _set_app_font(app):
    """Set a usable Windows UI font instead of inheriting Fixedsys."""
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


def run_gui_application():
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        from PySide6.QtCore import Qt, QSharedMemory, QCoreApplication
    except ImportError:
        print("Error: PySide6 is not installed.")
        sys.exit(1)

    from src.utils.logger import configure_logging
    from src.utils.performance_profiler import profiler
    from src.utils.user_operation_logger import operation_logger
    configure_logging(debug=False)
    install_fault_handlers()

    logging.getLogger().info("[System] ════软件启动 | PID=%s════", os.getpid())
    operation_logger.log_dbg("日志系统初始化完成")
    profiler.info("configure_logging Done")

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    _set_windows_app_user_model_id()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Yingest")
    app.setStyle("Fusion")
    _set_app_font(app)
    _set_app_icon(app)
    profiler.info("QApplication Created")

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
    from src.utils.translator import init_default_translator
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

    operation_logger.set_enabled(getattr(global_settings, "debug_mode", False))
    update_root_logging_level(getattr(global_settings, "debug_mode", False))
    logging.getLogger().info(
        "[System] 全局设置加载完成 | debug_mode=%s | language=%s | theme=%s | max_parallel=%s",
        getattr(global_settings, "debug_mode", False),
        global_settings.language.value, global_settings.theme.value,
        global_settings.max_parallel_tasks)

    step("Loading translations...", 8)

    with profiler.trace_block("加载翻译 init_default_translator"):
        init_default_translator(global_settings.language.value)

    step("Initializing application...", 12)

    app_instance_key = "AutoArchiveManager_Yingest_SingleInstance"
    shared_mem = QSharedMemory(app_instance_key)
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
            "如果程序确实未运行，请尝试删除残留的锁文件或重启电脑。").replace(
                "%1", str(shared_mem.error()))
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
        window = MainWindow(
            str(MACHINES_CONFIG_PATH),
            configuration_manager=settings_manager)

    set_monitor_task_controller(window.content.task_controller)

    step("Preparing task views...", 50)
    all_tasks = window.content.task_controller.get_all_tasks()
    task_ids = list(all_tasks.keys())
    total_tasks = len(task_ids)
    operation_logger.log_dbg("主窗口构建完成", f"任务总数={total_tasks}")

    if total_tasks > 0:
        step(f"Warming up task views (0/{total_tasks})...", 50)

        def warmup_progress(current: int, total: int):
            pct = 50 + int((current / total) * 42)
            step(f"Warming up task views ({current}/{total})...", pct)

        with profiler.trace_block(f"TaskView warmup — {total_tasks} 个"):
            window.content.warmup_tasks(
                task_ids, progress_callback=warmup_progress)

    step("Starting up...", 95)
    profiler.info("▶ window.show() 调用")
    window.show()
    window.apply_startup_behavior()
    profiler.info("▶ splash.close() 调用")
    splash.close()
    window.schedule_startup_task_config_upgrade_summary()
    profiler.info("▶ 进入 app.exec() — 事件循环启动")
    operation_logger.log_app_start()

    sys.exit(app.exec())



