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
                        reason = (f"前置模块 [{dependency_name}] 执行报错或中止，"
                                  f"已配置为必须无错误完成，跳过当前模块")
                        detail = folder.get_module_status(
                            dependency_name).get("error_message", "")
                        if detail:
                            reason += f"；失败详情：{detail}"
                        return True, reason
                    break

        for dependency_name in require_completion:
            for previous_module in previous_modules:
                if previous_module.name == dependency_name:
                    if not folder.module_all_processed(dependency_name):
                        reason = (f"前置模块 [{dependency_name}] 尚有符合条件的文件未处理，"
                                  f"已配置为全部处理，跳过当前模块")
                        detail = folder.get_module_status(
                            dependency_name).get("error_message", "")
                        if detail:
                            reason += f"；未满足详情：{detail}"
                        return True, reason
                    break

        for dependency_name in require_freshness:
            for previous_module in previous_modules:
                if previous_module.name == dependency_name:
                    completed_at = folder.module_completed_at(dependency_name)
                    if completed_at is None:
                        return True, (f"前置模块 [{dependency_name}] 未记录结束时间，"
                                      f"无法检查文件夹变动，跳过当前模块")
                    try:
                        current_mtime = os.stat(folder.orig_path).st_mtime
                    except OSError as exc:
                        return True, (f"无法检查前置模块 [{dependency_name}] "
                                      f"结束后的文件夹变动：{exc}，跳过当前模块")
                    if current_mtime - completed_at > 5:
                        return True, (f"前置模块 [{dependency_name}] 结束后文件夹有变动，"
                                      f"检测到新增或修改，跳过当前模块")
                    break

        return False, ""
