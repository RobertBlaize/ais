# Automated Investment System (AIS): Design and Implementation of a Signal-Driven Portfolio Research Platform

**Author:** Robert Rodriguez  
**Course:** FE800 Project in Financial Engineering  
**Date:** May 15, 2026

## Abstract

The Automated Investment System (AIS) is a Python and C++ application for researching, testing, and operating a systematic long/short investment workflow. AIS is a prototype automated investment system that combines a backend research pipeline with a desktop dashboard for analysis and review. The program combines market data ingestion, macroeconomic feature preparation, technical and macro signal generation, weekly expected-return forecasting, robust portfolio optimization, walk-forward backtesting, and a PySide6 desktop interface. Its design separates the research pipeline from the graphical interface, allowing the same backend logic to support command-line experiments and interactive desktop analysis.

AIS is structured around a weekly investment decision. Historical asset prices and macro data are transformed into reusable feature-store tables. Signals such as momentum, trend behavior, relative strength, macro sensitivity, volatility regime, and an optional machine-learning refinement are averaged into a composite signal. That composite signal is calibrated against historical next-week active returns to estimate expected weekly alpha and uncertainty. The optimizer then builds a constrained long/short portfolio while penalizing variance, forecast uncertainty, and concentration. Finally, the backtester evaluates the strategy with weekly rebalancing, transaction costs, turnover limits, and optional stop-loss behavior. The result is a full research platform rather than a single isolated model.

## Keywords

Systematic investing, portfolio optimization, backtesting, robust optimization, feature store, PySide6, financial engineering.

## 1. Introduction

Systematic investment systems need more than a forecasting model. A usable platform must collect data, transform it into stable features, estimate signals without look-ahead bias, translate forecasts into feasible portfolios, test historical performance, and expose the workflow through an interface that makes diagnostics understandable. AIS addresses this full process for a universe of exchange-traded funds and market proxies. The design is related to the classic mean-variance portfolio framework introduced by Markowitz (1952), later asset-pricing work by Sharpe (1964), and the active portfolio management process described by Grinold and Kahn (2000).

The program is designed as a research and operations tool for weekly allocation decisions. It supports a tradable ETF universe containing bond ETFs, sector ETFs, and SPY, while also tracking risk-free proxies, volatility indicators, and futures proxies for data and research purposes. The application uses PostgreSQL for persistent market and feature data, pandas and NumPy for data manipulation, scikit-learn for optional machine-learning refinement, native C++ for performance-sensitive optimization and backtest logic, and PySide6 for the desktop graphical user interface.

The long-term goal is to make AIS function like a weekly market forecast and decision workstation. The intended workflow is to review expected performance for the coming week, similar to checking a weather forecast; backtest alternative strategy settings; evaluate whether signal predictions have been historically reliable; execute a selected strategy once the projection is acceptable; and then monitor live performance after the strategy is in use.

AIS can be used from the command line or from the desktop application. The command-line tools are useful for repeatable research jobs such as updating the database, refreshing the feature store, running an optimizer, evaluating signals, and launching a backtest. The desktop application provides a workflow-oriented interface with pages for backtesting, signal diagnostics, forecasts, execution planning, and database coverage.

## 2. Program Overview

The project is organized as a Python package under `src/ais` with native extensions in `cpp`. The main subsystems are:

- `ais.input`: asset definitions, price ingestion, macro data updates, and feature-store construction.
- `ais.signals`: technical, macro, volatility, relative-strength, momentum, and optional machine-learning signals.
- `ais.portfolio`: weekly expected-return calibration, risk-free-rate estimation, robust optimization, efficient-frontier selection, and portfolio reporting.
- `ais.backtest`: walk-forward weekly scheduling and a native C++ backtest engine.
- `ais.desktop`: a PySide6 graphical interface organized into feature-specific pages.

The repository exposes several command-line entry points through `pyproject.toml`:

