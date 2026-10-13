"""压缩模块的元数据和执行适配器。"""

import os
import time
from pathlib import Path

from .module_api import ModuleDefinition, SettingDefinition
from ..archive_manager import LogFolderDir, LogArchiveManager, ModuleContext
from ...utils.localization import local


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    ctx: ModuleContext = manager.module_context

    if not manager.task_config.is_module_enabled("archive"):
        ctx.log(local['AR_Disabled'])
        manager._flush_locker(local['AR_Disabled'])
        return 0

    zip_qty = int(settings.get("quantity", 50))
    zip_t = int(settings.get("time_threshold", 100))

    if zip_qty <= 0 or zip_t <= 0:
        ctx.log(local['AR_Disabled_Time'])
        manager._flush_locker(local['AR_Disabled_Time'])
        return 0

    manager._flush_locker("Archive Ongoing.........")
    ctx.log(local['AR_Start'])

    count = 0
    i = 0

    for fo in manager.folder_list:
        if manager._check_interrupted():
            ctx.log("压缩任务被中断")
            break

        if count >= zip_qty:
            break

        ctx.log(local['AR_Count'] %
                (count + 1, zip_qty, i + 1, manager.folder_len))
        ctx.log(f"[AR]  [>>>>] {fo.orig_path}")

        if (time.time() - fo.m_time) <= zip_t:
            time_left = (zip_t - (time.time() - fo.m_time)) / 60
            ctx.log(local['Zip_TimeCheck'] % (fo.orig_path, time_left))
            ctx.tick_action("wait", fo.orig_path)
            i += 1
            manager._flush_locker(local['Zip_TimeCheck'] %
                                  (fo.orig_path, time_left))
            manager._report_progress()
            continue

        cc_mod = manager.task_config.module_settings("file_CDC")
        cc_tasks_list = (cc_mod.get("cc_tasks") or {}).get("Tasks") or []
        has_cc_tasks = manager.task_config.is_module_enabled("file_CDC") and \
            len(cc_tasks_list) > 0

        if has_cc_tasks:
            if fo.all_cld:
                mark_path = os.path.join(fo.orig_path, 'CC TimeStamp.txt')
                try:
                    change_T = os.path.getmtime(fo.orig_path)
                    with open(mark_path, 'r') as f:
                        mark_time = float(f.read())
                    if abs(mark_time - change_T) > 5:
                        ctx.log(local['CC_Recheck'] % fo.orig_path)
                        i += 1
                        manager._flush_locker(local['CC_Recheck'] %
                                              fo.orig_path)
                        manager._report_progress()
                        continue
                    else:
                        os.remove(mark_path)
                except Exception as e:
                    ctx.log(f"读取时间戳失败: {str(e)}", level='error')
            else:
                ctx.log(local['CC_Check'] % fo.orig_path)
                i += 1
                manager._flush_locker(local['CC_Check'] % fo.orig_path)
                manager._report_progress()
                continue

        fo.ac.create_zip_name()
        manager._flush_locker(
            f"[{count + 1}/{min(zip_qty, manager.folder_len)}] "
            f"{fo.ac.path} ==> {fo.ac.new_path_name_type}  ⋙  ")
        ctx.tick_action("zip", fo.ac.new_path_name_type)

        result = fo.ac.run()

        if result == 0:
            manager._flush_locker("✅")
            ctx.log(f"[AR]  [Done]  {fo.ac.new_path_name_type}")
            ctx.tick_action("done", fo.ac.new_path_name_type)
            count += 1
            i += 1
            manager._report_progress()
        else:
            if result == -88:
                ctx.log(local['LogA_ConflictErr'], level='warning')
            else:
                ctx.log(f"[AR]  [Error]  {fo.ac.new_path_name_type}",
                        level='error')
                ctx.log(f"压缩错误: {result}", level='error')
                manager._flush_locker(f"⚠︎{result}")
            ctx.log(local['AR_Stop'], level='error')
            manager._report_progress()
            continue

    ctx.log(local['AR_Zero'] if count == 0 else local['AR_Succ'] % count)
    return count


MODULE = ModuleDefinition(
    name="archive",
    display_name="压缩文件",
    description="按时间和数量限制将文件夹压缩到目标目录。",
    settings=[
        SettingDefinition("target_directory",
                          "目标文件夹",
                          "path",
                          "",
                          path_mode="directory"),
        SettingDefinition("save_depth", "保存文件索引深度", "integer", 1),
        SettingDefinition("time_threshold", "文件存在时长阈值", "integer", 100),
        SettingDefinition("quantity", "单次压缩数量", "integer", 50),
        SettingDefinition("arguments", "压缩额外参数", "string", "t7z-mx5-mmt2"),
    ],
    execute=execute,
    order=30,
    version="1.0",
)
