from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd


WeightingMethod = Literal["equal", "inverse-vol"]


@dataclass(frozen=True)
class TopBottomConfig:
    long_count: int = 5
    short_count: int = 5
    gross_exposure: float = 1.0
    weighting: WeightingMethod = "equal"
    min_signal_spread: float = 0.0


def build_top_bottom_weights(
    scores: pd.Series,
    config: TopBottomConfig | None = None,
    volatility: pd.Series | None = None,
) -> pd.Series:
    cfg = config or TopBottomConfig()
    _validate_config(cfg)

    clean_scores = scores.astype(float).dropna()
    weights = pd.Series(0.0, index=scores.index, dtype=float)
    if clean_scores.empty:
        return weights

    ranked = clean_scores.sort_values(ascending=False)
    long_assets = list(ranked.head(cfg.long_count).index) if cfg.long_count else []
    remaining = ranked.drop(index=long_assets)
    short_assets = list(remaining.tail(cfg.short_count).index) if cfg.short_count else []

    if not long_assets and not short_assets:
        return weights
    if long_assets and short_assets:
        spread = float(clean_scores.loc[long_assets].mean() - clean_scores.loc[short_assets].mean())
        if spread < cfg.min_signal_spread:
            return weights

    long_budget = cfg.gross_exposure / 2.0 if short_assets else cfg.gross_exposure
    short_budget = cfg.gross_exposure / 2.0 if long_assets else cfg.gross_exposure

    if long_assets:
        weights.loc[long_assets] = _side_weights(
            long_assets,
            long_budget,
            cfg.weighting,
            volatility,
        )
    if short_assets:
        weights.loc[short_assets] = -_side_weights(
            short_assets,
            short_budget,
            cfg.weighting,
            volatility,
        )
    return weights.fillna(0.0)


def _side_weights(
    assets: list[str],
    budget: float,
    weighting: WeightingMethod,
    volatility: pd.Series | None,
) -> pd.Series:
    if weighting == "equal" or volatility is None:
        return pd.Series(budget / len(assets), index=assets)
    if weighting != "inverse-vol":
        raise ValueError(f"unsupported weighting method: {weighting}")

    asset_vol = volatility.reindex(assets).astype(float)
    inverse_vol = 1.0 / asset_vol.where(asset_vol > 0.0)
    inverse_vol = inverse_vol.replace([float("inf"), float("-inf")], pd.NA).dropna()
    if inverse_vol.empty:
        return pd.Series(budget / len(assets), index=assets)

    raw = inverse_vol / inverse_vol.sum() * budget
    return raw.reindex(assets).fillna(0.0)


def _validate_config(config: TopBottomConfig) -> None:
    if config.long_count < 0:
        raise ValueError("long_count cannot be negative")
    if config.short_count < 0:
        raise ValueError("short_count cannot be negative")
    if config.long_count == 0 and config.short_count == 0:
        raise ValueError("at least one of long_count or short_count must be positive")
    if config.gross_exposure <= 0.0:
        raise ValueError("gross_exposure must be positive")
    if config.min_signal_spread < 0.0:
        raise ValueError("min_signal_spread cannot be negative")
