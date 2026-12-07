"""Atomic JSON persistence for mutable configuration files."""

import json
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

_logger = logging.getLogger(__name__)


def write_json_atomic(path: Path,
                      data: Any,
                      replace_retries: int = 1) -> None:
    """Write JSON atomically, retaining the previous file as a .bak copy."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False) as temp_file:
            temp_path = Path(temp_file.name)
            json.dump(data, temp_file, ensure_ascii=False, indent=2)
            temp_file.flush()
            os.fsync(temp_file.fileno())

        if path.exists():
            _copy_file_atomic(path, path.with_suffix(path.suffix + ".bak"))
        _replace_with_retry(temp_path, path, replace_retries)
        temp_path = None
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                _logger.warning("清理 JSON 临时配置失败: %s", temp_path,
                                exc_info=True)


def _copy_file_atomic(source: Path, destination: Path) -> None:
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=destination.parent,
                prefix=f".{destination.name}.",
                suffix=".tmp",
                delete=False) as temp_file:
            temp_path = Path(temp_file.name)
            with source.open("rb") as source_file:
                shutil.copyfileobj(source_file, temp_file)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        shutil.copystat(source, temp_path)
        os.replace(temp_path, destination)
        temp_path = None
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                _logger.warning("清理 JSON 备份临时文件失败: %s", temp_path,
                                exc_info=True)


def load_json_with_backup(path: Path) -> Any:
    """Load JSON, recovering from a valid .bak file when the primary is bad."""
    backup_path = path.with_suffix(path.suffix + ".bak")
    primary_error = None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        primary_error = exc
        if not backup_path.exists():
            raise

    try:
        data = json.loads(backup_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise primary_error

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(backup_path.read_bytes())
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.replace(temp_path, path)
        temp_path = None
    except OSError:
        _logger.warning("无法从备份恢复配置文件 %s", path, exc_info=True)
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink()
            except OSError:
                _logger.warning("清理 JSON 恢复临时文件失败: %s", temp_path,
                                exc_info=True)

    _logger.warning("配置文件已从备份恢复: %s", path)
    return data


def restore_json_backup(path: Path) -> None:
    """Atomically restore a file from its .bak copy without replacing the backup."""
    backup_path = path.with_suffix(path.suffix + ".bak")
    _copy_file_atomic(backup_path, path)


def _replace_with_retry(source: Path, destination: Path, attempts: int) -> None:
    for attempt in range(attempts):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.1 * (2**attempt))
