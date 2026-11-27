import logging
import unittest
from unittest.mock import Mock, patch

from src.core.module_context import ModuleContext


class _FakeThread:

    def __init__(self, *args, **kwargs):
        pass

    def start(self):
        pass

    def is_alive(self):
        return False

    def join(self, timeout=None):
        pass


class ModuleContextAnimationTests(unittest.TestCase):

    def test_tick_action_reset_changes_animation(self):
        animation = Mock()
        with patch("src.core.module_context.animate",
                   return_value=animation) as animate_factory, patch(
                       "threading.Thread", _FakeThread):
            context = ModuleContext(logging.getLogger(__name__), backend="gui")

            context.tick(filename="first.txt")
            context.tick(filename="first.txt")
            self.assertEqual(animate_factory.call_count, 1)
            animation.reset.assert_not_called()

            context.tick_action("packed", "first.txt")
            animation.reset.assert_called_once_with()

            context.tick_done()
            self.assertIsNone(context._ani)


if __name__ == "__main__":
    unittest.main()
