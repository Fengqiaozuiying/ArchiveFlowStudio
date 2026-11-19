"""Manual full-application GUI smoke test."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main():
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from src.gui.main_window import MainWindow
    from src.utils.path_utils import MACHINES_CONFIG_PATH
    from src.utils.translator import init_default_translator, set_language

    app = QApplication(sys.argv)
    init_default_translator("zh_cn")

    window = MainWindow(str(MACHINES_CONFIG_PATH))
    window.resize(1000, 700)
    window.show()

    def switch_to_english():
        status_label = getattr(window.status_bar, "_status_label", None)
        print(f"\n[BEFORE] MainWindow status text = "
              f"'{status_label.text() if status_label else 'N/A'}'")
        print("[BEFORE] SettingsTab visible? "
              f"{window.content.stacked.currentIndex() == window.content.PAGE_SETTINGS}")
        set_language("en_us")
        app.processEvents()
        print(f"[AFTER] MainWindow title = '{window.windowTitle()}'")

    QTimer.singleShot(2000, switch_to_english)
    QTimer.singleShot(5000, lambda: set_language("zh_cn"))
    QTimer.singleShot(7000, app.quit)
    app.exec()


if __name__ == "__main__":
    main()
