#include "ais/backtest/BacktestEngine.hpp"
#include "ais/portfolio/Optimizer.hpp"

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

namespace py = pybind11;

namespace {

ais::portfolio::OptimizerInput make_input(
    const std::vector<std::string>& assets,
    const std::vector<double>& expected_returns,
    const std::vector<std::vector<double>>& covariance_matrix,
    const std::vector<double>& uncertainty,
    double risk_aversion,
    double uncertainty_aversion,
    double l2_regularization,
    double min_weight,
    double max_weight,
    double target_sum,
    double gross_exposure,
    bool respect_signal_direction,
    double signal_deadband,
    std::size_t max_iterations,
    double step_size,
    double tolerance
) {
    ais::portfolio::OptimizerInput input;
    input.assets = assets;
    input.expected_returns = expected_returns;
    input.covariance_matrix = covariance_matrix;
    input.uncertainty = uncertainty;
    input.config.risk_aversion = risk_aversion;
    input.config.uncertainty_aversion = uncertainty_aversion;
    input.config.l2_regularization = l2_regularization;
    input.config.constraints.min_weight = min_weight;
    input.config.constraints.max_weight = max_weight;
    input.config.constraints.target_sum = target_sum;
    input.config.constraints.gross_exposure = gross_exposure;
    input.config.constraints.respect_signal_direction = respect_signal_direction;
    input.config.constraints.signal_deadband = signal_deadband;
    input.config.max_iterations = max_iterations;
    input.config.step_size = step_size;
    input.config.tolerance = tolerance;
    return input;
}

}  // namespace

PYBIND11_MODULE(_ais_native, module) {
    module.doc() = "AIS native C++ extensions";

    py::class_<ais::backtest::BacktestResult>(module, "NativeBacktestResult")
        .def_readonly("dates", &ais::backtest::BacktestResult::dates)
        .def_readonly("equity_curve", &ais::backtest::BacktestResult::equity_curve)
        .def_readonly("period_returns", &ais::backtest::BacktestResult::period_returns)
        .def_readonly("turnover", &ais::backtest::BacktestResult::turnover)
        .def_readonly("transaction_costs", &ais::backtest::BacktestResult::transaction_costs)
        .def_readonly("final_weights", &ais::backtest::BacktestResult::final_weights)
        .def_readonly("total_return", &ais::backtest::BacktestResult::total_return)
        .def_readonly("annualized_return", &ais::backtest::BacktestResult::annualized_return)
        .def_readonly("annualized_volatility", &ais::backtest::BacktestResult::annualized_volatility)
        .def_readonly("max_drawdown", &ais::backtest::BacktestResult::max_drawdown)
        .def_readonly("total_turnover", &ais::backtest::BacktestResult::total_turnover)
        .def_readonly("total_transaction_costs", &ais::backtest::BacktestResult::total_transaction_costs)
        .def_readonly("success", &ais::backtest::BacktestResult::success)
        .def_readonly("message", &ais::backtest::BacktestResult::message);

    module.def(
        "run_backtest",
        [](const std::vector<std::string>& assets,
           const std::vector<std::string>& dates,
           const std::vector<std::vector<double>>& prices,
           const std::vector<std::vector<double>>& target_weights,
           const std::vector<bool>& rebalance_flags,
           double initial_capital,
           double transaction_cost_bps) {
            ais::backtest::BacktestInput input;
            input.assets = assets;
            input.dates = dates;
            input.prices = prices;
            input.target_weights = target_weights;
            input.rebalance_flags = rebalance_flags;
            input.initial_capital = initial_capital;
            input.transaction_cost_bps = transaction_cost_bps;
            return ais::backtest::run_backtest(input);
        },
        py::arg("assets"),
        py::arg("dates"),
        py::arg("prices"),
        py::arg("target_weights"),
        py::arg("rebalance_flags"),
        py::arg("initial_capital"),
        py::arg("transaction_cost_bps")
    );

    py::class_<ais::portfolio::OptimizerResult>(module, "NativeOptimizerResult")
        .def_readonly("assets", &ais::portfolio::OptimizerResult::assets)
        .def_readonly("weights", &ais::portfolio::OptimizerResult::weights)
        .def_readonly("expected_portfolio_return", &ais::portfolio::OptimizerResult::expected_portfolio_return)
        .def_readonly("portfolio_volatility", &ais::portfolio::OptimizerResult::portfolio_volatility)
        .def_readonly("robust_penalty", &ais::portfolio::OptimizerResult::robust_penalty)
        .def_readonly("objective_value", &ais::portfolio::OptimizerResult::objective_value)
        .def_readonly("success", &ais::portfolio::OptimizerResult::success)
        .def_readonly("message", &ais::portfolio::OptimizerResult::message);

    module.def(
        "optimize_robust_portfolio",
        [](const std::vector<std::string>& assets,
           const std::vector<double>& expected_returns,
           const std::vector<std::vector<double>>& covariance_matrix,
           const std::vector<double>& uncertainty,
           double risk_aversion,
           double uncertainty_aversion,
           double l2_regularization,
           double min_weight,
           double max_weight,
           double target_sum,
           double gross_exposure,
           bool respect_signal_direction,
           double signal_deadband,
           std::size_t max_iterations,
           double step_size,
           double tolerance) {
            const auto input = make_input(
                assets,
                expected_returns,
                covariance_matrix,
                uncertainty,
                risk_aversion,
                uncertainty_aversion,
                l2_regularization,
                min_weight,
                max_weight,
                target_sum,
                gross_exposure,
                respect_signal_direction,
                signal_deadband,
                max_iterations,
                step_size,
                tolerance
            );
            return ais::portfolio::optimize_robust_portfolio(input);
        },
        py::arg("assets"),
        py::arg("expected_returns"),
        py::arg("covariance_matrix"),
        py::arg("uncertainty"),
        py::arg("risk_aversion"),
        py::arg("uncertainty_aversion"),
        py::arg("l2_regularization"),
        py::arg("min_weight"),
        py::arg("max_weight"),
        py::arg("target_sum"),
        py::arg("gross_exposure"),
        py::arg("respect_signal_direction"),
        py::arg("signal_deadband"),
        py::arg("max_iterations"),
        py::arg("step_size"),
        py::arg("tolerance")
    );
}