- `ais`: general database update workflow.
- `ais-update-macro`: macroeconomic data refresh.
- `ais-build-features`: feature-store refresh.
- `ais-opt`: portfolio optimization.
- `ais-backtest`: strategy backtesting.
- `ais-desktop`: desktop GUI.

This separation keeps the backend reusable. The GUI does not directly implement financial logic; it calls `DesktopApi`, a service boundary in `src/ais/desktop/services/api.py`. This is important because the same portfolio and backtest code can be tested, automated, and reused without depending on the desktop layer.

## 3. Data and Feature Store

AIS begins with a defined instrument universe. The asset file groups instruments into short-term Treasury ETFs, bond ETFs, sector ETFs, SPY as the market proxy, VIX as a volatility indicator, and futures proxies. The default tradable universe intentionally excludes risk-free instruments, non-tradable indicators, and futures proxies, leaving a cleaner ETF set for strategy testing.

Daily price data is stored in a PostgreSQL table named `daily_bars`. The database schema supports open, high, low, close, adjusted close, and volume fields keyed by ticker and date. Macroeconomic inputs are also stored in PostgreSQL and are converted into macro features used by the macro-sensitivity signal.

To avoid recalculating expensive historical features at every rebalance, AIS includes a feature-store layer. The feature store creates and refreshes tables for:

- daily asset returns,
- weekly asset returns,
- active weekly returns,
- individual signal values,
- composite signal values,
- forecast-training rows.

This design matters for walk-forward testing. A backtest can require many weekly rebalance calculations. If each rebalance recomputed the full signal history from raw prices, research iterations would be slower and less consistent. The feature store gives the optimizer and backtester a stable set of historical inputs, while still allowing a fresh calculation path when needed.

The core return calculations start from adjusted closing prices. If \(P_{i,t}\) is the adjusted close for asset \(i\) on date \(t\), the daily return stored in the feature pipeline is:

$$
r_{i,t}=\frac{P_{i,t}}{P_{i,t-1}}-1
$$

For each weekly signal date \(s\), AIS uses the next week's first available trading day \(e(s)\) as the entry date and the final trading day \(x(s)\) as the exit date. The realized weekly return is:

$$
R^{(w)}_{i,s}=\frac{P_{i,x(s)}}{P_{i,e(s)}}-1
$$

The active weekly return subtracts the cross-sectional median return for the universe \(\mathcal{U}\). This turns the forecast target into a relative-performance target:

$$
A_{i,s}=R^{(w)}_{i,s}-\operatorname{median}_{j \in \mathcal{U}}\left(R^{(w)}_{j,s}\right)
$$

![PostgreSQL Feature Store](docs/images/database-feature-store-real.png)

*Figure 1. PostgreSQL feature-store tables used by AIS, including forecast training rows, composite signals, weekly returns, macro data, and daily price bars.*

## 4. Signal Generation

The signal package is built in `ais.signals.package.generate_signal_package`. It validates input prices and computes several component signals. This signal-based approach follows the general empirical-finance idea that historical price behavior can contain cross-sectional information, including the momentum effect documented by Jegadeesh and Titman (1993):

- **Momentum:** captures recent price strength or weakness.
- **Trending behavior:** detects whether price movement shows persistent directional structure.
- **Relative strength:** compares assets against the cross-sectional universe.
- **Macro sensitivity:** links asset behavior to macroeconomic conditions.
- **Volatility regime:** adjusts for changing risk environments.
- **ML refinement:** optionally adds a machine-learning signal on top of the base signal set.

Each component produces a time series of ticker-level signal values. AIS then builds a composite signal by averaging the available components and normalizing the result. The composite serves as the central ranking and forecasting input. This approach is deliberately modular: individual signals can be tested independently, while the composite provides a single input for downstream forecasting and portfolio construction.

Let \(S_{k,i,t}\) be component signal \(k\) for asset \(i\) at time \(t\), and let \(K\) be the number of available signal components. AIS first averages the components:

