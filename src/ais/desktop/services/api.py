from __future__ import annotations

from datetime import date

import pandas as pd
from psycopg import errors, sql

from ais.backtest.engine import BacktestConfig, BacktestResult
from ais.backtest.pipeline import AISBacktestConfig, run_ais_backtest_from_prices
from ais.desktop.features.backtest.models import (
    BacktestMetric,
    BacktestRequest,
    BacktestViewResult,
    EquityPoint,
    WeightRow,
)
from ais.desktop.features.data.models import DataSnapshot, DatasetStatusRow
from ais.desktop.features.execution.models import (
    ExecutionPlanRow,
    ExecutionSnapshot,
    MonitorRow,
)
from ais.desktop.features.forecast.models import ForecastRow, ForecastSnapshot
from ais.desktop.features.signals.models import (
    SignalEvaluationRow,
    SignalEvaluationSnapshot,
    SignalPredictionRow,
)
from ais.input.assets import tickers_for_universe
from ais.input.feature_store import (
    load_composite_signals_from_store,
    load_weekly_returns_from_store,
)
from ais.input.prices import load_price_tickers_from_database, load_prices_from_database
from ais.input.update_database import get_connection
from ais.portfolio.forecast import (
    WeeklyReturnForecastConfig,
    calibrate_weekly_expected_returns,
    compute_weekly_strategy_returns,
)
from ais.portfolio.ranking import TopBottomConfig
from ais.portfolio.types import OptimizerConstraints, RobustOptimizerConfig
from ais.signals.evaluation import (
    SignalEvaluationConfig,
    WalkForwardMLConfig,
    build_directional_predictions,
    build_walk_forward_directional_predictions,
    evaluate_directional_predictions,
)
from ais.signals.package import generate_signal_package


