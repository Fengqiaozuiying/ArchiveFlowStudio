# src/gui/dialogs/__init__.py
"""
对话框包
"""

from .message_dialog import MessageDialog
from .task_conflict_dialog import TaskConflictDialog

__all__ = ["MessageDialog", "TaskConflictDialog"]