$$
\bar{S}_{i,t}=\frac{1}{K}\sum_{k=1}^{K}S_{k,i,t}
$$

The composite is then scaled by a rolling four-week median absolute value and passed through a hyperbolic tangent function. With a 20-trading-day scale \(m_{i,t}\), the normalized composite signal is:

$$
m_{i,t}=\operatorname{median}_{\tau=t-19}^{t}\left|\bar{S}_{i,\tau}\right|
$$

$$
C_{i,t}=\tanh\left(\frac{\bar{S}_{i,t}}{m_{i,t}}\right)
$$

This maps extreme signal values toward \(-1\) or \(1\), while keeping weak or noisy values near zero.

Signal diagnostics are also available. The evaluation module compares predicted directions against realized future returns over a selected horizon. The GUI exposes metrics such as accuracy, precision, recall, information coefficient, and confusion-matrix counts. These diagnostics help determine whether a signal has directional value before it is used in a portfolio.

For a signal threshold \(\theta\), the predicted direction is:

$$
\hat{d}_{i,t}=
\begin{cases}
1, & C_{i,t} \ge \theta \\
-1, & C_{i,t} \le -\theta \\
0, & |C_{i,t}| < \theta
\end{cases}
$$

The realized direction is \(d_{i,t}=\operatorname{sign}(R_{i,t+h})\), where \(h\) is the evaluation horizon. Directional accuracy and classification diagnostics are then computed as:

$$
\operatorname{Accuracy}=\frac{TP+TN}{TP+TN+FP+FN}
$$

$$
\operatorname{Precision}_{up}=\frac{TP}{TP+FP}, \qquad
\operatorname{Recall}_{up}=\frac{TP}{TP+FN}
$$

The information coefficient is the correlation between signal values and future returns:

$$
IC=\operatorname{corr}\left(C_{i,t}, R_{i,t+h}\right)
$$

![Signals GUI](docs/images/gui-signals.png)

*Figure 2. Signal evaluation page with directional prediction metrics and recent prediction rows. The screenshot was captured from the actual PySide6 GUI using representative in-memory data.*

## 5. Forecasting Methodology

AIS converts composite signals into expected weekly active returns. The forecast module defines a weekly return as an approximate first-trading-day entry to final-trading-day exit within a week. The signal date is the previous week's final trading day, and the realized outcome is the following week's return.

The forecast target can be an active return, calculated as an asset's weekly return minus the cross-sectional median return for that week. This is appropriate for a long/short strategy because the system is often more interested in relative winners and losers than in absolute market direction.

For each asset, AIS calibrates a linear relationship between historical composite signal values and future weekly active returns. The calibration uses several safeguards. These safeguards are important because financial models are vulnerable to noise, overfitting, and unstable relationships, issues emphasized in both backtest-overfitting research and machine-learning finance literature (Bailey et al., 2014; Lopez de Prado, 2018):

- a rolling lookback window,
- a minimum observation requirement,
- ridge-style shrinkage,
- winsorization of extreme outcomes,
- forecast clipping,
- uncertainty floors and caps.

The result is a weekly expected-return estimate, a current signal value, an uncertainty estimate, and the number of training observations for every asset. The forecast page displays these outputs and sorts assets by expected weekly alpha.

The forecast calibration uses a regularized one-factor regression for each asset. For asset \(i\), AIS regresses active weekly returns \(A_{i,s}\) on historical composite signals \(C_{i,s}\). With ridge penalty \(\alpha\), shrinkage horizon \(h_s\), and \(n_i\) training observations, the shrinkage factor is:

$$
\lambda_i=\frac{n_i}{n_i+h_s}
$$

The slope estimate is:

$$
\hat{b}_i=
\lambda_i
\frac{\sum_s\left(C_{i,s}-\bar{C}_i\right)\left(A_{i,s}-\bar{A}_i\right)}
{\sum_s\left(C_{i,s}-\bar{C}_i\right)^2+\alpha}
$$

The intercept is shrunk toward zero:

