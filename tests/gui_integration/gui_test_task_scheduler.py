"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import threading
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from src.controllers.task_scheduler import TaskScheduler


class TaskSchedulerTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.scheduler = TaskScheduler()
        self.addCleanup(self.scheduler.shutdown)

    def test_queue_preserves_fifo_and_avoids_duplicate_entries(self):
        self.assertTrue(self.scheduler.enqueue("first"))
        self.assertFalse(self.scheduler.enqueue("first"))
        self.assertTrue(self.scheduler.enqueue("second"))

        self.assertEqual(self.scheduler.queued_task_ids(),
                         ["first", "second"])
        self.assertEqual(self.scheduler.peek_queued(), "first")
        self.assertFalse(self.scheduler.pop_queued("second"))
        self.assertTrue(self.scheduler.pop_queued("first"))
        self.assertEqual(self.scheduler.queued_task_ids(), ["second"])
        self.assertEqual(self.scheduler.peek_queued(), "second")
        self.assertTrue(self.scheduler.remove_queued("second"))
        self.assertIsNone(self.scheduler.peek_queued())

    def test_countdown_ticks_and_finishes_on_scheduler_thread(self):
        ticks = []
        finished = []
        main_thread_id = threading.get_ident()
        tick_thread_ids = []
        self.scheduler.countdown_tick.connect(
            lambda task_id, remaining: (
                ticks.append((task_id, remaining)),
                tick_thread_ids.append(threading.get_ident())))

        loop = QEventLoop()
        self.scheduler.countdown_finished.connect(
            lambda task_id: (finished.append(task_id), loop.quit()))
        QTimer.singleShot(3000, loop.quit)

        self.scheduler.start_countdown("task", 1)
        loop.exec()

        self.assertEqual(ticks, [("task", 1), ("task", 0)])
        self.assertEqual(finished, ["task"])
        self.assertEqual(tick_thread_ids, [main_thread_id, main_thread_id])

    def test_scheduled_callback_runs_and_can_be_cancelled(self):
        called = []
        self.scheduler.schedule_once("run", 0, lambda: called.append("run"))
        self.scheduler.schedule_once(
            "cancel", 0, lambda: called.append("cancel"))
        self.scheduler.cancel_scheduled("cancel")

        self.app.processEvents()

        self.assertEqual(called, ["run"])


if __name__ == "__main__":
    unittest.main()
