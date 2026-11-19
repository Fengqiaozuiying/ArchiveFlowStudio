"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication

from src.gui.content.settings_tab import SettingsTab
from src.utils.translator import get_current_language, set_language


class SettingsLanguageSwitchTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_saving_language_retranslates_settings_tab_and_hints(self):
        original_language = get_current_language()
        self.assertTrue(set_language("zh_cn"))
        settings_tab = SettingsTab()

        try:
            settings_tab.lang_combo.setCurrentIndex(0)
            settings_tab.lang_combo.setCurrentIndex(1)
            self.assertEqual(get_current_language(), "zh_cn")

            self.assertTrue(set_language("en_us"))
            self.app.processEvents()

            self.assertEqual(get_current_language(), "en_us")
            self.assertEqual(settings_tab.max_parallel_label.text(),
                             "Max concurrent tasks:")
            self.assertEqual(settings_tab.sidebar_logo_check.text(),
                             "Show GIF logo in sidebar")
            self.app.sendEvent(settings_tab.lang_combo, QEvent(QEvent.Enter))
            self.assertEqual(settings_tab.hint_label.text(),
                             "Choose an interface language, then click Save "
                             "Settings to apply it.")
        finally:
            set_language(original_language)
            settings_tab.close()


if __name__ == "__main__":
    unittest.main()
