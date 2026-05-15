from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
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

from ais.desktop.features.signals.models import (
    SignalEvaluationRow,
    SignalEvaluationSnapshot,
    SignalPredictionRow,
)
from ais.desktop.widgets.panel import Panel

if TYPE_CHECKING:
    from ais.desktop.services.api import DesktopApi


class SignalsPage(QWidget):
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
        self._universe.currentIndexChanged.connect(lambda _: self._on_universe_changed())

        self._include_ml = QCheckBox("Include ML")
        self._include_ml.stateChanged.connect(lambda _: self._reload_page())

        self._refresh = QPushButton("Refresh")
        self._refresh.clicked.connect(self._reload_page)

        controls.addWidget(QLabel("Universe"))
        controls.addWidget(self._universe)
        controls.addWidget(self._include_ml)
        controls.addWidget(self._refresh)
        controls.addStretch()
        layout.addLayout(controls)

        layout.addWidget(self._build_evaluation_panel())
        layout.addWidget(self._build_prediction_table_panel())

        self._update_tickers()
        self._reload_page()

    def _build_evaluation_panel(self) -> QWidget:
        panel = Panel()
        title = QLabel("Prediction Evaluation")
        title.setObjectName("MetricLabel")
        panel.layout.addWidget(title)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(10)

        self._ticker = QComboBox()
        self._ticker.currentIndexChanged.connect(lambda _: self._load_evaluation())

        self._horizon = QSpinBox()
        self._horizon.setRange(1, 26)
        self._horizon.setValue(4)
        self._horizon.setSuffix(" weeks")

        self._threshold = QDoubleSpinBox()
        self._threshold.setRange(0.0, 1.0)
        self._threshold.setDecimals(2)
        self._threshold.setSingleStep(0.05)
        self._threshold.setValue(0.25)

        self._evaluate = QPushButton("Evaluate")
        self._evaluate.clicked.connect(self._load_evaluation)

        self._evaluation_status = QLabel("Ready")
        self._evaluation_status.setObjectName("MetricDetail")

        controls.addWidget(QLabel("Ticker"))
        controls.addWidget(self._ticker)
        controls.addWidget(QLabel("Horizon"))
        controls.addWidget(self._horizon)
        controls.addWidget(QLabel("Signal threshold"))
        controls.addWidget(self._threshold)
        controls.addWidget(self._evaluate)
        controls.addWidget(self._evaluation_status, stretch=1)
        panel.layout.addLayout(controls)

        self._evaluation_table = QTableWidget(0, 14)
        self._evaluation_table.setHorizontalHeaderLabels(
            [
                "Signal",
                "Trades",
                "Accuracy",
                "Precision Up",
                "Recall Up",
                "Precision Down",
                "Recall Down",
                "Information Coefficient",
                "Avg Return After Up Signal",
                "Avg Return After Down Signal",
                "True Positive",
                "False Positive",
                "False Negative",
                "True Negative",
            ]
        )
        self._evaluation_table.verticalHeader().setVisible(False)
        self._evaluation_table.setAlternatingRowColors(True)
        self._evaluation_table.setWordWrap(False)
        self._evaluation_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._evaluation_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._evaluation_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self._evaluation_table.setMinimumHeight(220)
        _set_column_widths(
            self._evaluation_table,
            [190, 110, 120, 150, 130, 170, 150, 210, 250, 270, 140, 150, 150, 140],
        )
        panel.layout.addWidget(self._evaluation_table)
        return panel

    def _build_prediction_table_panel(self) -> QWidget:
        panel = Panel()
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Prediction Rows")
        title.setObjectName("MetricLabel")
        self._prediction_status = QLabel("Latest 200 rows")
        self._prediction_status.setObjectName("MetricDetail")
        header.addWidget(title)
        header.addWidget(self._prediction_status, stretch=1)
        panel.layout.addLayout(header)

        self._prediction_table = QTableWidget(0, 11)
        self._prediction_table.setHorizontalHeaderLabels(
            [
                "Signal",
                "Ticker",
                "Signal Date",
                "Outcome Date",
                "Value",
                "Predicted Direction",
                "Current Price",
                "Future Price",
                "Future Return",
                "Actual Direction",
                "Correct",
            ]
        )
        self._prediction_table.verticalHeader().setVisible(False)
        self._prediction_table.setAlternatingRowColors(True)
        self._prediction_table.setWordWrap(False)
        self._prediction_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._prediction_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._prediction_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self._prediction_table.setMinimumHeight(260)
        _set_column_widths(
            self._prediction_table,
            [190, 90, 140, 150, 130, 180, 140, 140, 150, 160, 100],
        )
        panel.layout.addWidget(self._prediction_table)
        return panel

    def _on_universe_changed(self) -> None:
        self._update_tickers()
        self._reload_page()

    def _update_tickers(self) -> None:
        current = str(self._ticker.currentText()) if hasattr(self, "_ticker") else ""
        tickers = self._api.load_signal_tickers(str(self._universe.currentData()))
        self._ticker.blockSignals(True)
        self._ticker.clear()
        for ticker in tickers:
            self._ticker.addItem(ticker, ticker)
        if current:
            index = self._ticker.findText(current)
            if index >= 0:
                self._ticker.setCurrentIndex(index)
        elif self._ticker.findText("SPY") >= 0:
            self._ticker.setCurrentIndex(self._ticker.findText("SPY"))
        self._ticker.blockSignals(False)

    def _reload_page(self) -> None:
        self._load_evaluation()

    def _load_evaluation(self) -> None:
        ticker = str(self._ticker.currentData() or "")
        if not ticker:
            self._evaluation_status.setText("No ticker selected")
            self._set_evaluation(
                SignalEvaluationSnapshot(
                    ticker="",
                    horizon_weeks=int(self._horizon.value()),
                    threshold=float(self._threshold.value()),
                    rows=[],
                    predictions=[],
                    prediction_count=0,
                )
            )
            return

        self._evaluate.setDisabled(True)
        self._refresh.setDisabled(True)
        self._evaluation_status.setText("Evaluating")
        try:
            evaluation = self._api.load_signal_evaluation(
                ticker=ticker,
                include_ml=self._include_ml.isChecked(),
                threshold=float(self._threshold.value()),
                horizon_weeks=int(self._horizon.value()),
            )
        except Exception as exc:  # noqa: BLE001
            self._evaluation_status.setText(f"Error: {exc}")
            self._set_evaluation(
                SignalEvaluationSnapshot(
                    ticker=ticker,
                    horizon_weeks=int(self._horizon.value()),
                    threshold=float(self._threshold.value()),
                    rows=[],
                    predictions=[],
                    prediction_count=0,
                )
            )
        else:
            self._evaluation_status.setText(evaluation.message)
            self._set_evaluation(evaluation)
        finally:
            self._evaluate.setDisabled(False)
            self._refresh.setDisabled(False)

    def _set_evaluation(self, evaluation: SignalEvaluationSnapshot) -> None:
        self._evaluation_table.setSortingEnabled(False)
        self._evaluation_table.setRowCount(len(evaluation.rows))
        for row_index, row in enumerate(evaluation.rows):
            self._set_evaluation_row(row_index, row)
        self._evaluation_table.setSortingEnabled(True)
        self._resize_table(self._evaluation_table, minimum_height=220)
        self._set_predictions(evaluation)

    def _set_evaluation_row(self, row_index: int, row: SignalEvaluationRow) -> None:
        self._set_item(self._evaluation_table, row_index, 0, row.signal_name, align_left=True)
        self._set_item(self._evaluation_table, row_index, 1, f"{row.trades:,}")
        self._set_item(self._evaluation_table, row_index, 2, _fmt_pct(row.accuracy))
        self._set_item(self._evaluation_table, row_index, 3, _fmt_pct(row.precision_up))
        self._set_item(self._evaluation_table, row_index, 4, _fmt_pct(row.recall_up))
        self._set_item(self._evaluation_table, row_index, 5, _fmt_pct(row.precision_down))
        self._set_item(self._evaluation_table, row_index, 6, _fmt_pct(row.recall_down))
        self._set_item(self._evaluation_table, row_index, 7, _fmt_float(row.information_coefficient))
        self._set_item(self._evaluation_table, row_index, 8, _fmt_pct(row.avg_return_after_up_signal))
        self._set_item(self._evaluation_table, row_index, 9, _fmt_pct(row.avg_return_after_down_signal))
        self._set_item(self._evaluation_table, row_index, 10, f"{row.true_positive:,}")
        self._set_item(self._evaluation_table, row_index, 11, f"{row.false_positive:,}")
        self._set_item(self._evaluation_table, row_index, 12, f"{row.false_negative:,}")
        self._set_item(self._evaluation_table, row_index, 13, f"{row.true_negative:,}")

    def _set_predictions(self, evaluation: SignalEvaluationSnapshot) -> None:
        self._prediction_status.setText(
            f"Showing latest {len(evaluation.predictions):,} of {evaluation.prediction_count:,} rows"
        )
        self._prediction_table.setSortingEnabled(False)
        self._prediction_table.setRowCount(len(evaluation.predictions))
        for row_index, row in enumerate(evaluation.predictions):
            self._set_prediction_row(row_index, row)
        self._prediction_table.setSortingEnabled(True)
        self._resize_table(self._prediction_table, minimum_height=260)

    def _set_prediction_row(self, row_index: int, row: SignalPredictionRow) -> None:
        self._set_item(self._prediction_table, row_index, 0, row.signal_name, align_left=True)
        self._set_item(self._prediction_table, row_index, 1, row.ticker, align_left=True)
        self._set_item(self._prediction_table, row_index, 2, row.signal_date.isoformat(), align_left=True)
        self._set_item(self._prediction_table, row_index, 3, row.outcome_date.isoformat(), align_left=True)
        self._set_item(self._prediction_table, row_index, 4, _fmt_float(row.signal_value))
        self._set_item(self._prediction_table, row_index, 5, row.predicted_direction, align_left=True)
        self._set_item(self._prediction_table, row_index, 6, f"${row.current_price:,.2f}")
        self._set_item(self._prediction_table, row_index, 7, f"${row.future_price:,.2f}")
        self._set_item(self._prediction_table, row_index, 8, _fmt_pct(row.future_return))
        self._set_item(self._prediction_table, row_index, 9, row.actual_direction, align_left=True)
        self._set_item(self._prediction_table, row_index, 10, "Yes" if row.correct else "No", align_left=True)

    def _resize_table(self, table: QTableWidget, minimum_height: int) -> None:
        header_height = table.horizontalHeader().height()
        frame_width = table.frameWidth() * 2
        row_total = sum(table.rowHeight(row) for row in range(table.rowCount()))
        scrollbar_height = table.horizontalScrollBar().sizeHint().height()
        table_height = max(
            minimum_height,
            header_height + row_total + scrollbar_height + frame_width + 8,
        )
        table.setFixedHeight(table_height)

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
    return f"{value:.1%}"


def _fmt_float(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    return f"{value:+.3f}"


def _set_column_widths(table: QTableWidget, widths: list[int]) -> None:
    for column, width in enumerate(widths):
        table.setColumnWidth(column, width)
