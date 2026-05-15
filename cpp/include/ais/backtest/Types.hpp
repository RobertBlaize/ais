#pragma once

#include <string>
#include <vector>

namespace ais::backtest {

struct BacktestInput {
    std::vector<std::string> assets;
    std::vector<std::string> dates;
    std::vector<std::vector<double>> prices;
    std::vector<std::vector<double>> target_weights;
    std::vector<bool> rebalance_flags;
    double initial_capital = 100000.0;
    double transaction_cost_bps = 5.0;
};

struct BacktestResult {
    std::vector<std::string> dates;
    std::vector<double> equity_curve;
    std::vector<double> period_returns;
    std::vector<double> turnover;
    std::vector<double> transaction_costs;
    std::vector<double> final_weights;
    double total_return = 0.0;
    double annualized_return = 0.0;
    double annualized_volatility = 0.0;
    double max_drawdown = 0.0;
    double total_turnover = 0.0;
    double total_transaction_costs = 0.0;
    bool success = false;
    std::string message;
};

}  // namespace ais::backtest
