# src/models/folder.py
"""
文件夹数据模型
"""

from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

from .enums import FolderStatus, ArchiveStatus


@dataclass
class FolderInfo:
    """
    文件夹信息数据类
    """
    index: int
    path: str
    name: str
    modified_time: str

    # CC任务相关
    cc_status: str = "等待中"
    cc_files: int = 0
    cc_processed: int = 0
    cc_skipped: int = 0

    # 压缩任务相关
    archive_status: str = "等待中"
    archive_path: str = ""
    archive_size: str = ""
    archive_files: int = 0

    # 其他
    is_completed: bool = False
    error_message: str = ""

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'index': self.index,
            'path': self.path,
            'name': self.name,
            'modified_time': self.modified_time,
            'cc_status': self.cc_status,
            'cc_files': self.cc_files,
            'archive_status': self.archive_status,
            'archive_path': self.archive_path,
            'archive_size': self.archive_size,
            'is_completed': self.is_completed,
            'error_message': self.error_message
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'FolderInfo':
        """从字典创建实例"""
        return cls(index=data.get('index', 0),
                   path=data.get('path', ''),
                   name=data.get('name', ''),
                   modified_time=data.get('modified_time', ''),
                   cc_status=data.get('cc_status', '等待中'),
                   cc_files=data.get('cc_files', 0),
                   archive_status=data.get('archive_status', '等待中'),
                   archive_path=data.get('archive_path', ''),
                   archive_size=data.get('archive_size', ''),
                   is_completed=data.get('is_completed', False),
                   error_message=data.get('error_message', ''))

    def update_cc_status(self, status: str, files: int = None):
        """更新CC状态"""
        self.cc_status = status
        if files is not None:
            self.cc_files = files
            self.cc_processed += 1

    def update_archive_status(self,
                              status: str,
                              path: str = None,
                              size: str = None):
        """更新压缩状态"""
        self.archive_status = status
        if path:
            self.archive_path = path
        if size:
            self.archive_size = size
        if status == "✓ 已完成":
            self.is_completed = True

    def get_summary(self) -> str:
        """获取摘要信息"""
        return f"[{self.index}] {self.name} | CC: {self.cc_status} | AR: {self.archive_status}"


@dataclass
class FolderStats:
    """
    文件夹统计信息
    """
    total: int = 0
    processed: int = 0
    completed: int = 0
    failed: int = 0
    skipped: int = 0

    @property
    def progress_percent(self) -> float:
        """获取进度百分比"""
        if self.total == 0:
            return 0.0
        return (self.processed / self.total) * 100

    @property
    def remaining(self) -> int:
        """获取剩余数量"""
        return self.total - self.processed

    def update(self, folder: FolderInfo):
        """更新统计信息"""
        self.processed += 1
        if folder.is_completed:
            self.completed += 1
        elif folder.archive_status == "✗ 错误":
            self.failed += 1
        elif "跳过" in folder.archive_status:
            self.skipped += 1

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'total': self.total,
            'processed': self.processed,
            'completed': self.completed,
            'failed': self.failed,
            'skipped': self.skipped,
            'progress': self.progress_percent,
            'remaining': self.remaining
        }