$$
\hat{a}_i=\lambda_i\bar{A}_i-\hat{b}_i\bar{C}_i
$$

The current expected weekly active return is clipped to avoid overconfident forecasts:

$$
\hat{\mu}_i=
\operatorname{clip}\left(\hat{a}_i+\hat{b}_i C_{i,T},-c,c\right)
$$

Forecast uncertainty is based on the residual standard deviation with a penalty for smaller samples:

$$
\hat{q}_i=
\operatorname{clip}\left(
\operatorname{sd}\left(A_{i,s}-(\hat{a}_i+\hat{b}_iC_{i,s})\right)
\sqrt{1+\frac{h_s}{n_i}},
q_{min},
q_{max}
\right)
$$

![Forecast GUI](docs/images/gui-forecast.png)

*Figure 3. Forecast page showing expected weekly alpha, annualized alpha, uncertainty, training observations, and signal direction.*

## 6. Robust Portfolio Optimization

The portfolio optimizer translates forecasts into a constrained portfolio. The native C++ optimizer maximizes a robust objective of the form. The robust formulation is consistent with the practical motivation in robust portfolio optimization: expected returns are uncertain, so optimization should penalize forecast uncertainty rather than treating every estimate as exact (Fabozzi et al., 2007):

```text
objective =
    expected_return
    - risk_aversion * portfolio_variance
    - uncertainty_aversion * forecast_uncertainty_penalty
    - l2_regularization * concentration_penalty
```

The optimizer supports long/short constraints, minimum and maximum asset weights, target net exposure, gross exposure, and signal-direction rules. By default, the strategy is designed for a market-neutral, 100 percent gross-exposure book. Positive forecasts can become long positions, negative forecasts can become short positions, and near-zero forecasts can remain flat.

In mathematical form, the optimizer chooses portfolio weights \(w\) using expected weekly active returns \(\hat{\mu}\), covariance matrix \(\Sigma\), and forecast uncertainty vector \(\hat{q}\):

$$
\max_w
\left[
w^\top\hat{\mu}
-\gamma w^\top\Sigma w
-\eta \sum_i\left(w_i\hat{q}_i\right)^2
-\rho \lVert w\rVert_2^2
\right]
$$

Here, \(\gamma\) is risk aversion, \(\eta\) is uncertainty aversion, and \(\rho\) penalizes concentration. The weekly covariance matrix is estimated from recent weekly returns:

$$
\Sigma=\operatorname{cov}\left(R^{(w)}_{t-L+1:t}\right)
$$

The main constraints are:

$$
\sum_i w_i=\tau
$$

$$
\sum_i |w_i|=G
$$

$$
\ell_i \le w_i \le u_i
$$

where \(\tau\) is target net exposure, \(G\) is target gross exposure, and \(\ell_i,u_i\) are asset-level weight bounds. With signal-direction constraints enabled:

$$
w_i \ge 0 \text{ if } \hat{\mu}_i>d, \qquad
w_i \le 0 \text{ if } \hat{\mu}_i<-d, \qquad
w_i=0 \text{ if } |\hat{\mu}_i|\le d
$$

For a long/short book, the implied long and short side exposures are:

$$
L=\frac{G+\tau}{2}, \qquad S=\frac{G-\tau}{2}
$$

AIS can run a single risk-aversion setting or evaluate a robust efficient frontier across a grid of risk-aversion values. The frontier selection chooses the successful portfolio with the highest robust information ratio, where robust alpha subtracts a forecast-uncertainty penalty before dividing by portfolio volatility. This gives the system a practical way to avoid selecting a portfolio only because of an aggressive return estimate.

For each point on the frontier, AIS computes robust alpha and a robust information ratio:

$$
\alpha_{robust}=w^\top\hat{\mu}-\eta\sum_i\left(w_i\hat{q}_i\right)^2
$$

$$
IR_{robust}=\frac{\alpha_{robust}}{\sqrt{w^\top\Sigma w}}
$$

