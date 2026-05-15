#include "ais/backtest/BacktestEngine.hpp"

#include <algorithm>
#include <cmath>
#include <numeric>
#include <stdexcept>

namespace ais::backtest {
namespace {

constexpr double trading_days_per_year = 252.0;

void validate_input(const BacktestInput& input) {
    const auto rows = input.dates.size();
    const auto assets = input.assets.size();
    if (assets == 0) {
        throw std::runtime_error("backtest requires at least one asset");
    }
    if (rows < 2) {
        throw std::runtime_error("backtest requires at least two dates");
    }
    if (input.prices.size() != rows ||
        input.target_weights.size() != rows ||
        input.rebalance_flags.size() != rows) {
        throw std::runtime_error("backtest row counts do not match");
    }
    if (input.initial_capital <= 0.0) {
        throw std::runtime_error("initial_capital must be positive");
    }
    if (input.transaction_cost_bps < 0.0) {
        throw std::runtime_error("transaction_cost_bps cannot be negative");
    }
    for (std::size_t row = 0; row < rows; ++row) {
        if (input.prices[row].size() != assets ||
            input.target_weights[row].size() != assets) {
            throw std::runtime_error("backtest column counts do not match assets");
        }
        for (const double price : input.prices[row]) {
            if (!std::isfinite(price) || price <= 0.0) {
                throw std::runtime_error("backtest prices must be finite and positive");
            }
        }
        for (const double weight : input.target_weights[row]) {
            if (!std::isfinite(weight)) {
                throw std::runtime_error("backtest weights must be finite");
            }
        }
    }
}

double vector_sum_abs_diff(
    const std::vector<double>& left,
    const std::vector<double>& right
) {
    double total = 0.0;
    for (std::size_t i = 0; i < left.size(); ++i) {
        total += std::fabs(left[i] - right[i]);
    }
    return total;
}

std::vector<double> asset_returns(
    const std::vector<double>& current_prices,
    const std::vector<double>& previous_prices
) {
    std::vector<double> returns(current_prices.size(), 0.0);
    for (std::size_t i = 0; i < current_prices.size(); ++i) {
        returns[i] = current_prices[i] / previous_prices[i] - 1.0;
    }
    return returns;
}

double dot(const std::vector<double>& left, const std::vector<double>& right) {
    return std::inner_product(left.begin(), left.end(), right.begin(), 0.0);
}

std::vector<double> drift_weights(
    const std::vector<double>& weights,
    const std::vector<double>& returns,
    double portfolio_return
) {
    std::vector<double> drifted(weights.size(), 0.0);
    const double denominator = 1.0 + portfolio_return;
    if (std::fabs(denominator) < 1e-12) {
        return drifted;
    }
    for (std::size_t i = 0; i < weights.size(); ++i) {
        drifted[i] = weights[i] * (1.0 + returns[i]) / denominator;
    }
    return drifted;
}

double standard_deviation(const std::vector<double>& values) {
    if (values.size() < 2) {
        return 0.0;
    }
    const double mean = std::accumulate(values.begin(), values.end(), 0.0) /
        static_cast<double>(values.size());
    double variance = 0.0;
    for (const double value : values) {
        const double diff = value - mean;
        variance += diff * diff;
    }
    variance /= static_cast<double>(values.size() - 1);
    return std::sqrt(std::max(variance, 0.0));
}

double max_drawdown(const std::vector<double>& equity_curve) {
    double peak = equity_curve.front();
    double drawdown = 0.0;
    for (const double equity : equity_curve) {
        peak = std::max(peak, equity);
        if (peak > 0.0) {
            drawdown = std::min(drawdown, equity / peak - 1.0);
        }
    }
    return drawdown;
}

void rebalance(
    double& equity,
    std::vector<double>& current_weights,
    const std::vector<double>& target_weights,
    double transaction_cost_rate,
    double& row_turnover,
    double& row_cost
) {
    row_turnover = vector_sum_abs_diff(current_weights, target_weights);
    row_cost = equity * row_turnover * transaction_cost_rate;
    equity -= row_cost;
    current_weights = target_weights;
}

}  // namespace

BacktestResult run_backtest(const BacktestInput& input) {
    validate_input(input);

    const double transaction_cost_rate = input.transaction_cost_bps / 10000.0;
    const auto rows = input.dates.size();
    const auto assets = input.assets.size();

    BacktestResult result;
    result.dates = input.dates;
    result.equity_curve.reserve(rows);
    result.period_returns.reserve(rows - 1);
    result.turnover.assign(rows, 0.0);
    result.transaction_costs.assign(rows, 0.0);

    double equity = input.initial_capital;
    std::vector<double> current_weights(assets, 0.0);
    if (input.rebalance_flags.front()) {
        rebalance(
            equity,
            current_weights,
            input.target_weights.front(),
            transaction_cost_rate,
            result.turnover.front(),
            result.transaction_costs.front()
        );
    }
    result.equity_curve.push_back(equity);

    for (std::size_t row = 1; row < rows; ++row) {
        const double previous_equity = equity;
        const auto returns = asset_returns(input.prices[row], input.prices[row - 1]);
        const double portfolio_return = dot(current_weights, returns);
        equity *= (1.0 + portfolio_return);
        current_weights = drift_weights(current_weights, returns, portfolio_return);

        if (input.rebalance_flags[row]) {
            rebalance(
                equity,
                current_weights,
                input.target_weights[row],
                transaction_cost_rate,
                result.turnover[row],
                result.transaction_costs[row]
            );
        }

        if (equity <= 0.0 || !std::isfinite(equity)) {
            throw std::runtime_error("backtest equity became non-positive or invalid");
        }
        result.equity_curve.push_back(equity);
        result.period_returns.push_back(equity / previous_equity - 1.0);
    }

    result.final_weights = current_weights;
    result.total_return = result.equity_curve.back() / result.equity_curve.front() - 1.0;
    const double years = static_cast<double>(result.period_returns.size()) / trading_days_per_year;
    if (years > 0.0) {
        result.annualized_return = std::pow(1.0 + result.total_return, 1.0 / years) - 1.0;
    }
    result.annualized_volatility = standard_deviation(result.period_returns) *
        std::sqrt(trading_days_per_year);
    result.max_drawdown = max_drawdown(result.equity_curve);
    result.total_turnover = std::accumulate(result.turnover.begin(), result.turnover.end(), 0.0);
    result.total_transaction_costs = std::accumulate(
        result.transaction_costs.begin(),
        result.transaction_costs.end(),
        0.0
    );
    result.success = true;
    result.message = "Completed";
    return result;
}

}  // namespace ais::backtest
