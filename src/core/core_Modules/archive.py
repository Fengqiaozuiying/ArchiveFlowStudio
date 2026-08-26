"""压缩模块的元数据和执行适配器。"""

from .module_api import ModuleDefinition, SettingDefinition


def execute(manager, settings):
    if settings.get("target_directory"):
        from pathlib import Path
        manager.cfg.arc_directory = Path(settings["target_directory"])
    if "save_depth" in settings:
        manager.cfg.saveDepth = int(settings["save_depth"])
    if "time_threshold" in settings:
        manager.cfg.zip_t = int(settings["time_threshold"])
    if settings.get("arguments"):
        manager.cfg.zipArgvs = [
            f"-{value}" for value in settings["arguments"].split("-") if value
        ]
    for folder in getattr(manager, "folder_list", []):
        base_path = manager.cfg.arc_directory or manager.cfg.directory
        relative_path = getattr(folder, "relative", None)
        if relative_path is None:
            relative_path = Path(folder.orig_path).relative_to(
                manager.cfg.directory).parts
        folder.target_path = str(
            base_path.joinpath(*relative_path[:manager.cfg.saveDepth]))
    return manager.archive()


MODULE = ModuleDefinition(
    name="archive",
    display_name="压缩文件",
    description="按时间和数量限制将文件夹压缩到目标目录。",
    settings=[
        SettingDefinition("target_directory", "目标文件夹", "path", ""),
        SettingDefinition("save_depth", "保存文件索引深度", "integer", 1),
        SettingDefinition("time_threshold", "文件存在时长阈值", "integer", 100),
        SettingDefinition("quantity", "单次压缩数量", "integer", 50),
        SettingDefinition("arguments", "压缩额外参数", "string", "t7z-mx5-mmt2"),
    ],
    execute=execute,
    order=30,
)