The selected portfolio is the successful frontier point with the largest \(IR_{robust}\).

The implementation uses pybind11 bindings so Python can call the C++ optimizer directly. This division is useful because pandas remains convenient for data preparation, while C++ handles iterative numerical work and backtest calculations.

## 7. Backtesting Design

AIS includes a weekly walk-forward backtest. The backtest is designed to reduce look-ahead bias by training only on information available before the target week. At each rebalance:

1. The system identifies the previous completed week.
2. It builds forecasts and portfolio weights from historical data up to that point.
3. It enters the portfolio on the first trading day of the next week.
4. It holds the portfolio until the next rebalance, unless optional risk controls trigger.

The backtester supports two strategy modes. The optimizer strategy uses the robust portfolio optimizer. The top/bottom strategy ranks assets by composite signal or expected return, then allocates to the highest-ranked long assets and lowest-ranked short assets. The top/bottom mode is useful because it tests whether the ranking signal has standalone value before adding optimizer complexity. This is also a practical guardrail against overfitting, since a ranking strategy can be evaluated before a more flexible optimizer is allowed to shape the final portfolio (Bailey et al., 2014).

For the top/bottom strategy, AIS forms a long set \(L_s\) from the highest-ranked assets and a short set \(S_s\) from the lowest-ranked assets. With equal weighting and 100 percent gross exposure:

$$
w_i=
\begin{cases}
\frac{0.5}{|L_s|}, & i \in L_s \\
-\frac{0.5}{|S_s|}, & i \in S_s \\
0, & \text{otherwise}
\end{cases}
$$

With inverse-volatility weighting, each side is weighted in proportion to \(1/\hat{\sigma}_i\), where \(\hat{\sigma}_i\) is recent weekly volatility.

The native C++ backtest engine tracks equity, daily returns, turnover, transaction costs, final weights, annualized return, volatility, maximum drawdown, and total turnover. The Python wrapper adds diagnostics such as average gross exposure, average net exposure, and long/short contribution estimates. The desktop backtest page exposes major controls, including start and end date, universe, capital, transaction cost, warmup length, ranking method, number of long and short positions, weighting style, turnover cap, stop loss, and weekly exit behavior.

The daily portfolio return is based on previous weights:

$$
r_{p,t}=w_{t-1}^{\top}r_t
$$

Before a rebalance, weights drift with asset returns:

$$
w^{-}_{i,t}=\frac{w_{i,t-1}\left(1+r_{i,t}\right)}{1+r_{p,t}}
$$

At rebalance time, turnover is:

$$
\Delta_t=\sum_i\left|w^{target}_{i,t}-w^{-}_{i,t}\right|
$$

With transaction cost rate \(c\), the cost paid at the rebalance is:

$$
TC_t=E_t^{-}\Delta_t c
$$

The equity curve evolves as:

$$
E_t=E_{t-1}\left(1+r_{p,t}\right)-TC_t
$$

AIS reports annualized return, annualized volatility, and maximum drawdown as:

$$
R_{ann}=\left(\frac{E_T}{E_0}\right)^{252/N}-1
$$

$$
\sigma_{ann}=\sqrt{252}\operatorname{sd}(r_{p,t})
$$

$$
MDD=\min_t\left(\frac{E_t}{\max_{\tau\le t}E_{\tau}}-1\right)
$$

![Backtest GUI](docs/images/backtest-results-real.png)

*Figure 4. Backtest page showing the selected strategy settings, performance metrics, and the start of the equity-curve panel from the user's actual AIS run.*

![AIS vs SPY Equity Curve](docs/images/backtest-equity-real.png)

*Figure 5. Backtest equity curve from the user's AIS run, showing the AIS strategy and SPY benchmark curves along with final portfolio weights.*

## 8. Case Study Results and Development Observations

