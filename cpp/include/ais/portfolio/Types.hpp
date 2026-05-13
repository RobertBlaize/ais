#pragma once

#include <cstddef>
#include <string>
#include <vector>

namespace ais::portfolio {

struct OptimizerConstraints {
    double min_weight = -0.10;
    double max_weight = 0.10;
    double target_sum = 0.0;
    double gross_exposure = 1.0;
    bool respect_signal_direction = true;
    double signal_deadband = 1e-8;
};

struct RobustOptimizerConfig {
    double risk_aversion = 4.0;
    double uncertainty_aversion = 2.0;
    double l2_regularization = 0.05;
    std::size_t max_iterations = 20000;
    double step_size = 0.02;
    double tolerance = 1e-8;
    OptimizerConstraints constraints;
};

struct OptimizerInput {
    std::vector<std::string> assets;
    std::vector<double> expected_returns;
    std::vector<std::vector<double>> covariance_matrix;
    std::vector<double> uncertainty;
    RobustOptimizerConfig config;
};

struct OptimizerResult {
    std::vector<std::string> assets;
    std::vector<double> weights;
    double expected_portfolio_return = 0.0;
    double portfolio_volatility = 0.0;
    double robust_penalty = 0.0;
    double objective_value = 0.0;
    bool success = false;
    std::string message;
};

}  // namespace ais::portfolio
