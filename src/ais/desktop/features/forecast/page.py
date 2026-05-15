from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ais.desktop.features.forecast.models import ForecastSnapshot
from ais.desktop.widgets.metric_card import MetricCard
from ais.desktop.widgets.panel import Panel

if TYPE_CHECKING:
    from ais.desktop.services.api import DesktopApi


class ForecastPage(QWidget):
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

        self._include_ml = QCheckBox("Include ML composite")
        self._refresh = QPushButton("Refresh")
        self._refresh.clicked.connect(self._load)
        self._status = QLabel("Ready")
        self._status.setObjectName("MetricDetail")

        controls.addWidget(QLabel("Universe"))
        controls.addWidget(self._universe)
        controls.addWidget(self._include_ml)
        controls.addWidget(self._refresh)
        controls.addWidget(self._status, stretch=1)
        layout.addLayout(controls)

        metrics = QGridLayout()
        metrics.setHorizontalSpacing(12)
        metrics.setVerticalSpacing(12)
        self._as_of = MetricCard("As Of", "-", "Price data date")
        self._window = MetricCard("Forecast Window", "-", "Weekly open to close")
        self._assets = MetricCard("Assets", "-", "Forecast universe")
        self._top = MetricCard("Top Forecast", "-", "Highest weekly alpha")
        self._uncertainty = MetricCard("Median Uncertainty", "-", "Weekly residual risk")
        for index, card in enumerate(
            [self._as_of, self._window, self._assets, self._top, self._uncertainty]
        ):
            metrics.addWidget(card, 0, index)
        layout.addLayout(metrics)

        panel = Panel()
        title = QLabel("Expected Return Forecast")
        title.setObjectName("MetricLabel")
        panel.layout.addWidget(title)

        self._table = QTableWidget(0, 7)
        self._table.setHorizontalHeaderLabels(
            [
                "Ticker",
                "Signal",
                "Expected Weekly Alpha",
                "Annualized Alpha",
                "Uncertainty",
                "Training Weeks",
                "Direction",
            ]
        )
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        panel.layout.addWidget(self._table)
        layout.addWidget(panel)

        self._load()

    def _load(self) -> None:
        self._refresh.setDisabled(True)
        self._status.setText("Loading")
        try:
            snapshot = self._api.load_forecast(
                universe=str(self._universe.currentData()),
                include_ml=self._include_ml.isChecked(),
            )
        except Exception as exc:  # noqa: BLE001
            self._status.setText(f"Error: {exc}")
            self._table.setRowCount(0)
        else:
            self._status.setText(snapshot.message)
            self._set_snapshot(snapshot)
        finally:
            self._refresh.setDisabled(False)

    def _set_snapshot(self, snapshot: ForecastSnapshot) -> None:
        self._as_of.set_metric("As Of", snapshot.as_of.isoformat(), "Completed week close")
        self._window.set_metric(
            "Forecast Window",
            f"{snapshot.target_start.isoformat()} to {snapshot.target_end.isoformat()}",
            "Weekly open to close",
        )
        self._assets.set_metric("Assets", f"{len(snapshot.rows):,}", "Forecast universe")
        top = snapshot.rows[0] if snapshot.rows else None
        self._top.set_metric(
            "Top Forecast",
            top.ticker if top else "-",
            _fmt_pct(top.expected_weekly_return) if top else "",
        )
        uncertainties = [row.uncertainty for row in snapshot.rows]
        median_uncertainty = sorted(uncertainties)[len(uncertainties) // 2] if uncertainties else math.nan
        self._uncertainty.set_metric(
            "Median Uncertainty",
            _fmt_pct(median_uncertainty),
            "Weekly residual risk",
        )
        self._set_rows(snapshot)

    def _set_rows(self, snapshot: ForecastSnapshot) -> None:
        self._table.setSortingEnabled(False)
        self._table.setRowCount(len(snapshot.rows))
        for row_index, row in enumerate(snapshot.rows):
            self._set_item(row_index, 0, row.ticker, align_left=True)
            self._set_item(row_index, 1, _fmt_float(row.signal))
            self._set_item(row_index, 2, _fmt_pct(row.expected_weekly_return))
            self._set_item(row_index, 3, _fmt_pct(row.annualized_return))
            self._set_item(row_index, 4, _fmt_pct(row.uncertainty))
            self._set_item(row_index, 5, f"{row.training_observations:,}")
            self._set_item(row_index, 6, row.direction, align_left=True)
        self._table.setSortingEnabled(True)
        self._resize_table()

    def _resize_table(self) -> None:
        header_height = self._table.horizontalHeader().height()
        frame_width = self._table.frameWidth() * 2
        row_total = sum(self._table.rowHeight(row) for row in range(self._table.rowCount()))
        self._table.setFixedHeight(max(280, header_height + row_total + frame_width + 8))

    def _set_item(self, row: int, column: int, text: str, align_left: bool = False) -> None:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        alignment = Qt.AlignmentFlag.AlignVCenter
        alignment |= Qt.AlignmentFlag.AlignLeft if align_left else Qt.AlignmentFlag.AlignRight
        item.setTextAlignment(alignment)
        self._table.setItem(row, column, item)


def _fmt_pct(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    return f"{value:.2%}"


def _fmt_float(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    return f"{value:+.3f}"
