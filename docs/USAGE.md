In general, uv is a build tool that can be used to run Python code.

Each module in the AIS package has a corresponding command line interface (CLI) that can be run using the `uv` command. The CLI for each module is defined in the `pyproject.toml` file under the `[project.scripts]` section as follows:

```pyproject.toml
[project.scripts]
ais = "ais.main:main"
ais-opt = "ais.portfolio:main"
```
## Portfolio Optimizer

Run the robust optimizer from all assets in the database:

```bash
uv run ais-opt
```

The default optimizer is long/short, market-neutral, and 100% gross exposed.
Positive composite signals are allowed to become long positions, negative
composite signals are allowed to become short positions, and near-zero signals
remain flat.

Run with a specific historical start date:

```bash
uv run ais-opt --start 2020-01-01 --min-weight -0.08 --max-weight 0.08 --gross-exposure 1.00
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
