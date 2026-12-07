"""Versioned migration and backup of task configuration files."""

import json
import logging
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Literal, Optional

from ..utils.json_config import write_json_atomic
from ..version import TASK_CONFIG_INITIAL_VERSION, TASK_CONFIG_VERSION

_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TaskConfigUpgradeEvent:
    task_name: str
    old_version: str
    new_version: str
    action: Literal["updated", "incompatible"]
    backup_path: Path


def _remove_legacy_run_end_time(data: dict):
    data.pop("last_run_end_time", None)


class TaskConfigUpgradeManager:
    """Upgrade task JSON while preserving a recoverable copy of old data."""

    CURRENT_VERSION = TASK_CONFIG_VERSION
    MIGRATIONS: dict[Optional[str], tuple[str, Callable[[dict], None]]] = {
        None: (TASK_CONFIG_INITIAL_VERSION, _remove_legacy_run_end_time),
    }

    def __init__(self, tasks_dir: Path):
        self._tasks_dir = tasks_dir
        self._backup_batch_dir: Optional[Path] = None

    def upgrade_file(self, task_path: Path) -> Optional[TaskConfigUpgradeEvent]:
        try:
            data = json.loads(task_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self._quarantine_invalid_file(task_path)
        if not isinstance(data, dict):
            return self._quarantine_invalid_file(task_path)

        old_version = data.get("config_version")
        if old_version == self.CURRENT_VERSION:
            return None

        task_name = data.get("task_name")
        if not isinstance(task_name, str) or not task_name:
            task_name = task_path.stem

        migration_chain = self._migration_chain(old_version)
        if migration_chain is None:
            backup_path = self._move_to_old_version(task_path)
            _logger.warning(
                "任务配置版本不兼容，已移至备份目录: %s (version=%r)",
                task_path, old_version)
            return TaskConfigUpgradeEvent(
                task_name=task_name,
                old_version=self._display_version(old_version),
                new_version=self.CURRENT_VERSION,
                action="incompatible",
                backup_path=backup_path,
            )

        backup_path = self._copy_to_old_version(task_path)
        migrated_data = dict(data)
        version = old_version
        for target_version, migrate in migration_chain:
            migrate(migrated_data)
            migrated_data["config_version"] = target_version
            version = target_version

        if version != self.CURRENT_VERSION:
            raise ValueError(
                f"任务配置迁移未达到当前版本 {self.CURRENT_VERSION}: "
                f"{version!r}")

        self._write_json_atomically(task_path, migrated_data)
        _logger.info("任务配置已升级: %s (%s -> %s)", task_name,
                     self._display_version(old_version),
                     self.CURRENT_VERSION)
        return TaskConfigUpgradeEvent(
            task_name=task_name,
            old_version=self._display_version(old_version),
            new_version=self.CURRENT_VERSION,
            action="updated",
            backup_path=backup_path,
        )

    def upgrade_document(
            self, document_path: Path,
            document: dict) -> tuple[dict, Optional[TaskConfigUpgradeEvent]]:
        """Upgrade a task bundle whose version is stored at the root."""
        old_version = document.get("config_version")
        if old_version == self.CURRENT_VERSION:
            return document, None

        migration_chain = self._migration_chain(old_version)
        if migration_chain is None:
            backup_path = self._move_to_old_version(document_path)
            _logger.warning(
                "任务配置集合版本不兼容，已移至备份目录: %s (version=%r)",
                document_path, old_version)
            return document, TaskConfigUpgradeEvent(
                task_name="任务配置集合",
                old_version=self._display_version(old_version),
                new_version=self.CURRENT_VERSION,
                action="incompatible",
                backup_path=backup_path,
            )

        backup_path = self._copy_to_old_version(document_path)
        migrated_document = dict(document)
        for task_id, task_data in document.items():
            if task_id == "config_version" or not isinstance(task_data, dict):
                continue
            migrated_task = dict(task_data)
            for _, migrate in migration_chain:
                migrate(migrated_task)
            migrated_document[task_id] = migrated_task

        migrated_document["config_version"] = self.CURRENT_VERSION
        self._write_json_atomically(document_path, migrated_document)
        _logger.info("任务配置集合已升级: %s (%s -> %s)", document_path,
                     self._display_version(old_version), self.CURRENT_VERSION)
        return migrated_document, TaskConfigUpgradeEvent(
            task_name="任务配置集合",
            old_version=self._display_version(old_version),
            new_version=self.CURRENT_VERSION,
            action="updated",
            backup_path=backup_path,
        )

    def _quarantine_invalid_file(self,
                                 task_path: Path) -> TaskConfigUpgradeEvent:
        backup_path = self._move_to_old_version(task_path)
        _logger.warning("任务配置格式无效，已移至备份目录: %s", task_path)
        return TaskConfigUpgradeEvent(
            task_name=task_path.stem,
            old_version="格式无效",
            new_version=self.CURRENT_VERSION,
            action="incompatible",
            backup_path=backup_path,
        )

    def _migration_chain(
            self, old_version: object
    ) -> Optional[list[tuple[str, Callable[[dict], None]]]]:
        current_parts = self._parse_version(self.CURRENT_VERSION)
        if current_parts is None:
            raise ValueError(f"当前任务配置版本无效: {self.CURRENT_VERSION}")

        if old_version is None:
            version = None
        elif isinstance(old_version, str):
            old_parts = self._parse_version(old_version)
            if (old_parts is None or old_parts[0] != current_parts[0]
                    or old_parts > current_parts):
                return None
            version = old_version
        else:
            return None

        chain = []
        seen_versions = set()
        while version != self.CURRENT_VERSION:
            if version in seen_versions:
                raise ValueError(f"任务配置迁移规则存在循环: {version!r}")
            seen_versions.add(version)
            step = self.MIGRATIONS.get(version)
            if step is None:
                return None
            target_version, _ = step
            target_parts = self._parse_version(target_version)
            if (target_parts is None or target_parts[0] != current_parts[0]
                    or target_parts > current_parts):
                raise ValueError(
                    f"任务配置迁移目标版本无效: {target_version!r}")
            chain.append(step)
            version = target_version
        return chain

    @staticmethod
    def _parse_version(version: object) -> Optional[tuple[int, int]]:
        if not isinstance(version, str):
            return None
        match = re.fullmatch(r"(0|[1-9]\d*)\.([a-z]+)", version)
        if match is None:
            return None
        minor = 0
        for character in match.group(2):
            minor = minor * 26 + ord(character) - ord("a") + 1
        return int(match.group(1)), minor

    @staticmethod
    def _display_version(version: object) -> str:
        return version if isinstance(version, str) else "未设置"

    def _copy_to_old_version(self, task_path: Path) -> Path:
        backup_path = self._backup_batch_directory() / task_path.name
        shutil.copy2(task_path, backup_path)
        return backup_path

    def _move_to_old_version(self, task_path: Path) -> Path:
        backup_path = self._backup_batch_directory() / task_path.name
        shutil.move(str(task_path), str(backup_path))
        return backup_path

    def _backup_batch_directory(self) -> Path:
        if self._backup_batch_dir is None:
            old_version_root = self._tasks_dir / "OldVersion"
            old_version_root.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            backup_dir = old_version_root / timestamp
            suffix = 1
            while backup_dir.exists():
                backup_dir = old_version_root / f"{timestamp}_{suffix}"
                suffix += 1
            backup_dir.mkdir()
            self._backup_batch_dir = backup_dir
        return self._backup_batch_dir

    @staticmethod
    def _write_json_atomically(path: Path, data: dict):
        write_json_atomic(path, data)
