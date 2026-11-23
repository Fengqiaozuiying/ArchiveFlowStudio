import threading
import unittest

from src.core.control_event import ControlEvent


class ControlEventTests(unittest.TestCase):

    def test_wait_resume_blocks_until_resume_is_requested(self):
        control = ControlEvent()
        control.request_pause()
        self.assertFalse(control._resume_event.is_set())
        wait_started = threading.Event()
        wait_finished = threading.Event()
        results = []

        def wait_for_resume():
            wait_started.set()
            results.append(control.wait_resume())
            wait_finished.set()

        worker = threading.Thread(target=wait_for_resume)
        worker.start()
        try:
            self.assertTrue(wait_started.wait(timeout=1))
            self.assertFalse(wait_finished.wait(timeout=0.05))
        finally:
            control.resume()
            worker.join(timeout=1)

        self.assertFalse(worker.is_alive())
        self.assertEqual(results, [True])


if __name__ == "__main__":
    unittest.main()
