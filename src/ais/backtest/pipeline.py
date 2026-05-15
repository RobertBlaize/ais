from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from ais.backtest.engine import BacktestConfig, BacktestResult, run_backtest
from ais.input.feature_store import (
    load_composite_signals_from_store,
    load_weekly_returns_from_store,
)
from ais.portfolio.forecast import WeeklyReturnForecastConfig
from ais.portfolio.frontier import DEFAULT_RISK_GRID
from ais.portfolio.forecast import compute_weekly_strategy_returns
from ais.portfolio.pipeline import (
    build_weekly_optimizer_inputs,
    optimize_frontier_from_prices,
    optimize_from_prices,
)
from ais.portfolio.ranking import TopBottomConfig, build_top_bottom_weights
from ais.portfolio.types import RobustOptimizerConfig
from ais.signals.package import generate_signal_package
from ais.signals.utils import TRADING_DAYS_PER_WEEK, validate_prices


@dataclass(frozen=True)
class AISBacktestConfig:
    execution: BacktestConfig = BacktestConfig()
    optimizer: RobustOptimizerConfig = RobustOptimizerConfig()
    forecast: WeeklyReturnForecastConfig = WeeklyReturnForecastConfig()
    covariance_lookback_weeks: int = 52
    min_history_weeks: int = 156
    risk_aversion_grid: list[float] = field(default_factory=lambda: DEFAULT_RISK_GRID.copy())
    use_frontier: bool = True
    risk_free_lookback_weeks: int = 13
    include_ml: bool = False
    use_feature_store: bool = True
    strategy: str = "optimizer"
    top_bottom: TopBottomConfig = TopBottomConfig()
    rank_by: str = "composite"
    exit_weekly: bool = False
    max_turnover: float | None = None
    stop_loss_pct: float | None = None


@dataclass(frozen=True)
class BacktestSchedule:
    target_weights: pd.DataFrame
    rebalance_flags: pd.Series


def run_ais_backtest_from_prices(
    prices: pd.DataFrame,
    config: AISBacktestConfig | None = None,
) -> BacktestResult:
    cfg = config or AISBacktestConfig()
    data = validate_prices(prices)
    schedule = build_weekly_backtest_schedule(data, cfg)
    schedule = apply_stop_loss_overlay(data, schedule, cfg.stop_loss_pct)
    return run_backtest(
        data,
        schedule.target_weights,
        schedule.rebalance_flags,
        config=cfg.execution,
    )


def build_weekly_backtest_schedule(
    prices: pd.DataFrame,
    config: AISBacktestConfig | None = None,
) -> BacktestSchedule:
    cfg = config or AISBacktestConfig()
    data = validate_prices(prices)
    composite_signals = pd.DataFrame(dtype=float)
    weekly_returns = pd.DataFrame(dtype=float)
    if cfg.use_feature_store:
        composite_signals = load_composite_signals_from_store(
            tickers=list(data.columns),
            start=str(data.index.min().date()),
            end=str(data.index.max().date()),
            include_ml=cfg.include_ml,
        )
        weekly_returns = load_weekly_returns_from_store(
            tickers=list(data.columns),
            start=str(data.index.min().date()),
            end=str(data.index.max().date()),
        )

    if len(data) < TRADING_DAYS_PER_WEEK * (cfg.min_history_weeks + 2):
        raise ValueError("not enough price history for configured backtest warmup")

    target_weights = pd.DataFrame(0.0, index=data.index, columns=data.columns)
    rebalance_flags = pd.Series(False, index=data.index)
    weeks = _week_boundaries(data)
    current_target = pd.Series(0.0, index=data.columns)

    for week_index in range(cfg.min_history_weeks, len(weeks)):
        previous_exit = weeks[week_index - 1][1]
        entry_date, exit_date = weeks[week_index]
        if entry_date == exit_date:
            continue

        history = data.loc[:previous_exit]
        if len(_week_boundaries(history)) < cfg.min_history_weeks:
            continue

        raw_weights = _optimize_backtest_week(
            history,
            cfg,
            composite_signals=composite_signals,
            weekly_returns=weekly_returns,
        )
        weights = _apply_turnover_limit(current_target, raw_weights, cfg.max_turnover)
        target_weights.loc[entry_date, weights.index] = weights
        rebalance_flags.loc[entry_date] = True
        current_target = weights.reindex(data.columns).fillna(0.0)

        if cfg.exit_weekly:
            target_weights.loc[exit_date, :] = 0.0
            rebalance_flags.loc[exit_date] = True
            current_target = pd.Series(0.0, index=data.columns)

    if not rebalance_flags.any():
        raise ValueError("no weekly rebalance dates were generated")

    return BacktestSchedule(
        target_weights=target_weights,
        rebalance_flags=rebalance_flags,
    )


