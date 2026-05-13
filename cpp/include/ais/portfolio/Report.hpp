#pragma once

#include "ais/portfolio/Types.hpp"

#include <iosfwd>

namespace ais::portfolio {

void print_optimizer_report(const OptimizerInput& input, const OptimizerResult& result, std::ostream& out);

}  // namespace ais::portfolio
