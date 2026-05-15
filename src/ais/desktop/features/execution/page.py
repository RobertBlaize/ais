from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ais.desktop.features.execution.models import ExecutionSnapshot
from ais.desktop.widgets.metric_card import MetricCard
from ais.desktop.widgets.panel import Panel

if TYPE_CHECKING:
    from ais.desktop.services.api import DesktopApi


class ExecutionPage(QWidget):
    def __init__(self, api: DesktopApi) -> None:
        super().__init__()
        self._api = api

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(10)

        self._universe = QComboBox()
        self._universe.addItem("Tradable ETFs", "tradable-etfs")
        self._universe.addItem("All assets", "all")

        self._capital = QDoubleSpinBox()
        self._capital.setRange(1_000.0, 1_000_000_000.0)
        self._capital.setDecimals(0)
        self._capital.setSingleStep(10_000.0)
        self._capital.setPrefix("$")
        self._capital.setValue(100_000.0)

        self._longs = QSpinBox()
        self._longs.setRange(1, 20)
        self._longs.setValue(3)

        self._shorts = QSpinBox()
        self._shorts.setRange(1, 20)
        self._shorts.setValue(3)

        self._include_ml = QCheckBox("Use ML forecast")
        self._refresh = QPushButton("Refresh")
        self._refresh.clicked.connect(self._load)
        self._status = QLabel("Ready")
        self._status.setObjectName("MetricDetail")

        controls.addWidget(QLabel("Universe"))
        controls.addWidget(self._universe)
        controls.addWidget(QLabel("Capital"))
        controls.addWidget(self._capital)
        controls.addWidget(QLabel("Longs"))
        controls.addWidget(self._longs)
        controls.addWidget(QLabel("Shorts"))
        controls.addWidget(self._shorts)
        controls.addWidget(self._include_ml)
        controls.addWidget(self._refresh)
        controls.addWidget(self._status, stretch=1)
        layout.addLayout(controls)

        metrics = QGridLayout()
        metrics.setHorizontalSpacing(12)
        metrics.setVerticalSpacing(12)
        self._as_of = MetricCard("As Of", "-", "Forecast date")
        self._gross = MetricCard("Gross Exposure", "-", "Target book")
        self._net = MetricCard("Net Exposure", "-", "Long minus short")
        self._turnover = MetricCard("Est. Turnover", "-", "Assumes current cash")
        for index, card in enumerate([self._as_of, self._gross, self._net, self._turnover]):
            metrics.addWidget(card, 0, index)
        layout.addLayout(metrics)

        layout.addWidget(self._build_order_panel())
        layout.addWidget(self._build_monitor_panel())

        self._load()

    def _build_order_panel(self) -> QWidget:
        panel = Panel()
        title = QLabel("Target Execution Plan")
        title.setObjectName("MetricLabel")
        panel.layout.addWidget(title)

        self._orders = QTableWidget(0, 8)
        self._orders.setHorizontalHeaderLabels(
            [
                "Ticker",
                "Side",
                "Target Weight",
                "Order Weight",
                "Notional",
                "Forecast",
                "Signal",
                "Status",
            ]
        )
        self._orders.verticalHeader().setVisible(False)
        self._orders.setAlternatingRowColors(True)
        self._orders.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._orders.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._orders.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        panel.layout.addWidget(self._orders)
        return panel

    def _build_monitor_panel(self) -> QWidget:
        panel = Panel()
        title = QLabel("Execution Monitors")
        title.setObjectName("MetricLabel")
        panel.layout.addWidget(title)

        self._monitors = QTableWidget(0, 3)
        self._monitors.setHorizontalHeaderLabels(["Check", "Value", "Status"])
        self._monitors.verticalHeader().setVisible(False)
        self._monitors.setAlternatingRowColors(True)
        self._monitors.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._monitors.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._monitors.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        panel.layout.addWidget(self._monitors)
        return panel

    def _load(self) -> None:
        self._refresh.setDisabled(True)
        self._status.setText("Loading")
        try:
            snapshot = self._api.load_execution_snapshot(
                universe=str(self._universe.currentData()),
                include_ml=self._include_ml.isChecked(),
                capital=float(self._capital.value()),
                long_count=int(self._longs.value()),
                short_count=int(self._shorts.value()),
            )
        except Exception as exc:  # noqa: BLE001
            self._status.setText(f"Error: {exc}")
            self._orders.setRowCount(0)
            self._monitors.setRowCount(0)
        else:
            self._status.setText(snapshot.message)
            self._set_snapshot(snapshot)
        finally:
            self._refresh.setDisabled(False)

    def _set_snapshot(self, snapshot: ExecutionSnapshot) -> None:
        self._as_of.set_metric("As Of", snapshot.as_of.isoformat(), "Forecast date")
        self._gross.set_metric("Gross Exposure", _fmt_pct(snapshot.gross_exposure), "Target book")
        self._net.set_metric("Net Exposure", _fmt_pct(snapshot.net_exposure), "Long minus short")
        self._turnover.set_metric("Est. Turnover", _fmt_pct(snapshot.estimated_turnover), "Assumes current cash")
        self._set_orders(snapshot)
        self._set_monitors(snapshot)

    def _set_orders(self, snapshot: ExecutionSnapshot) -> None:
        self._orders.setSortingEnabled(False)
        self._orders.setRowCount(len(snapshot.rows))
        for row_index, row in enumerate(snapshot.rows):
            self._set_item(self._orders, row_index, 0, row.ticker, align_left=True)
            self._set_item(self._orders, row_index, 1, row.side, align_left=True)
            self._set_item(self._orders, row_index, 2, _fmt_pct(row.target_weight))
            self._set_item(self._orders, row_index, 3, _fmt_pct(row.order_weight))
            self._set_item(self._orders, row_index, 4, _fmt_currency(row.notional))
            self._set_item(self._orders, row_index, 5, _fmt_pct(row.forecast))
            self._set_item(self._orders, row_index, 6, _fmt_float(row.signal))
            self._set_item(self._orders, row_index, 7, row.status, align_left=True)
        self._orders.setSortingEnabled(True)
        self._resize_table(self._orders, minimum_height=220)

    def _set_monitors(self, snapshot: ExecutionSnapshot) -> None:
        self._monitors.setSortingEnabled(False)
        self._monitors.setRowCount(len(snapshot.monitors))
        for row_index, row in enumerate(snapshot.monitors):
            self._set_item(self._monitors, row_index, 0, row.check, align_left=True)
            self._set_item(self._monitors, row_index, 1, row.value, align_left=True)
            self._set_item(self._monitors, row_index, 2, row.status, align_left=True)
        self._monitors.setSortingEnabled(True)
        self._resize_table(self._monitors, minimum_height=180)

    def _resize_table(self, table: QTableWidget, minimum_height: int) -> None:
        header_height = table.horizontalHeader().height()
        frame_width = table.frameWidth() * 2
        row_total = sum(table.rowHeight(row) for row in range(table.rowCount()))
        table.setFixedHeight(max(minimum_height, header_height + row_total + frame_width + 8))

    def _set_item(
        self,
        table: QTableWidget,
        row: int,
        column: int,
        text: str,
        align_left: bool = False,
    ) -> None:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        alignment = Qt.AlignmentFlag.AlignVCenter
        alignment |= Qt.AlignmentFlag.AlignLeft if align_left else Qt.AlignmentFlag.AlignRight
        item.setTextAlignment(alignment)
        table.setItem(row, column, item)


def _fmt_pct(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    return f"{value:.2%}"


def _fmt_float(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    return f"{value:+.3f}"


def _fmt_currency(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    prefix = "-" if value < 0.0 else ""
    return f"{prefix}${abs(value):,.0f}"

