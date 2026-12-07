"""模块统计数据的 JSON 持久化。"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..utils.json_config import restore_json_backup, write_json_atomic

_logger = logging.getLogger(__name__)


class StatisticsStore:
    """负责统计 JSON 文件的加载、备份恢复和原子保存。"""

    def __init__(self, path: Optional[Path] = None):
        self._path = path

    @property
    def path(self) -> Path:
        if self._path is None:
            from ..utils.path_utils import get_configs_dir

            path = get_configs_dir() / "statistics.json"
        else:
            path = self._path
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def load(self) -> Optional[Dict[str, dict]]:
        path = self.path
        raw = self._read_json(
            path, "StatisticsStore.load 主文件加载失败: %s")
        records = self._records_from_json(raw)
        if records is not None:
            return records

        backup = path.with_suffix(path.suffix + ".bak")
        raw = self._read_json(
            backup, "StatisticsStore.load 备份加载失败: %s")
        records = self._records_from_json(raw)
        if records is None:
            return None

        if isinstance(raw, list):
            _logger.info("StatisticsStore 已从备份恢复 (%d 条)",
                         len(records))
        try:
            restore_json_backup(path)
        except OSError:
            _logger.warning("StatisticsStore 备份恢复失败: %s", path,
                            exc_info=True)
        return records

    def save(self, records: List[dict]) -> None:
        write_json_atomic(self.path, records, replace_retries=5)

    @staticmethod
    def _read_json(path: Path, failure_message: str) -> Any:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            _logger.warning(failure_message, exc)
            return None

    @staticmethod
    def _records_from_json(raw: Any) -> Optional[Dict[str, dict]]:
        if isinstance(raw, list):
            return {
                item.get("module_name", ""): item
                for item in raw if isinstance(item, dict)
            }
        if isinstance(raw, dict):
            return {
                key: value
                for key, value in raw.items() if isinstance(value, dict)
            }
        return None
