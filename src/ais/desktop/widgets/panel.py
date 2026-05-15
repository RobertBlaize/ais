from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget


class Panel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Panel")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(14, 14, 14, 14)
        self.layout.setSpacing(12)

