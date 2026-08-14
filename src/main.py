# src/main.py
"""
Auto Archive Manager - 主入口

统一启动器 - 支持命令行模式和GUI模式
- 命令行模式: 带参数运行时使用原LAM_Launcher功能
- GUI模式: 双击运行时启动可视化界面
"""

import os
import sys
import argparse
import time
import traceback
from pathlib import Path

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 添加 src 目录到路径
SRC_PATH = os.path.join(PROJECT_ROOT, 'src')
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)

# 添加 Modules 目录到路径
MODULES_PATH = os.path.join(PROJECT_ROOT, 'Modules')
if os.path.exists(MODULES_PATH) and MODULES_PATH not in sys.path:
    sys.path.insert(0, MODULES_PATH)

# 导入路径工具
from src.utils.path_utils import MACHINES_CONFIG_PATH
from src.utils.path_utils import get_resources_dir


def _set_app_icon(app):
    """
    设置应用程序图标（任务栏、窗口等）
    
    Args:
        app: QApplication 实例
    """
    try:
        from PySide6.QtGui import QIcon, QPixmap, QPainter
        from PySide6.QtSvg import QSvgRenderer
        from src.utils.path_utils import get_resources_dir

        icons_dir = get_resources_dir() / "icons"

        ico_path = icons_dir / "app_icon.ico"
        if ico_path.exists():
            icon = QIcon(str(ico_path))
            app.setWindowIcon(icon)
            print(f"[DEBUG] 加载图标: {ico_path}")
            return
        print("[DEBUG] 未找到图标文件，使用默认图标")

    except Exception as e:
        print(f"[DEBUG] 设置图标失败: {e}")


def run_command_line_mode(argv: list):
    """
    命令行模式 - 直接运行Archive任务
    
    Args:
        argv: 命令行参数列表
    """
    print("""
    -<-<-<-<                                >->->->-  
  ->->->->    Auto Archive Tool is RUNNING    <-<-<-<-
    -<-<-<-<                  -- by Yingest >->->->-
    """)

    cfg = str(MACHINES_CONFIG_PATH)

    if not os.path.exists(cfg):
        print(f"错误: 找不到 machines.yaml 配置文件")
        print(f"预期位置: {cfg}")
        sys.exit(1)

    try:
        from src.core.archive_manager import LogArchiveManager
        with LogArchiveManager(cfg, argv) as lam:
            lam.run()
    except KeyboardInterrupt:
        print("\n\n任务被用户中断")
        sys.exit(0)
    except Exception as e:
        print(f"错误: {e}")
        if "--debug" in argv:
            traceback.print_exc()
        time.sleep(5)
        sys.exit(1)


def run_gui_mode():
    """GUI模式 - 启动PySide6图形界面"""
    try:
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import Qt
    except ImportError:
        print("错误: 未安装PySide6，请运行: pip install PySide6")
        sys.exit(1)

    # 启用高DPI支持
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    app.setApplicationName("Auto Archive Manager")
    app.setOrganizationName("Yingest")
    app.setStyle("Fusion")

    # ===== 设置任务栏图标 =====
    _set_app_icon(app)

    # 先加载全局设置，应用主题
    from src.controllers.task_controller import TaskController
    from src.models.settings import ThemeMode
    from src.gui.theme import get_theme_manager

    # 创建临时控制器加载设置
    cfg = str(MACHINES_CONFIG_PATH)
    temp_controller = TaskController(cfg)
    global_settings = temp_controller.get_global_settings()

    # 应用主题
    theme_manager = get_theme_manager()
    theme = global_settings.theme

    # 跟随系统
    if theme == ThemeMode.SYSTEM:
        import sys as sys_module  # 重命名避免冲突
        if sys_module.platform == 'win32':
            try:
                import winreg
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
                )
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                theme = ThemeMode.LIGHT if value == 1 else ThemeMode.DARK
            except:
                theme = ThemeMode.LIGHT
        else:
            theme = ThemeMode.LIGHT

    theme_manager.set_theme(theme)

    # 导入主窗口
    from src.gui.main_window import MainWindow

    if not os.path.exists(cfg):
        os.makedirs(os.path.dirname(cfg), exist_ok=True)
        with open(cfg, 'w', encoding='utf-8') as f:
            f.write("""# Auto Archive Manager - 机器配置
task_name: "General"
cc_zip_waitTime: [10, 100, 5]
zip_qty: 50

machines:
  - machine: "默认机器"
    directory: "C:/Work"
    list_clean_saveDepth: [3, 2, 1]
    ccTasks:
      Tasks: []
      markDepth: 0
""")
        print(f"已创建默认配置文件: {cfg}")

    window = MainWindow(cfg)
    window.show()

    sys.exit(app.exec())