The demonstrated backtest uses a top/bottom expected-return strategy with four long positions and one short position, inverse-volatility weighting, 2.5 basis points of transaction costs, and a 156-week warmup period. The run ends with $160,290 in equity from $100,000 of initial capital, a 60.29% total return, a 7.96% annualized return, 5.00% annualized volatility, and a -6.45% maximum drawdown. These results show that the system can connect the full workflow: stored data, signal generation, weekly forecasting, strategy construction, backtesting, and performance visualization.

Several development observations came out of building and testing AIS. First, recalculating every signal and training row during each run made the system very slow. Creating PostgreSQL feature-store tables and saving intermediate calculations materially improved speed because repeated backtests could reuse daily returns, weekly returns, signal values, composite signals, and forecast-training rows. Second, the backtest revealed very high turnover, in some runs reaching thousands of percent. This means that transaction-cost modeling and turnover control need further improvement before the system can be treated as realistic for live deployment. Third, performance improved after replacing a ridge-regression machine-learning refinement with a random-forest approach and after improving the feature logic. This suggests that feature design and model selection are central to the quality of the weekly forecast.

The intended next stage is to keep improving the logic, methodology, and execution code so AIS can eventually run with less manual intervention. The current version is a working research prototype; the long-term goal is a more autonomous system that can update data, generate weekly forecasts, evaluate strategy quality, create target trades, and monitor live performance.

## 9. Execution and Data Monitoring

AIS is not a live trading bot. The execution page converts forecast rankings into a target model book and displays order-like rows for manual review. It shows target weights, order weights, notional exposure, forecast values, signal values, and readiness status. The page also makes operational limitations explicit: broker connection and order routing are marked for manual review rather than treated as automated production features.

If account capital is \(K\), the target notional exposure for asset \(i\) is:

$$
N_i=K w_i
$$

If a current portfolio already exists with weight \(w^{current}_i\), the order weight needed to move to the target is:

$$
\Delta w_i=w_i-w^{current}_i
$$

and the corresponding order notional is:

$$
O_i=K\Delta w_i
$$

![Execution GUI](docs/images/gui-execution.png)

*Figure 6. Execution planning page showing a market-neutral long/short target book and operational checks.*

The data page summarizes database coverage. It reports row counts, entity counts, start dates, end dates, and status for the core data and feature-store tables. This page is important because systematic strategies are only as reliable as their input data. Missing feature tables, stale price rows, or incomplete macro data can invalidate backtest results or forecasts.

![Data GUI](docs/images/gui-data.png)

*Figure 7. Data page showing database and feature-store coverage.*

## 10. Software Engineering Design

AIS uses a layered architecture:

- The database and feature-store modules handle persistence.
- The signal modules produce reusable analytical features.
- The forecast module calibrates expected returns and uncertainty.
- The portfolio module converts forecasts into weights.
- The backtest module simulates historical execution.
- The desktop module presents workflows to the user.

This architecture reduces coupling. For example, the backtester can use precomputed feature-store values or recalculate features directly from prices. The desktop app can call the same backend functions as the command-line tools. Tests can exercise backend behavior without launching the GUI.

The project also uses dataclasses for typed results and requests. This makes interfaces clearer between modules. For example, the desktop backtest page sends a `BacktestRequest` to the service layer and receives a `BacktestViewResult`; the execution page receives an `ExecutionSnapshot`; the data page receives a `DataSnapshot`. These structured objects are easier to validate and maintain than passing unstructured dictionaries through the GUI.

## 11. Verification

The project includes automated tests for the core behavior. On May 15, 2026, the test suite was run with:

```bash
uv run pytest
```

The result was:

```text
26 passed in 6.86s
```

The tests cover imports, signals, macro input handling, signal diagnostics, signal evaluation, feature-store construction, ranking, portfolio optimization, and backtesting. This is a useful baseline because it verifies both Python logic and the Python-facing behavior of the native C++ components. Additional validation would still be needed before real capital deployment, especially around data quality, broker integration, slippage modeling, and production monitoring.

## 12. Limitations

AIS is a research platform and should not be interpreted as investment advice or a production trading system. Several limitations remain:

