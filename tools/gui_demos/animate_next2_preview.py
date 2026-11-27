"""Preview every HTML next2 animation in sequence."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _create_animation(definition):
    from src.utils.animate import animate

    animation_type, expressions = definition
    animation = animate(html_mode=True, len1=40, len2=16)
    animation.type = animation_type
    animation.s = expressions
    animation._reset_state()
    return animation


def main():
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import (QApplication, QLabel, QPlainTextEdit,
                                   QVBoxLayout, QWidget)

    from src.utils.animate import ANIMATE_TYPES, HTML_ANIMATE_TYPES

    class Next2Preview(QWidget):

        def __init__(self):
            super().__init__()
            self.setWindowTitle("HTML next2 动画预览")
            self.resize(760, 360)

            layout = QVBoxLayout(self)
            self.counter = QLabel()
            self.counter.setAlignment(Qt.AlignCenter)
            layout.addWidget(self.counter)

            self.preview = QLabel()
            self.preview.setAlignment(Qt.AlignCenter)
            self.preview.setMinimumHeight(130)
            self.preview.setTextFormat(Qt.RichText)
            self.preview.setStyleSheet(
                "font-size: 28px; background: white; "
                "border: 1px solid #d0d0d0; padding: 20px;")
            layout.addWidget(self.preview)

            self.html_source = QPlainTextEdit()
            self.html_source.setReadOnly(True)
            self.html_source.setMaximumHeight(90)
            self.html_source.setStyleSheet(
                "font-family: Consolas, monospace; font-size: 11px;")
            layout.addWidget(self.html_source)

            self._animations = [
                _create_animation(definition)
                for definition in ANIMATE_TYPES + HTML_ANIMATE_TYPES
            ]
            self._index = 0

            self._frame_timer = QTimer(self)
            self._frame_timer.setInterval(100)
            self._frame_timer.timeout.connect(self._render_frame)

            self._display_timer = QTimer(self)
            self._display_timer.setSingleShot(True)
            self._display_timer.timeout.connect(self._show_next)

            self._show_current()
            self._frame_timer.start()
            self._display_timer.start(10000)

        def _show_current(self):
            self.counter.setText(
                f"next2 动画 {self._index + 1}/{len(self._animations)}"
                "（每种 10 秒）")
            self._render_frame()

        def _render_frame(self):
            fragment = self._animations[self._index].next2()
            marker = ("<span style=\"font-family:'Courier New';"
                      "color:#e53935;\">|</span>")
            self.preview.setText(f"{marker}{fragment}{marker}")
            self.html_source.setPlainText(fragment)

        def _show_next(self):
            if self._index + 1 == len(self._animations):
                self._frame_timer.stop()
                self.counter.setText("全部 next2 动画预览完成")
                return

            self._index += 1
            self._show_current()
            self._display_timer.start(10000)

    app = QApplication(sys.argv)
    window = Next2Preview()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
