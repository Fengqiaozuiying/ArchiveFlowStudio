from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..styles import apply_style

PAGE_TITLE_SIZE = 22
PAGE_TITLE_MARGINS = (24, 20, 24, 20)
PAGE_TITLE_HINT_SPACING = 6
PAGE_TITLE_LEFT_MARGIN = PAGE_TITLE_MARGINS[0]
PAGE_TITLE_TOP_MARGIN = PAGE_TITLE_MARGINS[1]


def apply_page_title(label: QLabel, color: str | None = None) -> None:
    declarations = [
        f"font-size: {PAGE_TITLE_SIZE}px",
        "font-weight: bold",
        "background: transparent",
    ]
    if color:
        declarations.append(f"color: {color}")
    label.setStyleSheet(f"QLabel {{ {'; '.join(declarations)}; }}")


def apply_page_description(label: QLabel) -> None:
    apply_style(
        label,
        "QLabel { font-size: 13px; color: @muted@; "
        "background: transparent; }",
    )


class PageHeader(QWidget):
    def __init__(self,
                 title: str,
                 description: str | None = None,
                 parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(PAGE_TITLE_HINT_SPACING if description else 0)

        self.title_label = QLabel(title)
        apply_page_title(self.title_label)

        self._title_row = QHBoxLayout()
        self._title_row.setContentsMargins(0, 0, 0, 0)
        self._title_row.addWidget(self.title_label)
        self._title_row.addStretch()
        layout.addLayout(self._title_row)

        self.description_label = QLabel(description or "")
        if description is None:
            self.description_label.hide()
        else:
            self.description_label.setWordWrap(True)
            apply_page_description(self.description_label)
        layout.addWidget(self.description_label)

    def add_action(self, widget: QWidget) -> None:
        self._title_row.addWidget(widget)