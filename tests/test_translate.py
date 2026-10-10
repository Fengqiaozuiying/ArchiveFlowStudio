import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication

app = QApplication(sys.argv)

from src.utils.translator import init_default_translator, set_language, get_current_language, discover_available_languages

print("=== Available ===")
print(discover_available_languages())

ZH_MAIN_STATUS = "就绪"
ZH_SAVE = "保存设置"

print(f"\n=== zh_cn ===")
init_default_translator("zh_cn")
print(f"current={get_current_language()}")
r1 = QCoreApplication.translate("MainWindow", ZH_MAIN_STATUS)
r2 = QCoreApplication.translate("SettingsTab", ZH_SAVE)
print(f"MainWindow.tr('{ZH_MAIN_STATUS}') = '{r1}'")
print(f"SettingsTab.tr('{ZH_SAVE}') = '{r2}'")

print(f"\n=== en_us ===")
set_language("en_us")
print(f"current={get_current_language()}")
r1 = QCoreApplication.translate("MainWindow", ZH_MAIN_STATUS)
r2 = QCoreApplication.translate("SettingsTab", ZH_SAVE)
print(f"MainWindow.tr('{ZH_MAIN_STATUS}') = '{r1}'")
print(f"SettingsTab.tr('{ZH_SAVE}') = '{r2}'")

print(f"\n=== zh_cn again ===")
set_language("zh_cn")
print(f"current={get_current_language()}")
r1 = QCoreApplication.translate("MainWindow", ZH_MAIN_STATUS)
r2 = QCoreApplication.translate("SettingsTab", ZH_SAVE)
print(f"MainWindow.tr('{ZH_MAIN_STATUS}') = '{r1}'")
print(f"SettingsTab.tr('{ZH_SAVE}') = '{r2}'")