def parse_arguments():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="Auto Archive Manager - 文件压缩与清理工具", add_help=False)

    # 基本参数
    parser.add_argument("-n", "--name", help="任务名称")
    parser.add_argument("-m", "--machine", type=int, help="机器索引")
    parser.add_argument("-d", "--directory", help="工作目录")
    parser.add_argument("-a", "--archiveDir", help="归档目录")

    # 功能开关
    parser.add_argument("--debug", action="store_true", help="启用调试模式")
    parser.add_argument("--ccdisable", action="store_true", help="禁用清理任务")
    parser.add_argument("--ardisable", action="store_true", help="禁用压缩任务")

    # 压缩参数
    parser.add_argument("-q", "--zip_qty", type=int, help="单次压缩数量")
    parser.add_argument("-z", "--zip_args", help="7-Zip参数")
    parser.add_argument("-l", "--language", help="语言 (zh_cn/en_us)")

    # 时间参数
    parser.add_argument("-t", "--time", help="时间参数: -tc10-z100-w5")

    # 帮助
    parser.add_argument("-h", "--help", action="store_true", help="显示帮助信息")
    parser.add_argument("-c", "--clean", action="store_true", help="清理临时文件")

    return parser.parse_args()


def is_gui_mode() -> bool:
    """
    判断是否应该启动GUI模式
    
    Returns:
        bool: True表示启动GUI模式，False表示启动命令行模式
    """
    if len(sys.argv) > 1:
        args = sys.argv[1:]
        if "-h" in args or "--help" in args:
            return False
        return False
    return True


def main():
    """
    主入口函数 - 根据是否有命令行参数决定运行模式
    """
    try:
        if is_gui_mode():
            run_gui_mode()
        else:
            args = parse_arguments()

            if args.help:
                print("""
Auto Archive Manager - 命令行模式

用法:
    python main.py [选项]

选项:
    -n, --name      任务名称
    -m, --machine   机器索引
    -d, --directory 工作目录
    -a, --archiveDir 归档目录
    --debug         调试模式
    --ccdisable     禁用清理任务
    --ardisable     禁用压缩任务
    -q              单次压缩数量
    -z              7-Zip参数
    -l              语言 (zh_cn/en_us)
    -t              时间参数: -tc10-z100-w5
    -h, --help      显示帮助信息
    -c              清理临时文件

示例:
    python main.py -n"任务1" -m0 -d"C:\\Work"
    python main.py --debug -tc10-z100-w5
""")
                return

            # 构建参数列表
            argv = []
            if args.name:
                argv.append(f"-n{args.name}")
            if args.machine is not None:
                argv.append(f"-m{args.machine}")
            if args.directory:
                argv.append(f"-d{args.directory}")
            if args.archiveDir:
                argv.append(f"-a{args.archiveDir}")
            if args.debug:
                argv.append("--debug")
            if args.ccdisable:
                argv.append("--ccdisable")
            if args.ardisable:
                argv.append("--ardisable")
            if args.zip_qty:
                argv.append(f"-q{args.zip_qty}")
            if args.zip_args:
                argv.append(f"-z{args.zip_args}")
            if args.language:
                argv.append(f"-l{args.language}")
            if args.time:
                argv.append(f"-t{args.time}")
            if args.clean:
                argv.append("-c")

            if not argv:
                print("错误: 请提供必要的命令行参数")
                print("使用 -h 查看帮助")
                sys.exit(1)

            run_command_line_mode(argv)

    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
        sys.exit(0)
    except Exception as e:
        print(f"程序执行失败: {e}")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