class DesktopApi:
    """Desktop-facing service boundary.

    The UI depends on this class rather than directly importing backend
    pipeline modules. This is the swap point for future API, subprocess, or
    service-backed execution.
    """

    def run_backtest(self, request: BacktestRequest) -> BacktestViewResult:
        prices = load_prices_from_database(
            tickers=tickers_for_universe(request.universe),
            start=request.start_date.isoformat(),
            end=request.end_date.isoformat(),
        )
        config = AISBacktestConfig(
            execution=BacktestConfig(
                initial_capital=request.initial_capital,
                transaction_cost_bps=request.transaction_cost_bps,
            ),
            optimizer=RobustOptimizerConfig(
                constraints=OptimizerConstraints(gross_exposure=1.0),
            ),
            forecast=WeeklyReturnForecastConfig(),
            min_history_weeks=request.min_history_weeks,
            use_frontier=not request.single_portfolio,
            strategy=request.strategy,
            top_bottom=TopBottomConfig(
                long_count=request.long_count,
                short_count=request.short_count,
                gross_exposure=1.0,
                weighting=request.weighting,
            ),
            rank_by=request.rank_by,
            exit_weekly=request.exit_weekly,
            max_turnover=request.max_turnover,
            stop_loss_pct=request.stop_loss_pct,
        )
        result = run_ais_backtest_from_prices(prices, config)
        active_index = _first_active_index(result)
        benchmark_curve = _load_spy_benchmark_curve(result, active_index)
        return _to_view_result(result, request, benchmark_curve, active_index)

    def load_signal_tickers(self, universe: str = "tradable-etfs") -> list[str]:
        tickers = tickers_for_universe(universe)
        if tickers:
            return tickers
        return load_price_tickers_from_database()

    def load_signal_evaluation(
        self,
        ticker: str,
        include_ml: bool = False,
        threshold: float = 0.25,
        horizon_weeks: int = 4,
        start: str = "2020-01-01",
        max_predictions: int = 200,
    ) -> SignalEvaluationSnapshot:
        if horizon_weeks <= 0:
            raise ValueError("horizon_weeks must be positive")
        prices = load_prices_from_database(tickers=[ticker.upper()], start=start)
        signals = generate_signal_package(prices, include_ml=False)
        config = SignalEvaluationConfig(
            horizon_weeks=horizon_weeks,
            signal_threshold=threshold,
        )
        if include_ml:
            predictions = build_walk_forward_directional_predictions(
                prices,
                signals,
                config,
                WalkForwardMLConfig(),
            )
        else:
            predictions = build_directional_predictions(prices, signals, config)
        metrics = evaluate_directional_predictions(predictions)
        if metrics.empty:
            return SignalEvaluationSnapshot(
                ticker=ticker.upper(),
                horizon_weeks=horizon_weeks,
                threshold=threshold,
                rows=[],
                predictions=[],
                prediction_count=0,
                message="No predictions met the threshold",
            )

        rows = [
            SignalEvaluationRow(
                signal_name=_format_signal_name(str(raw_row.signal)),
                ticker=str(raw_row.ticker),
                trades=int(raw_row.trades),
                accuracy=float(raw_row.accuracy),
                precision_up=float(raw_row.precision_up),
                recall_up=float(raw_row.recall_up),
                precision_down=float(raw_row.precision_down),
                recall_down=float(raw_row.recall_down),
                information_coefficient=float(raw_row.information_coefficient),
                avg_return_after_up_signal=float(raw_row.avg_return_after_up_signal),
                avg_return_after_down_signal=float(raw_row.avg_return_after_down_signal),
                true_positive=int(raw_row.true_positive),
                false_positive=int(raw_row.false_positive),
                false_negative=int(raw_row.false_negative),
                true_negative=int(raw_row.true_negative),
            )
            for raw_row in metrics.itertuples(index=False)
        ]
        rows.sort(key=lambda row: _signal_order(row.signal_name))

        prediction_rows = _prediction_rows(predictions, max_predictions)
        mode = "Walk-forward RF + base signals" if include_ml else "Base signals"
        return SignalEvaluationSnapshot(
            ticker=ticker.upper(),
            horizon_weeks=horizon_weeks,
            threshold=threshold,
            rows=rows,
            predictions=prediction_rows,
            prediction_count=len(predictions),
            message=f"{mode}: {len(predictions):,} prediction rows",
        )

    def load_forecast(
        self,
        universe: str = "tradable-etfs",
        include_ml: bool = False,
        start: str = "2020-01-01",
    ) -> ForecastSnapshot:
        prices = load_prices_from_database(
            tickers=tickers_for_universe(universe),
            start=start,
        )
        forecast_prices, target_start, target_end = _weekly_forecast_price_window(prices)
        composite, weekly_returns, source = _load_forecast_inputs(
            forecast_prices,
            include_ml=include_ml,
            start=start,
        )
        forecast = calibrate_weekly_expected_returns(
            forecast_prices,
            composite,
            WeeklyReturnForecastConfig(),
            weekly_returns=weekly_returns,
        )
        rows = [
            ForecastRow(
                ticker=ticker,
                signal=float(forecast.current_signal[ticker]),
                expected_weekly_return=float(forecast.expected_returns[ticker]),
                annualized_return=float(
                    (1.0 + forecast.expected_returns[ticker]) ** 52 - 1.0
                ),
                uncertainty=float(forecast.uncertainty[ticker]),
                training_observations=int(forecast.training_observations[ticker]),
                direction=_signal_direction(float(forecast.expected_returns[ticker])),
            )
            for ticker in forecast.expected_returns.index
        ]
        rows.sort(key=lambda row: row.expected_weekly_return, reverse=True)
        mode = "ML composite" if include_ml else "Base composite"
        return ForecastSnapshot(
            as_of=forecast_prices.index.max().date(),
            target_start=target_start,
            target_end=target_end,
            rows=rows,
            message=f"{mode}; {source}",
        )

    def load_execution_snapshot(
        self,
        universe: str = "tradable-etfs",
        include_ml: bool = False,
        capital: float = 100_000.0,
        long_count: int = 3,
        short_count: int = 3,
    ) -> ExecutionSnapshot:
        forecast = self.load_forecast(universe=universe, include_ml=include_ml)
        rows = _execution_rows(
            forecast.rows,
            capital=capital,
            long_count=long_count,
            short_count=short_count,
        )
        gross_exposure = sum(abs(row.target_weight) for row in rows)
        net_exposure = sum(row.target_weight for row in rows)
        monitors = [
            MonitorRow("Data date", forecast.as_of.isoformat(), "Ready"),
            MonitorRow("Forecast source", forecast.message, "Ready"),
            MonitorRow("Broker connection", "Not connected", "Manual review"),
            MonitorRow("Order routing", "Disabled", "Manual review"),
            MonitorRow("Gross exposure", _pct(gross_exposure), "Ready"),
        ]
        return ExecutionSnapshot(
            as_of=forecast.as_of,
            gross_exposure=gross_exposure,
            net_exposure=net_exposure,
            estimated_turnover=gross_exposure,
            rows=rows,
            monitors=monitors,
            message="Model target book; orders are not routed",
        )

    def load_data_snapshot(self) -> DataSnapshot:
        specs = [
            ("daily_bars", "bar_date", "ticker"),
            ("macro_observations", "observation_date", "series_id"),
            ("macro_features", "feature_date", "feature_name"),
            ("daily_asset_returns", "return_date", "ticker"),
            ("weekly_asset_returns", "signal_date", "ticker"),
            ("asset_signal_values", "signal_date", "ticker"),
            ("composite_signal_values", "signal_date", "ticker"),
            ("forecast_training_rows", "signal_date", "ticker"),
        ]
        rows = [_dataset_status(*spec) for spec in specs]
        price = next((row for row in rows if row.dataset == "daily_bars"), None)
        return DataSnapshot(
            rows=rows,
            price_rows=price.rows if price else 0,
            price_tickers=price.tickers or 0 if price else 0,
            price_start=price.start if price else None,
            price_end=price.end if price else None,
            message="Live database status",
        )


