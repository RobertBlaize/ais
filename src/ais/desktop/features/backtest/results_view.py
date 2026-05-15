from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ais.desktop.features.backtest.charts import EquityCurveChart
from ais.desktop.features.backtest.models import BacktestMetric, BacktestViewResult
from ais.desktop.widgets.metric_card import MetricCard
from ais.desktop.widgets.panel import Panel


class BacktestResultsView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        self._metrics_grid = QGridLayout()
        self._metrics_grid.setHorizontalSpacing(12)
        self._metrics_grid.setVerticalSpacing(12)
        self._cards = [MetricCard() for _ in range(9)]
        for index, card in enumerate(self._cards):
            self._metrics_grid.addWidget(card, index // 3, index % 3)
        layout.addLayout(self._metrics_grid)

        chart_panel = Panel()
        chart_title = QLabel("Equity Curve")
        chart_title.setObjectName("MetricLabel")
        self._chart = EquityCurveChart()
        self._chart.setMinimumHeight(360)
        chart_panel.layout.addWidget(chart_title)
        chart_panel.layout.addWidget(self._chart)
        layout.addWidget(chart_panel, stretch=1)

        self._weights = QTableWidget(0, 3)
        self._weights.setHorizontalHeaderLabels(["Ticker", "Active Weight", "Final Weight"])
        self._weights.verticalHeader().setVisible(False)
        self._weights.setAlternatingRowColors(True)
        self._weights.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._weights.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._weights.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._weights.setMinimumHeight(360)
        layout.addWidget(self._weights)

    def set_placeholder(self) -> None:
        metrics = [
            BacktestMetric("Status", "Ready", "Real backend"),
            BacktestMetric("Default", "Top / Bottom", "Expected return"),
            BacktestMetric("Book", "3 x 3", "Long / short"),
            BacktestMetric("Universe", "Tradable ETFs", "Clean asset set"),
        ]
        for index, card in enumerate(self._cards):
            if index < len(metrics):
                metric = metrics[index]
                card.set_metric(metric.label, metric.value, metric.detail)
            else:
                card.set_metric("", "", "")
        self._weights.setRowCount(0)

    def set_result(self, result: BacktestViewResult) -> None:
        for card, metric in zip(self._cards, result.metrics, strict=False):
            card.set_metric(metric.label, metric.value, metric.detail)
        self._chart.set_points(result.equity_curve, result.benchmark_curve)
        self._set_weights(result)

    def _set_weights(self, result: BacktestViewResult) -> None:
        self._weights.setRowCount(len(result.weights))
        for row_index, row in enumerate(result.weights):
            self._set_item(row_index, 0, row.ticker, align_left=True)
            self._set_item(row_index, 1, f"{row.active_weight:.2%}")
            self._set_item(row_index, 2, f"{row.final_weight:.2%}")
        self._resize_weights_table()

    def _resize_weights_table(self) -> None:
        header_height = self._weights.horizontalHeader().height()
        frame_width = self._weights.frameWidth() * 2
        row_total = sum(self._weights.rowHeight(row) for row in range(self._weights.rowCount()))
        self._weights.setFixedHeight(header_height + row_total + frame_width + 8)

    def _set_item(self, row: int, column: int, text: str, align_left: bool = False) -> None:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        alignment = Qt.AlignmentFlag.AlignVCenter
        alignment |= Qt.AlignmentFlag.AlignLeft if align_left else Qt.AlignmentFlag.AlignRight
        item.setTextAlignment(alignment)
        self._weights.setItem(row, column, item)
