from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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

from ais.desktop.features.data.models import DataSnapshot, DatasetStatusRow
from ais.desktop.widgets.metric_card import MetricCard
from ais.desktop.widgets.panel import Panel

if TYPE_CHECKING:
    from ais.desktop.services.api import DesktopApi


class DataPage(QWidget):
    def __init__(self, api: DesktopApi) -> None:
        super().__init__()
        self._api = api

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        self._refresh = QPushButton("Refresh")
        self._refresh.clicked.connect(self._load)
        self._status = QLabel("Ready")
        self._status.setObjectName("MetricDetail")
        controls.addWidget(self._refresh)
        controls.addWidget(self._status, stretch=1)
        layout.addLayout(controls)

        metrics = QGridLayout()
        metrics.setHorizontalSpacing(12)
        metrics.setVerticalSpacing(12)
        self._price_rows = MetricCard("Price Rows", "-", "daily_bars")
        self._price_tickers = MetricCard("Tickers", "-", "daily_bars")
        self._price_start = MetricCard("Start", "-", "daily_bars")
        self._price_end = MetricCard("End", "-", "daily_bars")
        for index, card in enumerate(
            [self._price_rows, self._price_tickers, self._price_start, self._price_end]
        ):
            metrics.addWidget(card, 0, index)
        layout.addLayout(metrics)

        panel = Panel()
        title = QLabel("Database Tables")
        title.setObjectName("MetricLabel")
        panel.layout.addWidget(title)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["Dataset", "Rows", "Entities", "Start", "End", "Status"]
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
            snapshot = self._api.load_data_snapshot()
        except Exception as exc:  # noqa: BLE001
            self._status.setText(f"Error: {exc}")
            self._table.setRowCount(0)
        else:
            self._status.setText(snapshot.message)
            self._set_snapshot(snapshot)
        finally:
            self._refresh.setDisabled(False)

    def _set_snapshot(self, snapshot: DataSnapshot) -> None:
        self._price_rows.set_metric("Price Rows", f"{snapshot.price_rows:,}", "daily_bars")
        self._price_tickers.set_metric("Tickers", f"{snapshot.price_tickers:,}", "daily_bars")
        self._price_start.set_metric("Start", _fmt_date(snapshot.price_start), "daily_bars")
        self._price_end.set_metric("End", _fmt_date(snapshot.price_end), "daily_bars")
        self._set_rows(snapshot.rows)

    def _set_rows(self, rows: list[DatasetStatusRow]) -> None:
        self._table.setSortingEnabled(False)
        self._table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            self._set_item(row_index, 0, row.dataset, align_left=True)
            self._set_item(row_index, 1, f"{row.rows:,}")
            self._set_item(row_index, 2, "-" if row.tickers is None else f"{row.tickers:,}")
            self._set_item(row_index, 3, _fmt_date(row.start))
            self._set_item(row_index, 4, _fmt_date(row.end))
            self._set_item(row_index, 5, row.status, align_left=True)
        self._table.setSortingEnabled(True)
        self._resize_table()

    def _resize_table(self) -> None:
        header_height = self._table.horizontalHeader().height()
        frame_width = self._table.frameWidth() * 2
        row_total = sum(self._table.rowHeight(row) for row in range(self._table.rowCount()))
        self._table.setFixedHeight(max(320, header_height + row_total + frame_width + 8))

    def _set_item(self, row: int, column: int, text: str, align_left: bool = False) -> None:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        alignment = Qt.AlignmentFlag.AlignVCenter
        alignment |= Qt.AlignmentFlag.AlignLeft if align_left else Qt.AlignmentFlag.AlignRight
        item.setTextAlignment(alignment)
        self._table.setItem(row, column, item)


def _fmt_date(value: object) -> str:
    return value.isoformat() if value else "-"

