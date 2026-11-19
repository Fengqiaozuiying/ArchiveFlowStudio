"""Manual application translation smoke test."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main():
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import QApplication

    from src.utils.translator import (discover_available_languages,
                                      get_current_language,
                                      init_default_translator, set_language)

    app = QApplication(sys.argv)
    print("=== Available ===")
    print(discover_available_languages())

    main_status = "就绪"
    save_label = "保存设置"

    for language in ("zh_cn", "en_us", "zh_cn"):
        if language == "zh_cn" and get_current_language() != language:
            init_default_translator(language)
        elif language != get_current_language():
            set_language(language)

        print(f"\n=== {language} ===")
        print(f"current={get_current_language()}")
        print("MainWindow status = "
              f"'{QCoreApplication.translate('MainWindow', main_status)}'")
        print("SettingsTab save = "
              f"'{QCoreApplication.translate('SettingsTab', save_label)}'")

    app.quit()


if __name__ == "__main__":
    main()
