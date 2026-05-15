from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from ais import _ais_native
from ais.signals.utils import validate_prices


@dataclass(frozen=True)
class BacktestConfig:
    initial_capital: float = 100000.0
    transaction_cost_bps: float = 5.0


@dataclass(frozen=True)
class BacktestResult:
    assets: list[str]
    dates: list[str]
    equity_curve: list[float]
    period_returns: list[float]
    turnover: list[float]
    transaction_costs: list[float]
    final_weights: list[float]
    total_return: float
    annualized_return: float
    annualized_volatility: float
    max_drawdown: float
    total_turnover: float
    total_transaction_costs: float
    success: bool
    message: str
    last_active_weights: list[float] = field(default_factory=list)
    average_net_exposure: float = 0.0
    average_gross_exposure: float = 0.0
    average_turnover_per_rebalance: float = 0.0
    long_return_contribution: float = 0.0
    short_return_contribution: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "assets": self.assets,
            "dates": self.dates,
            "equity_curve": self.equity_curve,
            "period_returns": self.period_returns,
            "turnover": self.turnover,
            "transaction_costs": self.transaction_costs,
            "final_weights": dict(zip(self.assets, self.final_weights, strict=True)),
            "last_active_weights": dict(
                zip(self.assets, self.last_active_weights, strict=True)
            ),
            "total_return": self.total_return,
            "annualized_return": self.annualized_return,
            "annualized_volatility": self.annualized_volatility,
            "max_drawdown": self.max_drawdown,
            "total_turnover": self.total_turnover,
            "total_transaction_costs": self.total_transaction_costs,
            "average_net_exposure": self.average_net_exposure,
            "average_gross_exposure": self.average_gross_exposure,
            "average_turnover_per_rebalance": self.average_turnover_per_rebalance,
            "long_return_contribution": self.long_return_contribution,
            "short_return_contribution": self.short_return_contribution,
            "success": self.success,
            "message": self.message,
        }


def run_backtest(
    prices: pd.DataFrame,
    target_weights: pd.DataFrame,
    rebalance_flags: pd.Series,
    config: BacktestConfig | None = None,
) -> BacktestResult:
    cfg = config or BacktestConfig()
    clean_prices = validate_prices(prices)
    aligned_weights = target_weights.reindex(
        index=clean_prices.index,
        columns=clean_prices.columns,
    ).fillna(0.0)
    aligned_flags = rebalance_flags.reindex(clean_prices.index).fillna(False).astype(bool)

    native_result = _ais_native.run_backtest(
        list(clean_prices.columns),
        [date.strftime("%Y-%m-%d") for date in clean_prices.index],
        clean_prices.values.tolist(),
        aligned_weights.values.tolist(),
        aligned_flags.tolist(),
        cfg.initial_capital,
        cfg.transaction_cost_bps,
    )
    scheduled_weights = _scheduled_weights(aligned_weights, aligned_flags)
    diagnostics = _backtest_diagnostics(clean_prices, scheduled_weights, native_result.turnover)

    return BacktestResult(
        assets=list(clean_prices.columns),
        dates=list(native_result.dates),
        equity_curve=list(native_result.equity_curve),
        period_returns=list(native_result.period_returns),
        turnover=list(native_result.turnover),
        transaction_costs=list(native_result.transaction_costs),
        final_weights=list(native_result.final_weights),
        total_return=float(native_result.total_return),
        annualized_return=float(native_result.annualized_return),
        annualized_volatility=float(native_result.annualized_volatility),
        max_drawdown=float(native_result.max_drawdown),
        total_turnover=float(native_result.total_turnover),
        total_transaction_costs=float(native_result.total_transaction_costs),
        success=bool(native_result.success),
        message=str(native_result.message),
        last_active_weights=diagnostics["last_active_weights"],
        average_net_exposure=diagnostics["average_net_exposure"],
        average_gross_exposure=diagnostics["average_gross_exposure"],
        average_turnover_per_rebalance=diagnostics["average_turnover_per_rebalance"],
        long_return_contribution=diagnostics["long_return_contribution"],
        short_return_contribution=diagnostics["short_return_contribution"],
    )


def _scheduled_weights(
    target_weights: pd.DataFrame,
    rebalance_flags: pd.Series,
) -> pd.DataFrame:
    scheduled = pd.DataFrame(0.0, index=target_weights.index, columns=target_weights.columns)
    current = pd.Series(0.0, index=target_weights.columns)
    for date, is_rebalance in rebalance_flags.items():
        if bool(is_rebalance):
            current = target_weights.loc[date].reindex(target_weights.columns).fillna(0.0)
        scheduled.loc[date] = current
    return scheduled


def _backtest_diagnostics(
    prices: pd.DataFrame,
    scheduled_weights: pd.DataFrame,
    turnover: list[float],
) -> dict[str, Any]:
    gross_exposure = scheduled_weights.abs().sum(axis=1)
    active_weights = scheduled_weights.loc[gross_exposure > 1e-8]
    if active_weights.empty:
        last_active = pd.Series(0.0, index=scheduled_weights.columns)
        average_net_exposure = 0.0
        average_gross_exposure = 0.0
    else:
        last_active = active_weights.iloc[-1].reindex(scheduled_weights.columns).fillna(0.0)
        average_net_exposure = float(active_weights.sum(axis=1).mean())
        average_gross_exposure = float(active_weights.abs().sum(axis=1).mean())

    turnover_values = pd.Series(turnover, index=scheduled_weights.index, dtype=float)
    rebalance_turnover = turnover_values.loc[turnover_values > 1e-12]
    average_turnover = 0.0 if rebalance_turnover.empty else float(rebalance_turnover.mean())

    returns = prices.pct_change(fill_method=None).fillna(0.0)
    prior_weights = scheduled_weights.shift(1).fillna(0.0)
    long_contribution = prior_weights.clip(lower=0.0).mul(returns).sum(axis=1).sum()
    short_contribution = prior_weights.clip(upper=0.0).mul(returns).sum(axis=1).sum()

    return {
        "last_active_weights": last_active.tolist(),
        "average_net_exposure": average_net_exposure,
        "average_gross_exposure": average_gross_exposure,
        "average_turnover_per_rebalance": average_turnover,
        "long_return_contribution": float(long_contribution),
        "short_return_contribution": float(short_contribution),
    }