- The backtest uses daily close data, so intraday execution, bid-ask spread, market impact, and order queue effects are not fully modeled.
- The system depends on the quality and availability of external market and macro data.
- Forecasts are statistical estimates and can fail during regime changes.
- Turnover is still too high in some strategy settings, which can make paper returns unrealistic after transaction costs and market impact.
- The desktop execution page does not route orders to a broker.
- Database configuration is currently local and should be externalized before production use.
- More extensive out-of-sample reporting is needed before making claims about live performance.

These limitations are normal for an academic research system, but they define the boundary between a working project and a deployable investment platform.

## 13. Future Work

Several improvements would make AIS stronger:

- Add formal experiment reports that save backtest parameters, metrics, charts, and selected portfolios.
- Expand slippage and transaction-cost modeling beyond a fixed basis-point cost.
- Add stronger turnover controls, including rebalance bands, position persistence, and turnover-aware objective penalties.
- Add portfolio risk decomposition by asset, sector, and factor.
- Improve database configuration through environment variables or a settings file.
- Add broker-paper-trading integration while keeping manual approval controls.
- Add model monitoring for signal decay, feature drift, and forecast calibration error.
- Continue improving the random-forest signal refinement and feature engineering process.
- Expand execution code so the system can move from manual target-book review toward more autonomous operation.
- Build a richer performance report with rolling Sharpe ratio, rolling drawdown, turnover history, and long/short attribution.

## 14. Conclusion

AIS implements a complete signal-driven portfolio research workflow. It ingests financial and macro data, builds reusable features, evaluates multiple signal families, forecasts weekly active returns, constructs robust long/short portfolios, backtests strategies with realistic scheduling constraints, and exposes the workflow through a desktop interface. Its strongest design feature is the separation between backend analytics and frontend presentation. That structure makes the system testable, extensible, and useful for both command-line research and interactive review.

The program is not a finished trading platform, but it is a solid financial engineering project. It demonstrates the major components required for systematic portfolio research: data preparation, signal construction, forecast calibration, constrained optimization, backtest simulation, diagnostics, and user-facing workflow design.

## Appendix A: Code and Reproducibility

The complete AIS source code is organized as a Python package with native C++ extensions. The paper describes the methodology and system behavior, while the full source folder provides the complete implementation. The main implementation files are:

- `src/ais/input/feature_store.py`: builds and stores daily returns, weekly returns, signal values, composite signals, and forecast-training rows.
- `src/ais/signals/package.py`: combines momentum, trend, relative-strength, macro, volatility, and machine-learning signals.
- `src/ais/portfolio/forecast.py`: calibrates weekly expected returns from composite signals.
- `src/ais/portfolio/pipeline.py`: connects forecasts, covariance estimates, risk-free-rate estimates, and optimization.
- `cpp/src/portfolio/Optimizer.cpp`: implements the robust long/short optimizer.
- `cpp/src/backtest/BacktestEngine.cpp`: implements the native backtest engine.
- `src/ais/desktop`: implements the PySide6 desktop interface.

The project can be tested and run with:

```bash
uv run pytest
uv run ais-build-features --start 2020-01-01
uv run ais-backtest --start 2020-06-01
uv run --group desktop ais-desktop
```

The following two excerpts show representative parts of the implementation. The first excerpt shows how AIS builds reusable feature-store frames from price and macro data instead of recalculating every feature at each backtest run.