def _to_view_result(
    result: BacktestResult,
    request: BacktestRequest,
    benchmark_curve: list[EquityPoint],
    active_index: int,
) -> BacktestViewResult:
    active_weights = (
        result.last_active_weights
        if result.last_active_weights
        else [0.0 for _ in result.assets]
    )
    weights = [
        WeightRow(ticker=asset, active_weight=active, final_weight=final)
        for asset, active, final in zip(
            result.assets,
            active_weights,
            result.final_weights,
            strict=True,
        )
    ]
    weights.sort(key=lambda row: (abs(row.active_weight), abs(row.final_weight)), reverse=True)

    strategy = request.strategy.replace("-", " ").title()
    rank_detail = request.rank_by.replace("-", " ")
    metrics = [
        BacktestMetric("End Equity", f"${result.equity_curve[-1]:,.0f}", result.message),
        BacktestMetric("Total Return", _pct(result.total_return), strategy),
        BacktestMetric("Ann. Return", _pct(result.annualized_return), rank_detail),
        BacktestMetric("Ann. Volatility", _pct(result.annualized_volatility), "Daily path"),
        BacktestMetric("Max Drawdown", _pct(result.max_drawdown), "Peak to trough"),
        BacktestMetric("Turnover", _pct(result.total_turnover), "Total gross"),
        BacktestMetric("Costs", f"${result.total_transaction_costs:,.0f}", f"{request.transaction_cost_bps:.1f} bps"),
        BacktestMetric(
            "Stop Loss",
            "Off" if request.stop_loss_pct is None else _pct(request.stop_loss_pct),
            "Close to close",
        ),
        BacktestMetric("Avg Gross", _pct(result.average_gross_exposure), "Active days"),
    ]
    return BacktestViewResult(
        start_date=_parse_date(result.dates[0]),
        end_date=_parse_date(result.dates[-1]),
        success=result.success,
        message=_status_message(result, request, active_index),
        metrics=metrics,
        equity_curve=[
            EquityPoint(date=_parse_date(raw_date), equity=equity)
            for raw_date, equity in zip(
                result.dates[active_index:],
                result.equity_curve[active_index:],
                strict=True,
            )
        ],
        benchmark_curve=benchmark_curve,
        weights=weights,
    )


