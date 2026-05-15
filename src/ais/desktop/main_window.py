from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ais.desktop.features.backtest.page import BacktestPage
from ais.desktop.features.data.page import DataPage
from ais.desktop.features.execution.page import ExecutionPage
from ais.desktop.features.forecast.page import ForecastPage
from ais.desktop.features.signals.page import SignalsPage
from ais.desktop.services.api import DesktopApi


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("AIS Desktop")
        self.resize(1240, 780)

        self._api = DesktopApi()
        self._stack = QStackedWidget()
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)

        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_sidebar())
        layout.addWidget(self._build_content(), stretch=1)
        self.setCentralWidget(root)

        self._add_page("Backtest", BacktestPage(self._api))
        self._add_page("Signals", SignalsPage(self._api))
        self._add_page("Forecast", ForecastPage(self._api))
        self._add_page("Execution", ExecutionPage(self._api))
        self._add_page("Data", DataPage(self._api))
        self._nav_group.button(0).setChecked(True)

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 18, 16, 18)
        layout.setSpacing(8)

        brand = QLabel("AIS")
        brand.setObjectName("Brand")
        brand.setFixedHeight(36)
        layout.addWidget(brand)

        divider = QFrame()
        divider.setObjectName("Divider")
        divider.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(divider)

        self._nav_layout = layout
        layout.addStretch()
        return sidebar

    def _build_content(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(2)
        self._title = QLabel("Backtest")
        self._title.setObjectName("PageTitle")
        self._subtitle = QLabel("Walk-forward strategy analysis")
        self._subtitle.setObjectName("PageSubtitle")
        title_block.addWidget(self._title)
        title_block.addWidget(self._subtitle)
        header.addLayout(title_block)
        header.addStretch()

        layout.addLayout(header)
        layout.addWidget(self._stack, stretch=1)
        return content

    def _add_page(self, label: str, page: QWidget) -> None:
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setWidget(page)

        index = self._stack.addWidget(scroll_area)
        button = QPushButton(label)
        button.setObjectName("NavButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda checked=False, page_index=index, name=label: self._show_page(page_index, name))
        self._nav_group.addButton(button, index)
        self._nav_layout.insertWidget(index + 2, button)

    def _show_page(self, index: int, label: str) -> None:
        self._stack.setCurrentIndex(index)
        self._title.setText(label)
        subtitles = {
            "Backtest": "Walk-forward strategy analysis",
            "Signals": "Signal diagnostics and ranking",
            "Forecast": "Expected return and uncertainty estimates",
            "Execution": "Target orders and operational checks",
            "Data": "Database and feature-store coverage",
        }
        self._subtitle.setText(subtitles.get(label, ""))