def apply_stop_loss_overlay(
    prices: pd.DataFrame,
    schedule: BacktestSchedule,
    stop_loss_pct: float | None,
) -> BacktestSchedule:
    if stop_loss_pct is None or stop_loss_pct <= 0.0:
        return schedule
    if stop_loss_pct >= 1.0:
        raise ValueError("stop_loss_pct must be less than 1.0")

    data = validate_prices(prices)
    target_weights = schedule.target_weights.reindex(
        index=data.index,
        columns=data.columns,
    ).fillna(0.0).copy()
    rebalance_flags = schedule.rebalance_flags.reindex(data.index).fillna(False).astype(bool).copy()

    current_weights = pd.Series(0.0, index=data.columns)
    entry_prices = pd.Series(float("nan"), index=data.columns)

    for current_date, current_prices in data.iterrows():
        if bool(schedule.rebalance_flags.get(current_date, False)):
            current_weights = target_weights.loc[current_date].reindex(data.columns).fillna(0.0)
            entry_prices = current_prices.where(current_weights.abs() > 1e-12)
            continue

        open_positions = current_weights.abs() > 1e-12
        valid_entries = open_positions & entry_prices.gt(0.0) & current_prices.gt(0.0)
        if not bool(valid_entries.any()):
            continue

        price_returns = current_prices.divide(entry_prices) - 1.0
        long_stops = (current_weights > 0.0) & valid_entries & (price_returns <= -stop_loss_pct)
        short_stops = (current_weights < 0.0) & valid_entries & (price_returns >= stop_loss_pct)
        stopped = long_stops | short_stops
        if not bool(stopped.any()):
            continue

        current_weights.loc[stopped] = 0.0
        entry_prices.loc[stopped] = float("nan")
        target_weights.loc[current_date] = current_weights
        rebalance_flags.loc[current_date] = True

    return BacktestSchedule(target_weights=target_weights, rebalance_flags=rebalance_flags)


def _week_boundaries(prices: pd.DataFrame) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    boundaries: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    for _, week in prices.groupby(prices.index.to_period("W-FRI")):
        if len(week) >= 2:
            boundaries.append((week.index[0], week.index[-1]))
    return boundaries


