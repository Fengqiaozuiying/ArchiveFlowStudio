"""GUI integration tests for the paginated completed-records tab."""

import os
import unittest
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QApplication

from src.gui.content.completed_records_tab import CompletedRecordsTab


class _FakeController(QObject):
    completed_records_updated = Signal(str)
    completed_records_error = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.records = []

    def get_completed_records(self, _task_id):
        return list(self.records)


class CompletedRecordsTabTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_pagination_and_deferred_refresh_when_page_is_open(self):
        controller = _FakeController()
        controller.records = [{
            "batch": "A",
            "kind": "folder",
            "folder_name": f"folder-{index}",
            "summary": "done",
        } for index in range(21)]
        tab = CompletedRecordsTab("task", controller)
        tab.resize(900, 600)
        tab.show()
        self.app.processEvents()
        tab.refresh(show_latest=True)
        self.app.processEvents()

        expected_last_page_size = len(controller.records) % tab._page_size
        if expected_last_page_size == 0:
            expected_last_page_size = tab._page_size
        self.assertEqual(tab.table.rowCount(), expected_last_page_size)
        self.assertEqual(
            tab.range_label.text(),
            f"{len(controller.records) - expected_last_page_size + 1}-"
            f"{len(controller.records)}/{len(controller.records)}")
        self.assertEqual(tab.table.verticalScrollBarPolicy(),
                         Qt.ScrollBarAlwaysOff)
        self.assertEqual(tab.table.horizontalScrollBarPolicy(),
                         Qt.ScrollBarAlwaysOff)

        refresh = Mock(wraps=tab.refresh)
        tab.refresh = refresh
        controller.completed_records_updated.emit("task")
        self.app.processEvents()
        refresh.assert_not_called()
        self.assertTrue(tab._stale)

        tab.hide()
        tab.show()
        self.app.processEvents()
        refresh.assert_called_once_with(show_latest=True)
        self.assertFalse(tab._stale)
        tab.close()

    def test_batch_rows_show_sequence_and_summary_time_range(self):
        controller = _FakeController()
        controller.records = [{
            "batch": "C",
            "sequence": 1,
            "kind": "folder",
            "folder_name": "archive",
            "start_time": "2026-01-01T10:00:00",
            "end_time": "2026-01-01T10:03:00",
            "summary": "模块A：pass, 模块B：跳过",
        }, {
            "batch": "C",
            "kind": "summary",
            "start_time": "2026-01-01T09:59:00",
            "end_time": "2026-01-01T10:04:00",
            "summary": "批次 summary",
        }]
        tab = CompletedRecordsTab("task", controller)
        tab.resize(900, 500)
        tab.show()
        self.app.processEvents()
        tab.refresh()

        self.assertEqual(tab.table.item(0, 0).text(), "C-1")
        self.assertEqual(tab.table.item(0, 4).text(),
                         "模块A：pass, 模块B：跳过")
        self.assertEqual(tab.table.item(1, 1).text(), "批次总结")
        self.assertEqual(tab.table.item(1, 2).text(),
                         "2026-01-01 09:59:00")
        self.assertEqual(tab.table.item(1, 3).text(),
                         "2026-01-01 10:04:00")
        tab.close()

    def test_page_capacity_is_measured_after_empty_state_becomes_table(self):
        controller = _FakeController()
        tab = CompletedRecordsTab("task", controller)
        tab.resize(900, 600)
        tab.show()
        self.app.processEvents()

        controller.records = [{
            "batch": "A",
            "sequence": index,
            "kind": "folder",
            "folder_name": f"folder-{index}",
            "summary": "done",
        } for index in range(1, 51)]
        tab.refresh(show_latest=True)

        self.assertGreater(tab._page_size, 1)
        expected_rows = len(controller.records) % tab._page_size
        if expected_rows == 0:
            expected_rows = tab._page_size
        self.assertEqual(tab.table.rowCount(), expected_rows)
        tab.close()


if __name__ == "__main__":
    unittest.main()