def _load_spy_benchmark_curve(
    result: BacktestResult,
    active_index: int,
) -> list[EquityPoint]:
    if not result.dates:
        return []
    try:
        prices = load_prices_from_database(
            tickers=["SPY"],
            start=result.dates[0],
            end=result.dates[-1],
        )
    except Exception:  # noqa: BLE001
        return []

    if "SPY" not in prices.columns or prices["SPY"].dropna().empty:
        return []

    index = pd.to_datetime(result.dates[active_index:])
    spy = prices["SPY"].reindex(index).ffill().bfill().dropna()
    if spy.empty:
        return []

    active_date = pd.Timestamp(result.dates[active_index])
    active_price = float(spy.loc[active_date]) if active_date in spy.index else float(spy.iloc[0])
    active_equity = float(result.equity_curve[active_index])
    if active_price <= 0.0 or active_equity <= 0.0:
        return []

    normalized = spy.divide(active_price).multiply(active_equity)
    return [
        EquityPoint(date=timestamp.date(), equity=float(equity))
        for timestamp, equity in normalized.items()
    ]


def _first_active_index(result: BacktestResult) -> int:
    for index, turnover in enumerate(result.turnover):
        if turnover > 1e-12:
            return index
    return 0


def _status_message(
    result: BacktestResult,
    request: BacktestRequest,
    active_index: int,
) -> str:
    active_date = result.dates[active_index] if result.dates else "n/a"
    return (
        f"{result.message}: {request.strategy}, {request.rank_by}, "
        f"{request.long_count}x{request.short_count}; chart starts {active_date}"
    )


def _parse_date(raw_date: str) -> date:
    return date.fromisoformat(raw_date)


def _pct(value: float) -> str:
    return f"{value:.2%}"


