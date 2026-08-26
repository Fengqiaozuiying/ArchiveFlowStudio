"""结束阶段清理模块。"""

from .module_api import ModuleDefinition, SettingDefinition


def execute(manager, settings):
    return manager.remove_empty()


MODULE = ModuleDefinition(
    name="cleanup",
    display_name="清理空文件夹",
    description="在所有处理模块完成后清理空文件夹。",
    settings=[
        SettingDefinition("enabled", "启用清理", "boolean", True),
        SettingDefinition("depth", "清理空文件夹深度", "integer", 2),
        SettingDefinition("blacklist", "文件夹黑名单", "list", []),
    ],
    execute=execute,
    order=40,
)
