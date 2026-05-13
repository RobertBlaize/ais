#include "ais/portfolio/Optimizer.hpp"

#include <algorithm>
#include <cmath>
#include <numeric>
#include <stdexcept>

namespace ais::portfolio {
namespace {

struct WeightBounds {
    std::vector<double> lower;
    std::vector<double> upper;
};

struct DirectionalTargets {
    double long_exposure;
    double short_exposure;
};

DirectionalTargets make_directional_targets(const OptimizerConstraints& constraints) {
    return {
        (constraints.gross_exposure + constraints.target_sum) / 2.0,
        (constraints.gross_exposure - constraints.target_sum) / 2.0,
    };
}

WeightBounds make_weight_bounds(const OptimizerInput& input) {
    const auto size = input.assets.size();
    const auto& constraints = input.config.constraints;
    WeightBounds bounds;
    bounds.lower.resize(size, constraints.min_weight);
    bounds.upper.resize(size, constraints.max_weight);

    if (!constraints.respect_signal_direction) {
        return bounds;
    }

    for (std::size_t i = 0; i < size; ++i) {
        if (input.expected_returns[i] > constraints.signal_deadband) {
            bounds.lower[i] = 0.0;
            bounds.upper[i] = constraints.max_weight;
        } else if (input.expected_returns[i] < -constraints.signal_deadband) {
            bounds.lower[i] = constraints.min_weight;
            bounds.upper[i] = 0.0;
        } else {
            bounds.lower[i] = 0.0;
            bounds.upper[i] = 0.0;
        }
    }

    return bounds;
}

void validate_input(const OptimizerInput& input) {
    const auto size = input.assets.size();
    if (size == 0) {
        throw std::runtime_error("assets cannot be empty");
    }
    if (input.expected_returns.size() != size) {
        throw std::runtime_error("expected_returns size must match assets size");
    }
    if (input.uncertainty.size() != size) {
        throw std::runtime_error("uncertainty size must match assets size");
    }
    if (input.covariance_matrix.size() != size) {
        throw std::runtime_error("covariance_matrix row count must match assets size");
    }
    for (const auto& row : input.covariance_matrix) {
        if (row.size() != size) {
            throw std::runtime_error("covariance_matrix must be square");
        }
    }

    const auto& constraints = input.config.constraints;
    if (constraints.min_weight > constraints.max_weight) {
        throw std::runtime_error("min_weight cannot exceed max_weight");
    }
    if (constraints.respect_signal_direction &&
        (constraints.min_weight > 0.0 || constraints.max_weight < 0.0)) {
        throw std::runtime_error("directional long/short bounds must allow zero weight");
    }
    if (constraints.signal_deadband < 0.0) {
        throw std::runtime_error("signal_deadband cannot be negative");
    }
    if (constraints.gross_exposure < 0.0) {
        throw std::runtime_error("gross_exposure cannot be negative");
    }

    const auto bounds = make_weight_bounds(input);
    if (!constraints.respect_signal_direction) {
        const double min_sum = std::accumulate(bounds.lower.begin(), bounds.lower.end(), 0.0);
        const double max_sum = std::accumulate(bounds.upper.begin(), bounds.upper.end(), 0.0);
        if (constraints.target_sum < min_sum || constraints.target_sum > max_sum) {
            throw std::runtime_error("target_sum is infeasible for configured bounds");
        }
        return;
    }

    if (std::abs(constraints.target_sum) > constraints.gross_exposure + 1e-12) {
        throw std::runtime_error("target_sum is infeasible for configured bounds");
    }

    const auto targets = make_directional_targets(constraints);
    if (targets.long_exposure < -1e-12 || targets.short_exposure < -1e-12) {
        throw std::runtime_error("gross_exposure and target_sum imply negative side exposure");
    }

    double long_capacity = 0.0;
    double short_capacity = 0.0;
    for (std::size_t i = 0; i < size; ++i) {
        if (input.expected_returns[i] > constraints.signal_deadband) {
            long_capacity += bounds.upper[i];
        } else if (input.expected_returns[i] < -constraints.signal_deadband) {
            short_capacity += -bounds.lower[i];
        }
    }
    if (targets.long_exposure > long_capacity + 1e-12) {
        throw std::runtime_error("gross_exposure requires more long capacity than positive signals allow");
    }
    if (targets.short_exposure > short_capacity + 1e-12) {
        throw std::runtime_error("gross_exposure requires more short capacity than negative signals allow");
    }
}

double dot(const std::vector<double>& left, const std::vector<double>& right) {
    return std::inner_product(left.begin(), left.end(), right.begin(), 0.0);
}

std::vector<double> matrix_vector_product(
    const std::vector<std::vector<double>>& matrix,
    const std::vector<double>& vector
) {
    std::vector<double> result(matrix.size(), 0.0);
    for (std::size_t row = 0; row < matrix.size(); ++row) {
        result[row] = dot(matrix[row], vector);
    }
    return result;
}

double robust_penalty(const std::vector<double>& weights, const std::vector<double>& uncertainty) {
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

double objective_value(const OptimizerInput& input, const std::vector<double>& weights) {
    const auto covariance_times_weights = matrix_vector_product(input.covariance_matrix, weights);
    const double expected_return = dot(weights, input.expected_returns);
    const double variance = dot(weights, covariance_times_weights);

    return expected_return
        - input.config.risk_aversion * variance
        - input.config.uncertainty_aversion * robust_penalty(weights, input.uncertainty)
        - input.config.l2_regularization * concentration_penalty(weights);
}

std::vector<double> project_to_bounded_simplex(
    const std::vector<double>& values,
    const WeightBounds& bounds,
    double target_sum
) {
    if (values.empty()) {
        if (std::abs(target_sum) > 1e-12) {
            throw std::runtime_error("target_sum is infeasible for empty bounds");
        }
        return {};
    }

    double lower = values.front() - bounds.upper.front();
    double upper = values.front() - bounds.lower.front();
    for (std::size_t i = 0; i < values.size(); ++i) {
        lower = std::min(lower, values[i] - bounds.upper[i]);
        upper = std::max(upper, values[i] - bounds.lower[i]);
    }

    for (int iteration = 0; iteration < 100; ++iteration) {
        const double lambda = (lower + upper) / 2.0;
        double sum = 0.0;
        for (std::size_t i = 0; i < values.size(); ++i) {
            sum += std::clamp(values[i] - lambda, bounds.lower[i], bounds.upper[i]);
        }

        if (sum > target_sum) {
            lower = lambda;
        } else {
            upper = lambda;
        }
    }

    const double lambda = (lower + upper) / 2.0;
    std::vector<double> projected(values.size(), 0.0);
    for (std::size_t i = 0; i < values.size(); ++i) {
        projected[i] = std::clamp(values[i] - lambda, bounds.lower[i], bounds.upper[i]);
    }
    return projected;
}

std::vector<double> project_to_directional_gross(
    const std::vector<double>& values,
    const OptimizerInput& input,
    const WeightBounds& bounds
) {
    const auto targets = make_directional_targets(input.config.constraints);
    std::vector<std::size_t> long_indices;
    std::vector<std::size_t> short_indices;
    std::vector<double> long_values;
    std::vector<double> short_values;
    WeightBounds long_bounds;
    WeightBounds short_bounds;

    for (std::size_t i = 0; i < values.size(); ++i) {
        if (input.expected_returns[i] > input.config.constraints.signal_deadband) {
            long_indices.push_back(i);
            long_values.push_back(values[i]);
            long_bounds.lower.push_back(0.0);
            long_bounds.upper.push_back(bounds.upper[i]);
        } else if (input.expected_returns[i] < -input.config.constraints.signal_deadband) {
            short_indices.push_back(i);
            short_values.push_back(-values[i]);
            short_bounds.lower.push_back(0.0);
            short_bounds.upper.push_back(-bounds.lower[i]);
        }
    }

    const auto projected_longs = project_to_bounded_simplex(
        long_values,
        long_bounds,
        targets.long_exposure
    );
    const auto projected_shorts = project_to_bounded_simplex(
        short_values,
        short_bounds,
        targets.short_exposure
    );

    std::vector<double> projected(values.size(), 0.0);
    for (std::size_t i = 0; i < long_indices.size(); ++i) {
        projected[long_indices[i]] = projected_longs[i];
    }
    for (std::size_t i = 0; i < short_indices.size(); ++i) {
        projected[short_indices[i]] = -projected_shorts[i];
    }
    return projected;
}

std::vector<double> project_weights(
    const std::vector<double>& values,
    const OptimizerInput& input,
    const WeightBounds& bounds
) {
    if (input.config.constraints.respect_signal_direction) {
        return project_to_directional_gross(values, input, bounds);
    }
    return project_to_bounded_simplex(values, bounds, input.config.constraints.target_sum);
}

std::vector<double> objective_gradient(const OptimizerInput& input, const std::vector<double>& weights) {
    const auto covariance_times_weights = matrix_vector_product(input.covariance_matrix, weights);
    std::vector<double> gradient(weights.size(), 0.0);

    for (std::size_t i = 0; i < weights.size(); ++i) {
        gradient[i] = input.expected_returns[i]
            - 2.0 * input.config.risk_aversion * covariance_times_weights[i]
            - 2.0 * input.config.uncertainty_aversion * weights[i] * input.uncertainty[i] * input.uncertainty[i]
            - 2.0 * input.config.l2_regularization * weights[i];
    }
    return gradient;
}

double distance_squared(const std::vector<double>& left, const std::vector<double>& right) {
    double distance = 0.0;
    for (std::size_t i = 0; i < left.size(); ++i) {
        const double diff = left[i] - right[i];
        distance += diff * diff;
    }
    return distance;
}

}  // namespace

OptimizerResult optimize_robust_portfolio(const OptimizerInput& input) {
    validate_input(input);

    const auto size = input.assets.size();
    const auto bounds = make_weight_bounds(input);
    std::vector<double> weights(size, input.config.constraints.target_sum / static_cast<double>(size));
    weights = project_weights(weights, input, bounds);

    bool converged = false;
    for (std::size_t iteration = 0; iteration < input.config.max_iterations; ++iteration) {
        const auto gradient = objective_gradient(input, weights);
        std::vector<double> candidate(size, 0.0);
        const double step = input.config.step_size / std::sqrt(static_cast<double>(iteration + 1));

        for (std::size_t i = 0; i < size; ++i) {
            candidate[i] = weights[i] + step * gradient[i];
        }
        candidate = project_weights(candidate, input, bounds);

        if (distance_squared(weights, candidate) < input.config.tolerance) {
            weights = candidate;
            converged = true;
            break;
        }
        weights = candidate;
    }

    const auto covariance_times_weights = matrix_vector_product(input.covariance_matrix, weights);
    const double expected_return = dot(weights, input.expected_returns);
    const double variance = dot(weights, covariance_times_weights);

    OptimizerResult result;
    result.assets = input.assets;
    result.weights = weights;
    result.expected_portfolio_return = expected_return;
    result.portfolio_volatility = std::sqrt(std::max(variance, 0.0));
    result.robust_penalty = robust_penalty(weights, input.uncertainty);
    result.objective_value = objective_value(input, weights);
    result.success = converged;
    result.message = converged ? "Converged" : "Reached max iterations";
    return result;
}

}  // namespace ais::portfolio
