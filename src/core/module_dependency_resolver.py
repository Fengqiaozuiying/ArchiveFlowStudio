# src/core/module_dependency_resolver.py
"""模块执行前置依赖与文件新鲜度判断。"""

import os
from typing import Any, Mapping, Sequence, Tuple

from .archive_file_traversal import LogFolderDir
from .core_Modules import ModuleDefinition


class ModuleDependencyResolver:
    """根据同一文件夹内前序模块状态决定是否跳过模块。"""

    def should_skip(
            self, folder: LogFolderDir, module: ModuleDefinition,
            settings: Mapping[str, Any],
            enabled_modules: Sequence[ModuleDefinition]) -> Tuple[bool, str]:
        require_success = settings.get("require_success_from") or []
        require_completion = settings.get("require_completion_from") or []
        require_freshness = settings.get("require_freshness_from") or []

        idx = enabled_modules.index(
            module) if module in enabled_modules else -1
        previous_modules = enabled_modules[:idx] if idx > 0 else []

        for dependency_name in require_success:
            for previous_module in previous_modules:
                if previous_module.name == dependency_name:
                    if not folder.module_success(dependency_name):
                        return True, (f"前置模块 [{dependency_name}] 执行失败，"
                                      f"已配置为必须成功，跳过当前模块")
                    break

        for dependency_name in require_completion:
            for previous_module in previous_modules:
                if previous_module.name == dependency_name:
                    if not folder.module_all_done(dependency_name):
                        return True, (f"前置模块 [{dependency_name}] 未全部完成，"
                                      f"已配置为必须全部完成，跳过当前模块")
                    break

        for dependency_name in require_freshness:
            for previous_module in previous_modules:
                if previous_module.name == dependency_name:
                    completed_at = folder.module_completed_at(dependency_name)
                    if completed_at is None:
                        return True, (f"前置模块 [{dependency_name}] 未记录完成时间，"
                                      f"无法确认文件新鲜度，跳过当前模块")
                    try:
                        current_mtime = os.stat(folder.orig_path).st_mtime
                    except OSError:
                        current_mtime = 0
                    if current_mtime - completed_at > 5:
                        return True, (f"前置模块 [{dependency_name}] 完成后文件夹有更新，"
                                      f"检测到新文件变更，跳过当前模块")
                    break

        return False, ""
