In general, uv is a build tool that can be used to run Python code.

Each module in the AIS package has a corresponding command line interface (CLI) that can be run using the `uv` command. The CLI for each module is defined in the `pyproject.toml` file under the `[project.scripts]` section as follows:

```pyproject.toml
[project.scripts]
ais = "ais.main:main"
ais-backtest = "ais.backtest.cli:main"
ais-build-features = "ais.input.build_features:main"
ais-opt = "ais.portfolio:main"
```

## Feature Store

Build or refresh derived database tables from `daily_bars`:

```bash
uv run ais-build-features --start 2020-01-01
```

This stores daily returns, weekly Monday-to-Friday outcomes, individual signal
values, composite signals, and forecast-training rows in PostgreSQL. The
backtester uses these stored values by default when they cover the full asset
universe, which avoids recalculating the same historical features at every
rebalance.

For a small debugging refresh:

```bash
uv run ais-build-features --start 2024-01-01 --ticker SPY XLK TLT
```

## Macro Data

AIS stores macroeconomic data from FRED in PostgreSQL and uses the derived
macro features in the `macro_sensitivity` signal. The price-derived macro
proxies have been removed.

Create/update macro metadata, raw FRED observations, and derived macro feature
rows:

```bash
uv run ais-update-macro --start 2020-01-01
```

The default FRED series cover growth, labor, inflation, policy rates, the yield
curve, credit spreads, and financial conditions. `uv run ais` also refreshes
macro data as part of the database update workflow.

## Desktop App

Run the PySide6 desktop frontend:

```bash
uv run --group desktop ais-desktop
```

The desktop app is organized by feature under `src/ais/desktop/features`.
Backend calls are isolated behind `src/ais/desktop/services/api.py`. The
Backtest page calls the real AIS backtest pipeline; the other pages are
scaffold views ready for the same service-layer wiring.

## Portfolio Optimizer

Run the robust optimizer from all assets in the database:

```bash
uv run ais-opt
```

The default optimizer is long/short, market-neutral, and 100% gross exposed.
Positive composite signals are allowed to become long positions, negative
composite signals are allowed to become short positions, and near-zero signals
remain flat.
It runs a robust efficient frontier across a risk-aversion grid and selects the
portfolio with the highest robust information ratio.

The optimizer skips the random-forest signal refinement by default so normal
research and debugging runs finish quickly. Enable it only for heavier research
runs:

```bash
uv run ais-opt --include-ml
```

Expected returns are weekly active-return forecasts. AIS calibrates the latest
composite signal against historical next-week returns relative to the universe
median, using the prior week's final trading day as the signal date and the
following week's first-to-last trading day return as the outcome.

Run with a specific historical start date:

```bash
uv run ais-opt --start 2020-01-01 --min-weight -0.08 --max-weight 0.08 --gross-exposure 1.00
```

AIS estimates the weekly risk-free rate from the risk-free proxy assets in the
database: `SGOV`, `BIL`, and `SHV`.

Override the weekly risk-free rate only when needed:

```bash
uv run ais-opt --weekly-risk-free-rate 0.001
```

Run one specific risk-aversion value without frontier selection:

```bash
uv run ais-opt --single-portfolio --risk-aversion 4.0
```

## Backtest

Run the AIS weekly long/short backtester from database prices:

```bash
uv run ais-backtest --start 2020-06-01
```

By default the backtester uses the tradable ETF universe: bond ETFs, sector
ETFs, and `SPY`. This excludes risk-free proxies (`SGOV`, `BIL`, `SHV`),
non-tradable indicators such as `^VIX`, and futures proxies.

The default strategy uses the same weekly signal and optimizer pipeline as
`ais-opt`.
It trains only on data available before each week, enters the target portfolio
on the first trading day of the week, and holds it until the next weekly
rebalance. With daily close data this is a close-to-close approximation.

Use the simpler top/bottom rank strategy to test whether the signal ranking has
standalone value before adding optimizer complexity:

```bash
uv run ais-backtest --start 2020-06-01 --strategy top-bottom --rank-by expected-return --long-count 5 --short-count 5
```

Other useful research knobs:

```bash
uv run ais-backtest --start 2020-06-01 --strategy top-bottom --long-count 3 --short-count 3
uv run ais-backtest --start 2020-06-01 --strategy top-bottom --weighting inverse-vol
uv run ais-backtest --start 2020-06-01 --strategy top-bottom --max-turnover 0.25
uv run ais-backtest --start 2020-06-01 --exit-weekly
uv run ais-backtest --start 2020-06-01 --universe all
```

For quicker debugging, run one optimizer setting instead of a full frontier at
each weekly rebalance:

```bash
uv run ais-backtest --start 2022-01-01 --single-portfolio --min-history-weeks 52
```

The backtester skips the random-forest signal refinement by default because a
walk-forward test retrains signals many times. Enable it only for heavier
research runs:

```bash
uv run ais-backtest --start 2022-01-01 --include-ml
```

Force a fresh recalculation instead of using stored features:

```bash
uv run ais-backtest --start 2022-01-01 --no-feature-store
```

Build the native C++ library:

```bash
cmake -S . -B build
cmake --build build
```

## Evaluate Signals

Signal evaluation should use the database because it tests the same `daily_bars`
data source the AIS will use for live decisions. The evaluator compares each
signal's predicted direction against the actual future return direction.

Run a recent evaluation from the AIS project root:

```bash
uv run python -m ais.signals.evaluation.evaluate_signals --start 2020-01-01 --tickers SPY XLK XLF TLT
```

Write detailed per-signal/per-ticker results:

```bash
uv run python -m ais.signals.evaluation.evaluate_signals \
  --start 2020-01-01 \
  --tickers SPY XLK XLF TLT \
  --horizon-weeks 4 \
  --threshold 0.25 \
  --output-csv src/ais/signals/evaluation/signal_predictions.csv \
  --metrics-csv src/ais/signals/evaluation/signal_metrics.csv
```

`signal_predictions.csv` contains row-level comparisons:

```text
signal_date, outcome_date, signal, ticker, signal_value,
predicted_direction, future_return, actual_direction, correct
```
