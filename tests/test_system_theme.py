import sys
import unittest
from unittest.mock import MagicMock, patch

from src.gui.theme import resolve_theme_mode
from src.models.settings import ThemeMode


class ResolveThemeModeTests(unittest.TestCase):

    def test_explicit_theme_is_returned_unchanged(self):
        for theme in (ThemeMode.LIGHT, ThemeMode.DARK):
            with self.subTest(theme=theme):
                self.assertEqual(resolve_theme_mode(theme), theme)

    def test_system_theme_reads_windows_preference(self):
        for value, expected in ((1, ThemeMode.LIGHT), (0, ThemeMode.DARK)):
            with self.subTest(value=value):
                winreg = MagicMock()
                winreg.HKEY_CURRENT_USER = object()
                winreg.OpenKey.return_value.__enter__.return_value = object()
                winreg.QueryValueEx.return_value = (value, 0)
                with patch("src.gui.theme.sys.platform", "win32"), \
                        patch.dict(sys.modules, {"winreg": winreg}):
                    self.assertEqual(resolve_theme_mode(ThemeMode.SYSTEM),
                                     expected)

    def test_system_theme_falls_back_to_light_when_unavailable(self):
        winreg = MagicMock()
        winreg.OpenKey.side_effect = OSError("registry unavailable")
        with patch("src.gui.theme.sys.platform", "win32"), \
                patch.dict(sys.modules, {"winreg": winreg}):
            self.assertEqual(resolve_theme_mode(ThemeMode.SYSTEM),
                             ThemeMode.LIGHT)

    def test_non_windows_system_theme_falls_back_to_light(self):
        with patch("src.gui.theme.sys.platform", "linux"):
            self.assertEqual(resolve_theme_mode(ThemeMode.SYSTEM),
                             ThemeMode.LIGHT)


if __name__ == "__main__":
    unittest.main()
