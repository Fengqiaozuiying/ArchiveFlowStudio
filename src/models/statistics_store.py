"""模块统计数据的 JSON 持久化。"""

import json
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

_logger = logging.getLogger(__name__)


class StatisticsStore:
    """负责统计 JSON 文件的加载、备份恢复和原子保存。"""

    def __init__(self, path: Optional[Path] = None):
        self._path = path

    @property
    def path(self) -> Path:
        if self._path is None:
            from ..utils.path_utils import get_configs_dir

            base = get_configs_dir() / "modules"
            path = base / "_statistics.json"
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
            shutil.copy2(backup, path)
        except Exception:
            pass
        return records

    def save(self, records: List[dict]) -> None:
        path = self.path
        if path.exists():
            try:
                shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
            except Exception:
                pass

        fd, tmp_path = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as file:
                json.dump(records, file, ensure_ascii=False, indent=2)
            self._replace_with_retry(tmp_path, path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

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

    @staticmethod
    def _replace_with_retry(tmp_path: str, path: Path) -> None:
        for attempt in range(5):
            try:
                os.replace(tmp_path, path)
                return
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.1 * (2**attempt))
