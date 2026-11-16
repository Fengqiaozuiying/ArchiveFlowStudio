# src/__init__.py
"""
Auto Archive Manager - 主包

此文件在任何 `import src.xxx` 时被触发，会自动将插件依赖目录
（resources/Lib、resources/Modules）及其子包加入 sys.path，
使开发时 IDE 和运行时都能正确 import 到插件私有依赖（如 cv2）。
"""

import sys
from pathlib import Path

__version__ = "2.0.0"
__author__ = "Yingest"


def _inject_user_libs():
    if getattr(sys, "_USER_LIBS_INJECTED", False):
        return
    sys._USER_LIBS_INJECTED = True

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
        resource_roots.append(Path(__file__).resolve().parent / "resources")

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


_inject_user_libs()
