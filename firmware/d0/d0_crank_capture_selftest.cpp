#include "d0_crank_capture.hpp"
#include <cassert>
#include <stdint.h>
using namespace volvo940::d0;

int main() {
    Config c; c.enabled = true; c.min_interval_us = 100u; c.max_interval_us = 1000000u;
    CrankCapture cap(c);
    EdgeResult r = cap.onEdge(1000u); assert(r.status == EDGE_FIRST);
    r = cap.onEdge(2000u); assert(r.status == EDGE_ACCEPTED && r.interval_us == 1000u);
    r = cap.onEdge(2050u); assert(r.status == EDGE_REJECTED_TOO_SOON);
    r = cap.onEdge(3000u); assert(r.status == EDGE_ACCEPTED && r.interval_us == 1000u);
    assert(cap.acceptedCount() == 2u && cap.rejectedEarlyCount() == 1u);

    CrankCapture wrap(c);
    assert(wrap.onEdge(0xFFFFFF00u).status == EDGE_FIRST);
    r = wrap.onEdge(0x000002E8u);
    assert(r.status == EDGE_ACCEPTED && r.interval_us == 1000u);

    // Long gap must rebaseline; next normal edge must recover immediately.
    r = cap.onEdge(2000001u); assert(r.status == EDGE_REBASED_LONG_GAP);
    r = cap.onEdge(2001001u); assert(r.status == EDGE_ACCEPTED && r.interval_us == 1000u);
    assert(cap.longGapCount() == 1u);

    // Duplicate and half-range ambiguity rebaseline, not lock out future edges.
    CrankCapture amb(c);
    assert(amb.onEdge(500u).status == EDGE_FIRST);
    assert(amb.onEdge(500u).status == EDGE_REBASED_AMBIGUOUS);
    assert(amb.onEdge(1500u).status == EDGE_ACCEPTED);
    assert(amb.onEdge(0x800005DCu).status == EDGE_REBASED_AMBIGUOUS);
    assert(amb.onEdge(0x800009C4u).status == EDGE_ACCEPTED);

    Config bad; bad.enabled = true; bad.min_interval_us = 1000u; bad.max_interval_us = 100u;
    CrankCapture invalid(bad);
    assert(!invalid.configValid());
    assert(invalid.onEdge(10u).status == EDGE_REJECTED_INVALID_CONFIG);

    Config off; CrankCapture disabled(off);
    assert(disabled.onEdge(1u).status == EDGE_REJECTED_DISABLED);

    // Queue order, empty, full and overflow accounting.
    CaptureQueue<4u> q;
    assert(q.atomicsLockFree()); // Host check only; repeat on target toolchain.
    uint32_t ts = 0u;
    assert(!q.pop(ts));
    assert(q.pushFromIsr(11u)); assert(q.pushFromIsr(22u));
    assert(q.pushFromIsr(33u)); assert(q.pushFromIsr(44u));
    assert(!q.pushFromIsr(55u)); assert(q.overflowCount() == 1u);
    assert(q.pop(ts) && ts == 11u);
    assert(q.pop(ts) && ts == 22u);
    assert(q.pushFromIsr(55u));
    assert(q.pop(ts) && ts == 33u);
    assert(q.pop(ts) && ts == 44u);
    assert(q.pop(ts) && ts == 55u);
    assert(!q.pop(ts));

    // Integrated ISR-to-task path. Queue overflow is visible, never hidden.
    D0Pipeline<4u> pipeline(c);
    assert(pipeline.atomicsLockFree());
    assert(pipeline.captureFromIsr(10000u));
    assert(pipeline.captureFromIsr(11000u));
    EdgeResult pr = {0u, 0u, EDGE_REJECTED_DISABLED, false};
    assert(pipeline.processOne(pr) && pr.status == EDGE_FIRST);
    assert(pipeline.processOne(pr) && pr.status == EDGE_ACCEPTED && pr.interval_us == 1000u);
    assert(!pipeline.processOne(pr));

    // PPR unknown => RPM unavailable; example only, not a Volvo configuration.
    uint32_t rpm = 123u;
    assert(!intervalToRpm(1000u, 0u, rpm) && rpm == 0u);
    assert(intervalToRpm(1000u, 2u, rpm) && rpm == 30000000u);
    return 0;
}
