"""复制、删除和剪切模块的元数据。"""

from .module_api import ModuleDefinition, SettingDefinition


def execute(manager, settings):
    if "time_threshold" in settings:
        manager.cfg.cc_t = int(settings["time_threshold"])
    return manager.cc_tasks()


MODULE = ModuleDefinition(
    name="cc",
    display_name="复制 / 删除 / 剪切",
    description="按匹配规则处理文件或文件夹。",
    settings=[
        SettingDefinition("time_threshold", "文件存在时长阈值", "integer", 10),
        SettingDefinition("target_directory", "目标文件夹", "path", ""),
        SettingDefinition("patterns", "正则匹配字符串数组", "list", []),
    ],
    execute=execute,
    order=10,
)
