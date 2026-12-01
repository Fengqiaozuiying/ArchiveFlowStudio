"""Per-task completed-run history persistence."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Optional

from ..utils.path_utils import get_configs_dir


class CompletedRecordStore:
    """Stores bounded, append-only run records for individual tasks."""

    def __init__(self, directory: Optional[Path] = None):
        self._directory = directory

    @property
    def directory(self) -> Path:
        return self._directory or get_configs_dir() / "completed_records"

    def load(self, task_id: str, max_records: Optional[int] = None) -> list:
        document = self._read_document(task_id)
        records = document["records"]
        if max_records is None:
            return records

        limit = self._validate_limit(max_records)
        trimmed = records[-limit:] if limit else []
        if trimmed != records:
            document["records"] = trimmed
            self._write_document(task_id, document)
        return trimmed

    def append_batch(self,
                     task_id: str,
                     folder_records: list[dict],
                     summary: str,
                     max_records: int,
                     summary_start_time: str = "",
                     summary_end_time: str = "") -> tuple[str, list]:
        limit = self._validate_limit(max_records)
        document = self._read_document(task_id)
        batch = self._next_batch(document["last_batch"])
        additions = []
        for sequence, record in enumerate(folder_records, start=1):
            additions.append({
                **record,
                "batch": batch,
                "sequence": sequence,
                "kind": "folder",
            })
        additions.append({
            "batch": batch,
            "kind": "summary",
            "summary": summary,
            "start_time": summary_start_time,
            "end_time": summary_end_time,
        })

        records = document["records"] + additions
        document["last_batch"] = batch
        document["records"] = records[-limit:] if limit else []
        self._write_document(task_id, document)
        return batch, document["records"]

    def delete(self, task_id: str):
        path = self._path(task_id)
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    def _read_document(self, task_id: str) -> dict[str, Any]:
        path = self._path(task_id)
        if not path.exists():
            return {"last_batch": None, "records": []}

        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ValueError("完成记录文件必须是 JSON 对象")
        records = document.get("records")
        if not isinstance(records, list) or not all(
                isinstance(record, dict) for record in records):
            raise ValueError("完成记录列表格式无效")
        current_batch = None
        sequence = 0
        batch_start_times = []
        batch_end_times = []
        for record in records:
            kind = record.get("kind")
            if kind == "summary":
                if record.get("batch") == current_batch:
                    if not record.get("start_time") and batch_start_times:
                        record["start_time"] = min(batch_start_times)
                    if not record.get("end_time") and batch_end_times:
                        record["end_time"] = max(batch_end_times)
                current_batch = None
                sequence = 0
                batch_start_times = []
                batch_end_times = []
                continue
            if kind != "folder":
                current_batch = None
                sequence = 0
                batch_start_times = []
                batch_end_times = []
                continue
            batch = record.get("batch")
            if batch != current_batch:
                current_batch = batch
                sequence = 0
                batch_start_times = []
                batch_end_times = []
            start_time = record.get("start_time")
            end_time = record.get("end_time")
            if isinstance(start_time, str) and start_time:
                batch_start_times.append(start_time)
            if isinstance(end_time, str) and end_time:
                batch_end_times.append(end_time)
            stored_sequence = record.get("sequence")
            if (isinstance(stored_sequence, int)
                    and not isinstance(stored_sequence, bool)
                    and stored_sequence > 0):
                sequence = max(sequence, stored_sequence)
            else:
                sequence += 1
                record["sequence"] = sequence
        last_batch = document.get("last_batch")
        if last_batch is not None and (not isinstance(last_batch, str)
                                       or len(last_batch) != 1
                                       or last_batch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            raise ValueError("完成记录批次编号无效")
        return {
            "last_batch": last_batch,
            "records": records,
        }

    def _write_document(self, task_id: str, document: dict[str, Any]):
        path = self._path(task_id)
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
                json.dump(document,
                          temp_file,
                          ensure_ascii=False,
                          indent=2)
                temp_file.flush()
                os.fsync(temp_file.fileno())
            os.replace(temp_path, path)
            temp_path = None
        finally:
            if temp_path is not None:
                try:
                    temp_path.unlink()
                except FileNotFoundError:
                    pass

    def _path(self, task_id: str) -> Path:
        task_id = str(task_id)
        safe_id = "".join(char for char in task_id
                          if char.isalnum() or char in "-_")
        if not safe_id or safe_id != task_id:
            raise ValueError(f"无效的任务 ID: {task_id!r}")
        return self.directory / f"{safe_id}.json"

    @staticmethod
    def _validate_limit(limit: int) -> int:
        limit = int(limit)
        if not 0 <= limit <= 200:
            raise ValueError("完成记录保留数量必须在 0 到 200 之间")
        return limit

    @staticmethod
    def _next_batch(last_batch: Optional[str]) -> str:
        if last_batch is None or last_batch == "Z":
            return "A"
        return chr(ord(last_batch) + 1)
