from __future__ import annotations

import pandas as pd

from ais.signals.macro import compute_macro_sensitivity
from ais.signals.ml import ml_refinement
from ais.signals.momentum import compute_momentum_signal
from ais.signals.relative_strength import compute_relative_strength
from ais.signals.trend import compute_trending_behavior
from ais.signals.utils import normalize_signal, validate_prices
from ais.signals.volatility import compute_volatility_regime


def generate_signal_package(
    prices: pd.DataFrame,
    macro_data: pd.DataFrame | None = None,
    include_ml: bool = True,
) -> dict[str, pd.DataFrame]:
    data = validate_prices(prices)
    signals: dict[str, pd.DataFrame] = {}

    signals["trending_behavior"] = compute_trending_behavior(data)
    signals["momentum"] = compute_momentum_signal(data)
    signals["relative_strength"] = compute_relative_strength(data)
    signals["macro_sensitivity"] = compute_macro_sensitivity(data, macro_data)
    signals["volatility_regime"] = compute_volatility_regime(data)

    if include_ml:
        base_for_ml = signals.copy()
        signals["ml_refinement"] = ml_refinement(data, base_for_ml)

    component_list = list(signals.values())
    if not component_list:
        raise ValueError("No signals available to build a composite")

    composite = component_list[0].copy()
    for component in component_list[1:]:
        composite = composite.add(component, fill_value=0.0)
    composite /= len(component_list)

    signals["composite"] = normalize_signal(composite)
    return signals
