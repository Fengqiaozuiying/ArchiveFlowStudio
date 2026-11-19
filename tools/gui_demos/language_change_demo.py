"""Manual Qt language-change event demo."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main():
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget

    from src.utils.translator import init_default_translator, set_language

    events_received = []

    class TestWidget(QWidget):

        def __init__(self, name):
            super().__init__()
            self.name = name
            self.btn = QPushButton(self.tr("保存设置"), self)
            self.lbl = QLabel(self.tr("就绪"), self)
            self._retranslate()

        def _retranslate(self):
            self.btn.setText(self.tr("保存设置"))
            self.lbl.setText(self.tr("就绪"))
            print(f"  [{self.name}._retranslate] "
                  f"btn='{self.btn.text()}' lbl='{self.lbl.text()}'")

        def changeEvent(self, event):
            if event.type() == QEvent.LanguageChange:
                print(f"  [{self.name}.changeEvent] *** LanguageChange ***")
                events_received.append(self.name)
                self._retranslate()
            super().changeEvent(event)

    class MainWindow(QWidget):

        def __init__(self):
            super().__init__()
            self.child = TestWidget("MainWindow.child")

        def changeEvent(self, event):
            if event.type() == QEvent.LanguageChange:
                print("  [MainWindow.changeEvent] *** LanguageChange ***")
                events_received.append("MainWindow")
            super().changeEvent(event)

    app = QApplication(sys.argv)
    init_default_translator("zh_cn")

    print("\n=== Creating & showing widgets ===")
    window = MainWindow()
    window.show()
    app.processEvents()
    print(f"MainWindow visible={window.isVisible()}, "
          f"child visible={window.child.isVisible()}")

    print("\n=== Switch to en_us ===")
    events_received.clear()
    print(f"set_language returned: {set_language('en_us')}")
    app.processEvents()
    print(f"Events received after processEvents: {events_received}")

    print("\n=== Direct check: ===")
    print(f"  MainWindow.child.btn.text() = '{window.child.btn.text()}'")
    print("  Direct translate('就绪') = "
          f"'{QCoreApplication.translate('MainWindow', '就绪')}'")
    print("  Direct translate('保存设置') = "
          f"'{QCoreApplication.translate('TestWidget', '保存设置')}'")
    app.quit()


if __name__ == "__main__":
    main()