```python
def build_feature_store_frames(
    prices: pd.DataFrame,
    macro_data: pd.DataFrame | None = None,
    include_ml: bool = False,
    feature_version: str = FEATURE_VERSION,
) -> FeatureStoreFrames:
    data = validate_prices(prices)
    daily_returns = data.pct_change(fill_method=None).dropna(how="all")
    weekly_returns, entry_dates, exit_dates = compute_weekly_returns(data)
    active_weekly_returns = weekly_returns.sub(
        weekly_returns.median(axis=1),
        axis=0,
    )

    signals = generate_signal_package(
        data,
        macro_data=macro_data,
        include_ml=include_ml,
    )
    signal_values = _signals_to_rows(
        {name: frame for name, frame in signals.items() if name != "composite"},
        include_ml=include_ml,
        feature_version=feature_version,
    )
    composite_signals = _composite_to_rows(
        signals["composite"],
        include_ml=include_ml,
        feature_version=feature_version,
    )
    forecast_training_rows = _forecast_training_to_rows(
        signals["composite"],
        weekly_returns,
        active_weekly_returns,
        include_ml=include_ml,
        feature_version=feature_version,
    )
```

The second excerpt shows the C++ robust portfolio objective used by the optimizer. It rewards expected return and penalizes portfolio variance, forecast uncertainty, and concentration.

```cpp
double robust_penalty(
    const std::vector<double>& weights,
    const std::vector<double>& uncertainty
) {
    double penalty = 0.0;
    for (std::size_t i = 0; i < weights.size(); ++i) {
        const double exposure = weights[i] * uncertainty[i];
        penalty += exposure * exposure;
    }
    return penalty;
}

double concentration_penalty(const std::vector<double>& weights) {
    return dot(weights, weights);
}

double objective_value(
    const OptimizerInput& input,
    const std::vector<double>& weights
) {
    const auto covariance_times_weights =
        matrix_vector_product(input.covariance_matrix, weights);
    const double expected_return = dot(weights, input.expected_returns);
    const double variance = dot(weights, covariance_times_weights);

    return expected_return
        - input.config.risk_aversion * variance
        - input.config.uncertainty_aversion
            * robust_penalty(weights, input.uncertainty)
        - input.config.l2_regularization
            * concentration_penalty(weights);
}
```

## AI Usage Disclosure

Artificial intelligence tools were used to assist with drafting, editing, formatting, and organizing this written report. The project concept, implementation work, codebase, analysis decisions, screenshots, and final submission responsibility remain my own. AI assistance was used as a writing and review aid, not as a substitute for understanding the methodology or building the system.

## Internal Project References

1. `src/ais/input/assets.py` - instrument universe definitions.
2. `src/ais/input/feature_store.py` - feature-store table creation and refresh logic.
3. `src/ais/signals/package.py` - composite signal package construction.
4. `src/ais/portfolio/forecast.py` - weekly expected-return calibration.
5. `src/ais/portfolio/optimizer.py` and `cpp/src/portfolio/Optimizer.cpp` - robust portfolio optimization.
6. `src/ais/backtest/pipeline.py` and `cpp/src/backtest/BacktestEngine.cpp` - walk-forward schedule and native backtest engine.
7. `src/ais/desktop/main_window.py` and `src/ais/desktop/services/api.py` - desktop GUI shell and service boundary.

## Academic References

Bailey, D. H., Borwein, J. M., Lopez de Prado, M., & Zhu, Q. J. (2014). The probability of backtest overfitting. *Journal of Computational Finance, 20*(4), 39-69.

Fabozzi, F. J., Kolm, P. N., Pachamanova, D. A., & Focardi, S. M. (2007). *Robust Portfolio Optimization and Management*. John Wiley & Sons.

Grinold, R. C., & Kahn, R. N. (2000). *Active Portfolio Management: A Quantitative Approach for Producing Superior Returns and Controlling Risk* (2nd ed.). McGraw-Hill.

Jegadeesh, N., & Titman, S. (1993). Returns to buying winners and selling losers: Implications for stock market efficiency. *The Journal of Finance, 48*(1), 65-91.

Lopez de Prado, M. (2018). *Advances in Financial Machine Learning*. John Wiley & Sons.

Markowitz, H. (1952). Portfolio selection. *The Journal of Finance, 7*(1), 77-91.

Sharpe, W. F. (1964). Capital asset prices: A theory of market equilibrium under conditions of risk. *The Journal of Finance, 19*(3), 425-442.
