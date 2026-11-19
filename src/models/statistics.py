# src/models/statistics.py
"""
模块执行统计数据模型

统计数据持久化到本地 JSON 文件，模块卸载后统计不消失。
"""

import logging
from typing import Dict, List, Optional

from .module_statistics import ModuleStatistics
from .statistics_store import StatisticsStore

_logger = logging.getLogger(__name__)


class StatisticsManager:
    """模块统计管理器

    单例模式，数据写入 resources/configs/modules/_statistics.json。
    模块卸载后统计记录不删除，持久保留。
    """

    _instance: Optional["StatisticsManager"] = None
    _data: Dict[str, ModuleStatistics] = {}
    _store: StatisticsStore

    def __new__(cls) -> "StatisticsManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._loaded = False
            cls._instance._store = StatisticsStore()
        return cls._instance

    # ------------------------------------------------------------------
    # 加载 / 保存
    # ------------------------------------------------------------------

    def _ensure_loaded(self):
        if self._loaded:
            return
        self._loaded = True
        records = self._store.load()
        if records is None:
            StatisticsManager._data = {}
            return
        StatisticsManager._data = {
            key: ModuleStatistics.from_dict(record)
            for key, record in records.items()
        }

    def save(self):
        try:
            data = [ms.to_dict() for ms in StatisticsManager._data.values()]
            self._store.save(data)
        except OSError as e:
            _logger.error("StatisticsManager.save 失败: %s", e)

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------

    def get_all(self) -> List[ModuleStatistics]:
        self._ensure_loaded()
        return list(StatisticsManager._data.values())

    def get(self, module_name: str) -> Optional[ModuleStatistics]:
        self._ensure_loaded()
        return StatisticsManager._data.get(module_name)

    # ------------------------------------------------------------------
    # 写入
    # ------------------------------------------------------------------

    def record_run(
        self,
        module_name: str,
        display_name: str = "",
        success_count: int = 0,
        failed_count: int = 0,
        skipped_count: int = 0,
        aborted_count: int = 0,
    ):
        """记录一次模块运行统计（累加）。"""
        self._ensure_loaded()
        entry = StatisticsManager._data.get(module_name)
        if entry is None:
            entry = ModuleStatistics(
                module_name=module_name,
                display_name=display_name,
            )
            StatisticsManager._data[module_name] = entry

        entry.display_name = display_name or entry.display_name
        entry.success_count += success_count
        entry.failed_count += failed_count
        entry.skipped_count += skipped_count
        entry.aborted_count += aborted_count
        entry.run_count += 1
        entry.last_run_time = self._now_iso()
        self.save()

    def reset(self, module_name: str) -> bool:
        """将指定模块统计清零（保留记录）。"""
        self._ensure_loaded()
        entry = StatisticsManager._data.get(module_name)
        if entry is None:
            return False
        entry.success_count = 0
        entry.failed_count = 0
        entry.skipped_count = 0
        entry.aborted_count = 0
        entry.run_count = 0
        entry.last_run_time = None
        self.save()
        return True

    def delete(self, module_name: str) -> bool:
        """删除指定模块的统计记录。仅当模块未安装时允许。"""
        self._ensure_loaded()
        if module_name not in StatisticsManager._data:
            return False
        del StatisticsManager._data[module_name]
        self.save()
        return True

    def update_display_name(self, module_name: str, display_name: str):
        """更新模块显示名称（模块加载时自动同步）。"""
        self._ensure_loaded()
        entry = StatisticsManager._data.get(module_name)
        if entry:
            entry.display_name = display_name
            self.save()

    @staticmethod
    def _now_iso() -> str:
        from datetime import datetime
        return datetime.now().isoformat(timespec="seconds")
