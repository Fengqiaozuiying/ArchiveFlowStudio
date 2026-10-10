import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

from src.utils.translator import init_default_translator, set_language
from src.controllers.task_controller import TaskController
from src.utils.path_utils import MACHINES_CONFIG_PATH
from src.gui.main_window import MainWindow

app = QApplication(sys.argv)
init_default_translator("zh_cn")

cfg = str(MACHINES_CONFIG_PATH)
window = MainWindow(cfg)
window.resize(1000, 700)
window.show()

print("\n===== Test 1: zh_cn -> en_us =====")
QTimer.singleShot(
    2000, lambda: [
        print(
            f"\n[BEFORE] MainWindow status text = '{window.status_bar._status_label.text() if hasattr(window.status_bar, '_status_label') else 'N/A'}'"
        ),
        print(
            f"[BEFORE] SettingsTab visible? {window.content.stacked.currentIndex() == window.content.PAGE_SETTINGS}"
        ),
        set_language("en_us"),
        app.processEvents(),
        print(f"[AFTER] MainWindow title = '{window.windowTitle()}'"),
    ])

print("\n===== Test 2: en_us -> zh_cn =====")
QTimer.singleShot(5000, lambda: [
    set_language("zh_cn"),
    app.processEvents(),
])

QTimer.singleShot(7000, app.quit)

sys.exit(app.exec())
