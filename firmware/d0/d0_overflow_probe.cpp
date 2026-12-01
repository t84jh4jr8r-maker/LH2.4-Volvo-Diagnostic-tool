#include "d0_crank_capture.hpp"

#include <cassert>
#include <iostream>

using namespace volvo940::d0;

int main() {
    Config config;
    config.enabled = true;
    config.min_interval_us = 100u;
    config.max_interval_us = 10000u;
    D0Pipeline<2u> pipeline(config);
    assert(pipeline.captureFromIsr(1000u));
    assert(pipeline.captureFromIsr(2000u));
    assert(!pipeline.captureFromIsr(3000u));
    assert(pipeline.queueOverflowCount() == 1u);

    EdgeResult result{};
    assert(pipeline.processOne(result) && result.status == EDGE_FIRST);
    assert(pipeline.processOne(result) && result.interval_us == 1000u && result.interval_valid);
    assert(pipeline.captureFromIsr(4000u));
    assert(pipeline.processOne(result) && result.status == EDGE_ACCEPTED);
    assert(result.interval_valid && result.interval_us == 2000u);
    std::cout << "dropped_count=" << pipeline.queueOverflowCount()
              << " interval_after_dropped_edge_us=" << result.interval_us
              << " interval_valid=" << result.interval_valid << '\n';
}
