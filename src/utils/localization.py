# src/utils/localization.py
"""
本地化工具 - 多语言支持
"""

import os
import json
from pathlib import Path
from typing import Dict, List, Optional

from .constants import DEFAULT_LANGUAGE, VERSION
from .path_utils import get_locales_dir


class LocalizationManager:
    """
    本地化管理器
    
    用法:
        local = LocalizationManager("locales", "zh_cn")
        print(local["key"])
        local.change_language("en_us")
    """

    def __init__(self,
                 folder_path: str | None = None,
                 language: str = DEFAULT_LANGUAGE):
        """
        初始化本地化管理器
        
        Args:
            folder_path: 语言文件所在目录
            language: 当前语言
        """
        if folder_path is None:
            folder_path = str(get_locales_dir())

        self.folder_path = Path(folder_path)
        self.available_languages: List[str] = []
        self.language = language
        self._data: Dict[str, str] = {}

        self._load_available_languages()
        self._check_bijectivity()
        self.change_language(language)

    def _load_available_languages(self):
        """加载所有可用语言"""
        if not self.folder_path.exists():
            self.folder_path.mkdir(parents=True, exist_ok=True)
            self._create_default_language_file()

        self.available_languages = []
        for file in self.folder_path.iterdir():
            if file.suffix == '.json':
                self.available_languages.append(file.stem)

        if not self.available_languages:
            self._create_default_language_file()
            self.available_languages = [DEFAULT_LANGUAGE]

    def _check_bijectivity(self):
        """检查所有语言文件是否具有相同的键"""
        if len(self.available_languages) <= 1:
            return

        keys_list = []
        for lang in self.available_languages:
            file_path = self.folder_path / f"{lang}.json"
            if file_path.exists():
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    keys_list.append(set(data.keys()))

        if keys_list:
            base_keys = keys_list[0]
            for keys in keys_list[1:]:
                if keys != base_keys:
                    missing = base_keys - keys
                    extra = keys - base_keys
                    print(f"警告: 语言文件键不一致: 缺少 {missing}, 多余 {extra}")

    def __getitem__(self, key: str) -> str:
        """获取本地化字符串"""
        return self._data.get(key, key)

    def get(self, key: str, default: str | None = None) -> str:
        """获取本地化字符串，带默认值"""
        return self._data.get(key, default or key)

    def refresh(self):
        """重新加载当前语言文件"""
        self._data = {}
        file_path = self.folder_path / f"{self.language}.json"
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self._data = json.load(f)
        else:
            self._create_default_language_file()

    def change_language(self, language: str):
        """切换语言"""
        if language not in self.available_languages:
            language = self.available_languages[
                0] if self.available_languages else DEFAULT_LANGUAGE

        self.language = language
        self.refresh()

    def _create_default_language_file(self):
        """创建默认语言文件"""
        default_data = {
            # ============ 应用通用 ============
            "AppName": "ArchiveFlow Studio",
            "AppTitle": f"ArchiveFlow Studio - v{VERSION}",
            "AppVersion": VERSION,

            # ============ 状态 ============
            "Status_Pending": "等待中",
            "Status_Running": "运行中",
            "Status_Completed": "已完成",
            "Status_Failed": "失败",
            "Status_Interrupted": "已中断",
            "Status_Paused": "已暂停",

            # ============ 文件夹状态 ============
            "Folder_Waiting": "等待中",
            "Folder_Processing": "处理中",
            "Folder_Done": "已完成",
            "Folder_Error": "错误",
            "Folder_Skipped": "跳过",

            # ============ CC任务 ============
            "CC_Start": "CC任务开始执行...",
            "CC_Done": "已处理 %d 个文件，目录: %s",
            "CC_Succ": "CC任务完成: 处理 %d 个文件，耗时 %.1f 分钟",
            "CC_Skip": "跳过 %d 个文件",
            "CC_AllDone": "所有文件处理完成",
            "CC_Zero": "没有文件需要处理",
            "CC_NotAllDone": "部分文件未处理完成",
            "CC_Disabled": "CC任务已禁用",
            "CC_Disabled_Time": "CC任务已禁用 (时间设置)",
            "CC_Config_Disabled": "CC任务 %s 已禁用",
            "CC_Config_Empty": "没有CC任务配置",
            "CC_Recheck": "文件已更改，重新检查: %s",
            "CC_Check": "CC任务未完成: %s",

            # ============ 压缩任务 ============
            "AR_Start": "压缩任务开始执行...",
            "AR_Count": "正在压缩 [%d/%d] [%d/%d]",
            "AR_Done": "压缩完成: %s",
            "AR_Succ": "压缩任务完成: 处理 %d 个文件",
            "AR_Zero": "没有文件需要压缩",
            "AR_Disabled": "压缩任务已禁用",
            "AR_Disabled_Time": "压缩任务已禁用 (时间/数量设置)",
            "AR_Stop": "压缩任务停止",
            "AR_Error": "压缩错误",

            # ============ 文件操作 ============
            "File_TargetExist": "目标文件已存在: %s",
            "File_MergeFail": "合并文件夹失败: %s -> %s",
            "File_RenameErr": "重命名失败: %s",
            "File_DelStart": "删除源文件: %s",
            "File_DelErr": "删除源文件失败: %s",

            # ============ 锁文件 ============
            "Lock_File": ".processinglock.By_Yingest.txt",
            "Lock_Content":
            "This folder is being processed by ArchiveFlow Studio.\nPlease do not modify or delete files in this folder.\nIf you see this message and the program is not running,\nyou can safely delete this file.",
            "LogA_ConflictErr": "检测到冲突: 文件夹正在被其他进程处理",

            # ============ 日志 ============
            "LogA_Start": "ArchiveFlow Studio 已启动",
            "LogA_Done": "任务完成",
            "LogA_DoneIssue": "任务完成 (有错误)",
            "LogA_DoneWait": "等待 %d 秒后退出...",
            "LogA_Interrupt": "任务被中断",
            "LogA_NoF": "未找到任何文件夹",
            "LogA_FoundFolders": "找到 %d 个文件夹",
            "LogA_SeldM": "机器: %s",
            "LogA_SeldD": "目录: %s",
            "LogA_GOF": "开始处理 %d 个文件夹...",
            "LogA_CCDisa": "CC任务已禁用",
            "LogA_CCDisa1": "CC任务已禁用 (时间设置)",
            "LogA_CCConfig1": "CC任务 %s 已禁用",
            "LogA_CCConfig2": "没有CC任务配置",
            "LogA_CCStart": "CC任务开始执行...",
            "LogA_CCDone": "已处理 %d 个文件，目录: %s",
            "LogA_CCSucc": "CC任务完成: 处理 %d 个文件，耗时 %.1f 分钟",
            "LogA_CCSkip": "跳过 %d 个文件",
            "LogA_AllCCed": "所有文件处理完成",
            "LogA_CCZero": "没有文件需要处理",
            "LogA_nAllCCed": "部分文件未处理完成",
            "LogA_ArcDisa": "压缩任务已禁用",
            "LogA_ArcDisale": "压缩任务已禁用 (时间/数量设置)",
            "LogA_ArcStart": "压缩任务开始执行...",
            "LogA_ArcCount": "正在压缩 [%d/%d] [%d/%d]",
            "LogA_ArcSucc": "压缩任务完成: 处理 %d 个文件",
            "LogA_ArcZero": "没有文件需要压缩",
            "LogA_ArcStop": "压缩任务停止",
            "LogA_CCRecheck": "文件已更改，重新检查: %s",
            "LogA_CCcheck": "CC任务未完成: %s",
            "LogA_ZipTcheck": "文件 %s 未到压缩时间 (还需 %.1f 分钟)",
            "LogA_REerror": "删除空文件夹失败: %s",

            # ============ 压缩过程 ============
            "Zip_TimeCheck": "文件 %s 未到压缩时间 (还需 %.1f 分钟)",
            "Zip_Error": "压缩错误",

            # ============ 选择机器 ============
            "AppC_SelT": "选择机器配置",
            "AppC_SelC": "请选择机器 (0-%d):\n%s",
            "AppC_SelErr": "请输入有效的数字",
            "AppC_WarT": "错误",

            # ============ 清理临时文件 ============
            "TempC_Start": "开始清理临时文件...",
            "TempC_Done": "清理完成: 删除 %d 个文件, %d 个文件夹",
        }

        file_path = self.folder_path / f"{DEFAULT_LANGUAGE}.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(default_data, f, ensure_ascii=False, indent=2)


# 全局本地化实例
_local_manager: Optional[LocalizationManager] = None


def get_localization() -> LocalizationManager:
    """获取全局本地化实例"""
    global _local_manager
    if _local_manager is None:
        _local_manager = LocalizationManager()
    return _local_manager


# 全局本地化对象 - 直接使用 local["key"] 访问
local = get_localization()
