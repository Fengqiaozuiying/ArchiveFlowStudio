# src/__init__.py
"""
ArchiveFlow Studio - 主包

此文件在任何 `import src.xxx` 时被触发，会自动将插件依赖目录
（resources/Lib、resources/Modules）及其子包加入 sys.path，
使开发时 IDE 和运行时都能正确 import 到插件私有依赖（如 cv2）。
"""

import os
import stat
import sys
from pathlib import Path

from .version import APP_VERSION as __version__

__author__ = "Yingest"


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    try:
        attributes = getattr(path.lstat(), "st_file_attributes", 0)
    except OSError:
        return False
    if attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
        return True
    isjunction = getattr(os.path, "isjunction", None)
    return bool(isjunction and isjunction(path))


def _is_within(base: Path, candidate: Path) -> bool:
    try:
        base_path = os.path.normcase(os.path.realpath(base))
        candidate_path = os.path.normcase(os.path.realpath(candidate))
        return os.path.commonpath((base_path, candidate_path)) == base_path
    except (OSError, ValueError):
        return False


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
        root = root.resolve()
        for folder in ("Lib", "Modules"):
            target = root / folder
            if (_is_link_or_junction(target) or not target.is_dir()
                        or not _is_within(root, target)):
                continue
            target_str = str(target.resolve())
            if target_str not in sys.path:
                sys.path.insert(0, target_str)
            for item in target.iterdir():
                    if (_is_link_or_junction(item)
                            or not _is_within(target, item)
                            or not item.is_dir()
                            or item.name.endswith(".dist-info")):
                        continue
                    sub = str(item.resolve())
                    if sub not in sys.path:
                        sys.path.insert(0, sub)


_inject_user_libs()
