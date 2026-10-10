import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QLabel
from PySide6.QtCore import QEvent, QCoreApplication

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
        print(
            f"  [{self.name}._retranslate] btn='{self.btn.text()}' lbl='{self.lbl.text()}'"
        )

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
w = MainWindow()
w.show()
QApplication.processEvents()
print(
    f"MainWindow visible={w.isVisible()}, child visible={w.child.isVisible()}")

print("\n=== Switch to en_us ===")
events_received.clear()
ok = set_language("en_us")
print(f"set_language returned: {ok}")
QApplication.processEvents()
print(f"Events received after processEvents: {events_received}")

print("\n=== Direct check: ===")
print(f"  MainWindow.child.btn.text() = '{w.child.btn.text()}'")
print(
    f"  Direct translate('就绪') = '{QCoreApplication.translate('MainWindow', '就绪')}'"
)
print(
    f"  Direct translate('保存设置') = '{QCoreApplication.translate('TestWidget', '保存设置')}'"
)

app.quit()
