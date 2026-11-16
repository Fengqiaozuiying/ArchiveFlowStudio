# src/models/statistics.py
"""
模块执行统计数据模型

统计数据持久化到本地 JSON 文件，模块卸载后统计不消失。
"""

import json
import logging
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
import os

_logger = logging.getLogger(__name__)


@dataclass
class ModuleStatistics:
    """单个模块的累计统计数据"""

    module_name: str
    display_name: str = ""
    success_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    aborted_count: int = 0
    run_count: int = 0
    last_run_time: Optional[str] = None

    @property
    def total_processed(self) -> int:
        return self.success_count + self.failed_count + self.skipped_count + self.aborted_count

    def to_dict(self) -> dict:
        return {
            "module_name": self.module_name,
            "display_name": self.display_name,
            "success_count": self.success_count,
            "failed_count": self.failed_count,
            "skipped_count": self.skipped_count,
            "aborted_count": self.aborted_count,
            "run_count": self.run_count,
            "last_run_time": self.last_run_time,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ModuleStatistics":
        return cls(
            module_name=data.get("module_name", ""),
            display_name=data.get("display_name", ""),
            success_count=data.get("success_count", 0),
            failed_count=data.get("failed_count", 0),
            skipped_count=data.get("skipped_count", 0),
            aborted_count=data.get("aborted_count", 0),
            run_count=data.get("run_count", 0),
            last_run_time=data.get("last_run_time"),
        )


class StatisticsManager:
    """模块统计管理器

    单例模式，数据写入 resources/configs/modules/_statistics.json。
    模块卸载后统计记录不删除，持久保留。
    """

    _instance: Optional["StatisticsManager"] = None
    _data: Dict[str, ModuleStatistics] = {}

    def __new__(cls) -> "StatisticsManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._loaded = False
        return cls._instance

    @property
    def _storage_path(self) -> Path:
        from ..utils.path_utils import get_configs_dir

        base = get_configs_dir() / "modules"
        base.mkdir(parents=True, exist_ok=True)
        return base / "_statistics.json"

    # ------------------------------------------------------------------
    # 加载 / 保存
    # ------------------------------------------------------------------

    def _ensure_loaded(self):
        if self._loaded:
            return
        self._loaded = True
        path = self._storage_path
        loaded = False
        if path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    StatisticsManager._data = {}
                    for item in raw:
                        if isinstance(item, dict):
                            ms = ModuleStatistics.from_dict(item)
                            StatisticsManager._data[ms.module_name] = ms
                    loaded = True
                elif isinstance(raw, dict):
                    StatisticsManager._data = {}
                    for key, val in raw.items():
                        if isinstance(val, dict):
                            ms = ModuleStatistics.from_dict(val)
                            StatisticsManager._data[key] = ms
                    loaded = True
            except (OSError, json.JSONDecodeError) as e:
                _logger.warning(
                    "StatisticsManager._ensure_loaded 主文件加载失败: %s, 尝试备份", e)

        if not loaded:
            backup = path.with_suffix(path.suffix + ".bak")
            if backup.exists():
                try:
                    raw = json.loads(backup.read_text(encoding="utf-8"))
                    if isinstance(raw, list):
                        StatisticsManager._data = {}
                        for item in raw:
                            if isinstance(item, dict):
                                ms = ModuleStatistics.from_dict(item)
                                StatisticsManager._data[ms.module_name] = ms
                        loaded = True
                        _logger.info("StatisticsManager 已从备份恢复 (%d 条)",
                                     len(StatisticsManager._data))
                        try:
                            shutil.copy2(backup, path)
                        except Exception:
                            pass
                    elif isinstance(raw, dict):
                        StatisticsManager._data = {}
                        for key, val in raw.items():
                            if isinstance(val, dict):
                                ms = ModuleStatistics.from_dict(val)
                                StatisticsManager._data[key] = ms
                        loaded = True
                        try:
                            shutil.copy2(backup, path)
                        except Exception:
                            pass
                except (OSError, json.JSONDecodeError) as e2:
                    _logger.warning("StatisticsManager 备份也加载失败: %s", e2)

        if not loaded:
            StatisticsManager._data = {}

    def save(self):
        path = self._storage_path
        try:
            data = [ms.to_dict() for ms in StatisticsManager._data.values()]
            if path.exists():
                try:
                    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
                except Exception:
                    pass
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(str(path)),
                                            suffix=".tmp")
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                os.replace(tmp_path, path)
            except Exception:
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
                raise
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
