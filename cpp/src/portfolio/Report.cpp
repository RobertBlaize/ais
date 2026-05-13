#include "ais/portfolio/Report.hpp"

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <numeric>
#include <ostream>

namespace ais::portfolio {
namespace {

const char* direction(double weight) {
    if (weight > 1e-8) {
        return "Long";
    }
    if (weight < -1e-8) {
        return "Short";
    }
    return "Flat";
}

}  // namespace

void print_optimizer_report(const OptimizerInput& input, const OptimizerResult& result, std::ostream& out) {
    out << "\nRobust Portfolio Optimizer (C++)\n";
    out << "================================\n";
    out << "Success: " << (result.success ? "true" : "false") << '\n';
    out << "Message: " << result.message << "\n\n";

    out << "Allocation\n";
    out << "Ticker    Side      Weight    Expected Return    Uncertainty\n";
    for (std::size_t i = 0; i < result.assets.size(); ++i) {
        const double display_weight = std::abs(result.weights[i]) < 0.00005 ? 0.0 : result.weights[i];
        out << std::left << std::setw(8) << result.assets[i]
            << std::left << std::setw(7) << direction(result.weights[i])
            << std::right << std::setw(8) << std::fixed << std::setprecision(2) << display_weight * 100.0 << "%"
            << std::setw(17) << input.expected_returns[i] * 100.0 << "%"
            << std::setw(14) << input.uncertainty[i] * 100.0 << "%\n";
    }

    double long_exposure = 0.0;
    double short_exposure = 0.0;
    for (const double weight : result.weights) {
        long_exposure += std::max(weight, 0.0);
        short_exposure += std::max(-weight, 0.0);
    }
    double net_exposure = std::accumulate(result.weights.begin(), result.weights.end(), 0.0);
    net_exposure = std::abs(net_exposure) < 0.00005 ? 0.0 : net_exposure;

    out << "\nPortfolio Diagnostics\n";
    out << "Net exposure:     " << std::fixed << std::setprecision(2)
        << net_exposure * 100.0 << "%\n";
    out << "Gross exposure:   " << (long_exposure + short_exposure) * 100.0 << "%\n";
    out << "Long exposure:    " << long_exposure * 100.0 << "%\n";
    out << "Short exposure:   " << short_exposure * 100.0 << "%\n";
    out << "Expected return: " << std::fixed << std::setprecision(2)
        << result.expected_portfolio_return * 100.0 << "%\n";
    out << "Volatility:      " << result.portfolio_volatility * 100.0 << "%\n";
    out << "Robust penalty:  " << std::setprecision(6) << result.robust_penalty << '\n';
    out << "Objective value: " << result.objective_value << '\n';
}

}  // namespace ais::portfolio
