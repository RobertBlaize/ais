from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class MetricCard(QWidget):
    def __init__(self, label: str = "", value: str = "", detail: str = "") -> None:
        super().__init__()
        self.setObjectName("MetricCard")
        self.setMinimumHeight(92)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        self._label = QLabel(label)
        self._label.setObjectName("MetricLabel")
        self._value = QLabel(value)
        self._value.setObjectName("MetricValue")
        self._detail = QLabel(detail)
        self._detail.setObjectName("MetricDetail")

        layout.addWidget(self._label)
        layout.addWidget(self._value)
        layout.addWidget(self._detail)
        layout.addStretch()

    def set_metric(self, label: str, value: str, detail: str = "") -> None:
        self._label.setText(label)
        self._value.setText(value)
        self._detail.setText(detail)