def _load_forecast_inputs(
    prices: pd.DataFrame,
    include_ml: bool,
    start: str,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    tickers = list(prices.columns)
    end = str(prices.index.max().date())
    composite = load_composite_signals_from_store(
        tickers=tickers,
        start=start,
        end=end,
        include_ml=include_ml,
    )
    weekly_returns = load_weekly_returns_from_store(
        tickers=tickers,
        start=start,
        end=end,
    )
    if _forecast_store_is_usable(composite, weekly_returns, tickers):
        return composite, weekly_returns, "feature store"

    signals = generate_signal_package(prices, include_ml=include_ml)
    return signals["composite"], compute_weekly_strategy_returns(prices), "calculated from prices"


def _weekly_forecast_price_window(prices: pd.DataFrame) -> tuple[pd.DataFrame, date, date]:
    data = prices.sort_index()
    if data.empty:
        raise ValueError("no prices available for forecast")

    latest_date = pd.Timestamp(data.index.max()).normalize()
    latest_period = latest_date.to_period("W-FRI")
    completed_period = latest_period if latest_period.end_time.normalize() <= latest_date else latest_period - 1
    completed_week = data.loc[data.index.to_period("W-FRI") == completed_period]
    if completed_week.empty:
        raise ValueError("no completed weekly price window is available for forecast")

    as_of = pd.Timestamp(completed_week.index.max()).normalize()
    forecast_prices = data.loc[data.index <= as_of]
    future_dates = data.index[data.index > as_of]
    if len(future_dates) > 0:
        target_start = pd.Timestamp(future_dates.min()).normalize()
    else:
        target_start = pd.Timestamp(as_of + pd.offsets.BDay(1)).normalize()
    target_end = target_start.to_period("W-FRI").end_time.normalize()
    return forecast_prices, target_start.date(), target_end.date()


def _forecast_store_is_usable(
    composite: pd.DataFrame,
    weekly_returns: pd.DataFrame,
    tickers: list[str],
) -> bool:
    if composite.empty or weekly_returns.empty:
        return False
    if not set(tickers).issubset(composite.columns):
        return False
    if not set(tickers).issubset(weekly_returns.columns):
        return False
    return True


def _execution_rows(
    forecast_rows: list[ForecastRow],
    capital: float,
    long_count: int,
    short_count: int,
) -> list[ExecutionPlanRow]:
    ordered = sorted(forecast_rows, key=lambda row: row.expected_weekly_return, reverse=True)
    longs = ordered[: max(0, long_count)]
    shorts = ordered[-max(0, short_count) :] if short_count > 0 else []
    rows: list[ExecutionPlanRow] = []

    long_weight = 0.5 / len(longs) if longs else 0.0
    short_weight = -0.5 / len(shorts) if shorts else 0.0
    for row in longs:
        rows.append(_execution_row(row, "Buy", long_weight, capital))
    for row in reversed(shorts):
        rows.append(_execution_row(row, "Sell short", short_weight, capital))
    return rows


def _execution_row(
    forecast: ForecastRow,
    side: str,
    target_weight: float,
    capital: float,
) -> ExecutionPlanRow:
    return ExecutionPlanRow(
        ticker=forecast.ticker,
        side=side,
        target_weight=target_weight,
        order_weight=target_weight,
        notional=target_weight * capital,
        forecast=forecast.expected_weekly_return,
        signal=forecast.signal,
        status="Ready",
    )


def _format_signal_name(value: str) -> str:
    if value == "ml_refinement":
        return "ML Refinement"
    return value.replace("_", " ").title()


def _signal_order(value: str) -> int:
    order = {
        "Composite": 0,
        "Momentum": 1,
        "Trending Behavior": 2,
        "Relative Strength": 3,
        "Macro Sensitivity": 4,
        "Volatility Regime": 5,
        "ML Refinement": 6,
    }
    return order.get(value, 100)


def _signal_direction(value: float) -> str:
    if value > 1e-12:
        return "Long"
    if value < -1e-12:
        return "Short"
    return "Neutral"


def _prediction_rows(predictions: pd.DataFrame, max_predictions: int) -> list[SignalPredictionRow]:
    if predictions.empty or max_predictions <= 0:
        return []
    frame = predictions.copy()
    frame["signal_date"] = pd.to_datetime(frame["signal_date"])
    frame["outcome_date"] = pd.to_datetime(frame["outcome_date"])
    frame = frame.sort_values(["signal_date", "signal", "ticker"]).tail(max_predictions)
    return [
        SignalPredictionRow(
            signal_name=_format_signal_name(str(row.signal)),
            ticker=str(row.ticker),
            signal_date=pd.Timestamp(row.signal_date).date(),
            outcome_date=pd.Timestamp(row.outcome_date).date(),
            signal_value=float(row.signal_value),
            predicted_direction=str(row.predicted_direction),
            current_price=float(row.current_price),
            future_price=float(row.future_price),
            future_return=float(row.future_return),
            actual_direction=str(row.actual_direction),
            correct=bool(row.correct),
        )
        for row in frame.itertuples(index=False)
    ]


def _dataset_status(
    table_name: str,
    date_column: str,
    entity_column: str | None,
) -> DatasetStatusRow:
    distinct_entity = (
        sql.SQL("COUNT(DISTINCT {})").format(sql.Identifier(entity_column))
        if entity_column
        else sql.SQL("NULL")
    )
    query = sql.SQL(
        """
        SELECT
            COUNT(*) AS rows,
            {} AS entities,
            MIN({}) AS start_date,
            MAX({}) AS end_date
        FROM {}
        """
    ).format(
        distinct_entity,
        sql.Identifier(date_column),
        sql.Identifier(date_column),
        sql.Identifier(table_name),
    )
    try:
        with get_connection() as conn:
            row = conn.execute(query).fetchone()
    except errors.UndefinedTable:
        return DatasetStatusRow(
            dataset=table_name,
            rows=0,
            tickers=None,
            start=None,
            end=None,
            status="Missing",
        )

    count = int(row[0] or 0)
    entities = int(row[1]) if row[1] is not None else None
    start = row[2] if count else None
    end = row[3] if count else None
    return DatasetStatusRow(
        dataset=table_name,
        rows=count,
        tickers=entities,
        start=start,
        end=end,
        status="Ready" if count else "Empty",
    )
