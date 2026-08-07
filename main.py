# main.py (项目根目录)
"""
Auto Archive Manager - 主入口

这是程序的统一入口文件，支持：
1. 直接运行: python main.py (启动GUI模式)
2. 命令行模式: python main.py -n"任务名" -m0 -d"C:\\Work"

项目结构:
    main.py              <- 根目录入口 (当前文件)
    src/
        main.py          <- 主程序入口
        core/            <- 核心模块
        models/          <- 数据模型
        controllers/     <- 控制器
        gui/             <- GUI界面
        utils/           <- 工具函数
        resources/       <- 资源文件 (配置、图标、语言)
    Modules/             <- 原有模块 (向后兼容)
"""

import sys
import os

# ============================================================
# 1. 设置 Python 路径
# ============================================================

# 获取项目根目录 (当前文件所在目录)
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# 将项目根目录添加到 Python 路径
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 将 src 目录添加到 Python 路径
SRC_PATH = os.path.join(PROJECT_ROOT, 'src')
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)

# 将 Modules 目录添加到 Python 路径 (向后兼容)
MODULES_PATH = os.path.join(PROJECT_ROOT, 'Modules')
if os.path.exists(MODULES_PATH) and MODULES_PATH not in sys.path:
    sys.path.insert(0, MODULES_PATH)

# 将 resources 目录添加到 Python 路径
RESOURCES_PATH = os.path.join(PROJECT_ROOT, 'src', 'resources')
if os.path.exists(RESOURCES_PATH) and RESOURCES_PATH not in sys.path:
    sys.path.insert(0, RESOURCES_PATH)

# ============================================================
# 2. 主入口
# ============================================================


def main():
    """
    程序主入口
    
    直接调用 src/main.py 中的 main() 函数
    """
    try:
        # 导入主程序
        from src.main import main as app_main

        # 运行主程序
        app_main()

    except ImportError as e:
        print(f"错误: 无法导入主程序模块")
        print(f"详细信息: {e}")
        print("\n请确保:")
        print("  1. 项目结构完整 (src/main.py 存在)")
        print("  2. 所有依赖已安装 (pip install -r requirements.txt)")
        print("  3. 当前目录是项目根目录")
        sys.exit(1)

    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
        sys.exit(0)

    except Exception as e:
        print(f"\n程序执行失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


# ============================================================
# 3. 环境检查 (可选)
# ============================================================


def check_environment():
    """检查运行环境"""
    print(f"项目根目录: {PROJECT_ROOT}")
    print(f"Python 路径: {sys.executable}")
    print(f"Python 版本: {sys.version}")

    # 检查关键目录
    required_dirs = [
        ('src', SRC_PATH),
        ('src/main.py', os.path.join(SRC_PATH, 'main.py')),
        ('Modules', MODULES_PATH),
    ]

    missing = []
    for name, path in required_dirs:
        if not os.path.exists(path):
            missing.append(name)

    if missing:
        print(f"\n警告: 以下目录/文件不存在: {', '.join(missing)}")
        return False

    print("环境检查通过")
    return True


# ============================================================
# 4. 命令行帮助
# ============================================================


def print_help():
    """打印帮助信息"""
    help_text = """
Auto Archive Manager - 文件压缩与清理工具

用法:
    python main.py [选项]

GUI模式 (无参数):
    python main.py

命令行模式 (带参数):
    python main.py -n"任务名称" -m0 -d"C:\\Work" [选项]

选项:
    -n, --name      任务名称
    -m, --machine   机器索引 (0, 1, 2, ...)
    -d, --directory 工作目录路径
    -a, --archiveDir 归档目录路径 (可选)
    --debug         启用调试模式
    --ccdisable     禁用CC清理任务
    --ardisable     禁用压缩任务
    -q              单次压缩数量
    -z              7-Zip参数 (如: t7z-mx5-mmt2)
    -l              语言 (zh_cn/en_us)
    -t              时间参数 (如: -tc10-z100-w5)
    -c              清理系统临时文件
    -h, --help      显示帮助信息

示例:
    # GUI模式
    python main.py

    # 命令行模式 - 基本使用
    python main.py -n"日常备份" -m0 -d"C:\\Work"

    # 命令行模式 - 完整参数
    python main.py -n"项目归档" -m1 -d"D:\\Projects" -a"E:\\Archives" --debug

    # 命令行模式 - 自定义参数
    python main.py -n"日志清理" -m0 -d"C:\\Logs" -tc10-z100-w5 -q50

快捷键 (GUI模式):
    Ctrl+N   新建任务
    Ctrl+W   关闭当前标签
    Ctrl+Q   退出程序
    F5       刷新视图

配置文件位置:
    {PROJECT_ROOT}/src/resources/configs/machines.yaml
    {PROJECT_ROOT}/src/resources/configs/tasks.yaml
    {PROJECT_ROOT}/src/resources/configs/settings.json

更多信息请查看 README.md
"""
    print(help_text)


# ============================================================
# 5. 执行入口
# ============================================================

if __name__ == "__main__":
    # 如果参数包含 -h 或 --help，显示帮助
    if len(sys.argv) > 1 and sys.argv[1] in ['-h', '--help']:
        print_help()
        sys.exit(0)

    # 如果参数包含 --check-env，检查环境
    if len(sys.argv) > 1 and sys.argv[1] == '--check-env':
        check_environment()
        sys.exit(0)

    # 正常启动
    main()
