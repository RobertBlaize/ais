from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ais.desktop.features.backtest.models import BacktestRequest


class BacktestControls(QWidget):
    run_requested = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(18)
        layout.setVerticalSpacing(10)

        self._start = QDateEdit()
        self._start.setCalendarPopup(True)
        self._start.setDate(QDate(2020, 6, 1))
        self._start.setDisplayFormat("yyyy-MM-dd")

        self._end = QDateEdit()
        self._end.setCalendarPopup(True)
        today = date.today()
        self._end.setDate(QDate(today.year, today.month, today.day))
        self._end.setDisplayFormat("yyyy-MM-dd")

        self._universe = QComboBox()
        self._universe.addItem("Tradable ETFs", "tradable-etfs")
        self._universe.addItem("All assets", "all")

        self._initial_capital = QDoubleSpinBox()
        self._initial_capital.setRange(1000.0, 1_000_000_000.0)
        self._initial_capital.setDecimals(0)
        self._initial_capital.setSingleStep(10_000.0)
        self._initial_capital.setValue(100_000.0)
        self._initial_capital.setPrefix("$")

        self._transaction_cost = QDoubleSpinBox()
        self._transaction_cost.setRange(0.0, 100.0)
        self._transaction_cost.setDecimals(2)
        self._transaction_cost.setSingleStep(0.5)
        self._transaction_cost.setValue(5.0)
        self._transaction_cost.setSuffix(" bps")

        self._min_history = QSpinBox()
        self._min_history.setRange(8, 520)
        self._min_history.setValue(156)
        self._min_history.setSuffix(" weeks")

        self._strategy = QComboBox()
        self._strategy.addItem("Top / Bottom", "top-bottom")
        self._strategy.addItem("Optimizer", "optimizer")

        self._rank_by = QComboBox()
        self._rank_by.addItem("Expected return", "expected-return")
        self._rank_by.addItem("Composite signal", "composite")

        self._long_count = QSpinBox()
        self._long_count.setRange(1, 20)
        self._long_count.setValue(3)

        self._short_count = QSpinBox()
        self._short_count.setRange(1, 20)
        self._short_count.setValue(3)

        self._weighting = QComboBox()
        self._weighting.addItem("Equal", "equal")
        self._weighting.addItem("Inverse volatility", "inverse-vol")

        self._max_turnover = QDoubleSpinBox()
        self._max_turnover.setRange(0.0, 5.0)
        self._max_turnover.setDecimals(2)
        self._max_turnover.setSingleStep(0.05)
        self._max_turnover.setSpecialValueText("No cap")
        self._max_turnover.setSuffix(" gross")

        self._stop_loss = QDoubleSpinBox()
        self._stop_loss.setRange(0.0, 99.0)
        self._stop_loss.setDecimals(2)
        self._stop_loss.setSingleStep(0.5)
        self._stop_loss.setSpecialValueText("Off")
        self._stop_loss.setSuffix("%")

        self._exit_weekly = QCheckBox("Exit weekly")
        self._single_portfolio = QCheckBox("Single portfolio")

        setup_form = self._make_form()
        setup_form.addRow("Start", self._start)
        setup_form.addRow("End", self._end)
        setup_form.addRow("Universe", self._universe)
        setup_form.addRow("Capital", self._initial_capital)

        strategy_form = self._make_form()
        strategy_form.addRow("Strategy", self._strategy)
        strategy_form.addRow("Rank by", self._rank_by)
        strategy_form.addRow("Longs", self._long_count)
        strategy_form.addRow("Shorts", self._short_count)
        strategy_form.addRow("Weighting", self._weighting)

        risk_form = self._make_form()
        risk_form.addRow("Cost", self._transaction_cost)
        risk_form.addRow("Warmup", self._min_history)
        risk_form.addRow("Max turnover", self._max_turnover)
        risk_form.addRow("Stop loss", self._stop_loss)
        risk_form.addRow("", self._exit_weekly)
        risk_form.addRow("", self._single_portfolio)

        layout.addWidget(self._group("Setup", setup_form), 0, 0)
        layout.addWidget(self._group("Strategy", strategy_form), 0, 1)
        layout.addWidget(self._group("Risk", risk_form), 0, 2)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(2, 1)

        self._run = QPushButton("Run Backtest")
        self._run.clicked.connect(self._emit_request)
        self._run.setMinimumWidth(150)
        layout.addWidget(self._run, 0, 3, alignment=Qt.AlignmentFlag.AlignTop)
        layout.setColumnStretch(3, 0)

    def set_running(self, running: bool) -> None:
        self._run.setDisabled(running)
        self._run.setText("Running" if running else "Run Backtest")

    def _emit_request(self) -> None:
        self.run_requested.emit(self.request())

    def request(self) -> BacktestRequest:
        return BacktestRequest(
            start_date=self._to_date(self._start.date()),
            end_date=self._to_date(self._end.date()),
            universe=str(self._universe.currentData()),
            initial_capital=float(self._initial_capital.value()),
            transaction_cost_bps=float(self._transaction_cost.value()),
            min_history_weeks=int(self._min_history.value()),
            strategy=str(self._strategy.currentData()),
            rank_by=str(self._rank_by.currentData()),
            long_count=int(self._long_count.value()),
            short_count=int(self._short_count.value()),
            weighting=str(self._weighting.currentData()),
            max_turnover=(
                None
                if self._max_turnover.value() <= 0.0
                else float(self._max_turnover.value())
            ),
            stop_loss_pct=(
                None
                if self._stop_loss.value() <= 0.0
                else float(self._stop_loss.value()) / 100.0
            ),
            exit_weekly=self._exit_weekly.isChecked(),
            single_portfolio=self._single_portfolio.isChecked(),
        )

    def _make_form(self) -> QFormLayout:
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        return form

    def _group(self, title: str, form: QFormLayout) -> QWidget:
        group = QWidget()
        group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(group)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        label = QLabel(title)
        label.setObjectName("MetricLabel")
        layout.addWidget(label)
        layout.addLayout(form)
        layout.addStretch()
        return group

    @staticmethod
    def _to_date(value: QDate) -> date:
        return date(value.year(), value.month(), value.day())
