from __future__ import annotations

from datetime import datetime, time

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ais.desktop.features.backtest.models import EquityPoint


class EquityCurveChart(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._plot = None
        self._legend = None
        self._fallback = QLabel("No equity curve")

        try:
            import pyqtgraph as pg
        except ImportError:
            self._layout.addWidget(self._fallback)
            return

        pg.setConfigOptions(antialias=True)
        date_axis = pg.DateAxisItem(orientation="bottom")
        self._plot = pg.PlotWidget(axisItems={"bottom": date_axis})
        self._plot.setBackground("w")
        self._plot.showGrid(x=True, y=True, alpha=0.22)
        self._plot.setLabel("left", "Equity")
        self._plot.setLabel("bottom", "Date")
        self._plot.getAxis("left").setTextPen("#334155")
        self._plot.getAxis("bottom").setTextPen("#334155")
        self._legend = self._plot.addLegend(offset=(-10, 10))
        self._layout.addWidget(self._plot)

    def set_points(
        self,
        points: list[EquityPoint],
        benchmark_points: list[EquityPoint] | None = None,
    ) -> None:
        benchmark_points = benchmark_points or []
        if not points:
            if self._plot is None:
                self._fallback.setText("No equity curve")
            return

        if self._plot is None:
            start = points[0].equity
            end = points[-1].equity
            benchmark_text = ""
            if benchmark_points:
                benchmark_text = (
                    f"; SPY: ${benchmark_points[0].equity:,.0f} "
                    f"to ${benchmark_points[-1].equity:,.0f}"
                )
            self._fallback.setText(f"AIS: ${start:,.0f} to ${end:,.0f}{benchmark_text}")
            return

        self._plot.clear()
        if self._legend is not None:
            self._legend.clear()
        x_values = [_timestamp(point) for point in points]
        y_values = [point.equity for point in points]
        self._plot.plot(
            x_values,
            y_values,
            pen={"color": "#2563eb", "width": 2},
            symbol=None,
            name="AIS",
        )
        if benchmark_points:
            benchmark_x = [_timestamp(point) for point in benchmark_points]
            benchmark_y = [point.equity for point in benchmark_points]
            self._plot.plot(
                benchmark_x,
                benchmark_y,
                pen={"color": "#16a34a", "width": 2},
                symbol=None,
                name="SPY",
            )


def _timestamp(point: EquityPoint) -> float:
    return datetime.combine(point.date, time()).timestamp()