def _optimize_backtest_week(
    history: pd.DataFrame,
    config: AISBacktestConfig,
    composite_signals: pd.DataFrame | None = None,
    weekly_returns: pd.DataFrame | None = None,
) -> pd.Series:
    precomputed_composite = _slice_precomputed(composite_signals, history)
    precomputed_weekly_returns = _slice_precomputed(weekly_returns, history)

    if config.strategy == "top-bottom":
        return _build_top_bottom_backtest_week(
            history,
            config,
            precomputed_composite=precomputed_composite,
            precomputed_weekly_returns=precomputed_weekly_returns,
        )
    if config.strategy != "optimizer":
        raise ValueError(f"unknown backtest strategy: {config.strategy}")

    try:
        if config.use_frontier:
            result = optimize_frontier_from_prices(
                history,
                config=config.optimizer,
                forecast_config=config.forecast,
                covariance_lookback_weeks=config.covariance_lookback_weeks,
                risk_aversion_grid=config.risk_aversion_grid,
                risk_free_lookback_weeks=config.risk_free_lookback_weeks,
                include_ml=config.include_ml,
                precomputed_composite_signals=precomputed_composite,
                precomputed_weekly_returns=precomputed_weekly_returns,
            ).selected
        else:
            result = optimize_from_prices(
                history,
                config=config.optimizer,
                forecast_config=config.forecast,
                covariance_lookback_weeks=config.covariance_lookback_weeks,
                risk_free_lookback_weeks=config.risk_free_lookback_weeks,
                include_ml=config.include_ml,
                precomputed_composite_signals=precomputed_composite,
                precomputed_weekly_returns=precomputed_weekly_returns,
            )
    except RuntimeError as error:
        if _is_no_valid_book_error(str(error)):
            return pd.Series(0.0, index=history.columns)
        raise

    return pd.Series(result.weights, index=result.assets).reindex(history.columns).fillna(0.0)


def _build_top_bottom_backtest_week(
    history: pd.DataFrame,
    config: AISBacktestConfig,
    precomputed_composite: pd.DataFrame | None = None,
    precomputed_weekly_returns: pd.DataFrame | None = None,
) -> pd.Series:
    data = validate_prices(history)
    if config.rank_by == "composite":
        if precomputed_composite is None:
            signals = generate_signal_package(data, include_ml=config.include_ml)
            composite = signals["composite"]
        else:
            composite = precomputed_composite.reindex(
                index=data.index,
                columns=data.columns,
            ).ffill()
        scores = composite.iloc[-1].reindex(data.columns).fillna(0.0)
    elif config.rank_by == "expected-return":
        assets, expected_returns, _, _ = build_weekly_optimizer_inputs(
            data,
            forecast_config=config.forecast,
            covariance_lookback_weeks=config.covariance_lookback_weeks,
            include_ml=config.include_ml,
            precomputed_composite_signals=precomputed_composite,
            precomputed_weekly_returns=precomputed_weekly_returns,
        )
        scores = pd.Series(expected_returns, index=assets).reindex(data.columns).fillna(0.0)
    else:
        raise ValueError(f"unknown ranking input: {config.rank_by}")

    volatility = None
    if config.top_bottom.weighting == "inverse-vol":
        weekly = (
            compute_weekly_strategy_returns(data)
            if precomputed_weekly_returns is None
            else precomputed_weekly_returns.reindex(columns=data.columns)
        )
        volatility = weekly.tail(config.covariance_lookback_weeks).std(ddof=1)

    return build_top_bottom_weights(
        scores,
        config=config.top_bottom,
        volatility=volatility,
    ).reindex(data.columns).fillna(0.0)


def _is_no_valid_book_error(message: str) -> bool:
    return (
        "gross_exposure requires" in message
        or "target_sum is infeasible" in message
        or "no successful frontier portfolios" in message
    )


def _slice_precomputed(
    values: pd.DataFrame | None,
    history: pd.DataFrame,
) -> pd.DataFrame | None:
    if values is None or values.empty:
        return None
    if not set(history.columns).issubset(values.columns):
        return None
    sliced = values.reindex(columns=history.columns)
    sliced = sliced.loc[sliced.index <= history.index[-1]]
    if sliced.empty or sliced.isna().all().any():
        return None
    return sliced


def _apply_turnover_limit(
    current_weights: pd.Series,
    target_weights: pd.Series,
    max_turnover: float | None,
) -> pd.Series:
    target = target_weights.reindex(current_weights.index).fillna(0.0)
    if max_turnover is None:
        return target
    if max_turnover < 0.0:
        raise ValueError("max_turnover cannot be negative")

    delta = target - current_weights
    turnover = float(delta.abs().sum())
    if turnover <= max_turnover or turnover == 0.0:
        return target
    return current_weights + delta * (max_turnover / turnover)
