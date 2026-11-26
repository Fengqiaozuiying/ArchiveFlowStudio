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

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

SRC_PATH = os.path.join(PROJECT_ROOT, 'src')
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)

from src.utils.crash_handlers import install_fault_handlers
from src.utils.path_utils import get_config_path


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
    install_fault_handlers()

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
    from src.gui.application import run_gui_application

    run_gui_application()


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
