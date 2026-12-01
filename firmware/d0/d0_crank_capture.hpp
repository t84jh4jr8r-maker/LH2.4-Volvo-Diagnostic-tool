#ifndef VOLVO940_D0_CRANK_CAPTURE_HPP
#define VOLVO940_D0_CRANK_CAPTURE_HPP

#include <stdint.h>
#include <stddef.h>
#include <atomic>

namespace volvo940 { namespace d0 {

enum EventStatus : uint8_t {
    EDGE_ACCEPTED = 0,
    EDGE_FIRST,
    EDGE_REJECTED_TOO_SOON,
    EDGE_REBASED_LONG_GAP,
    EDGE_REBASED_AMBIGUOUS,
    EDGE_REJECTED_DISABLED,
    EDGE_REJECTED_INVALID_CONFIG
};

struct Config {
    // Bench-characterized bounds only. Zero disables that bound.
    // These are NOT Volvo factory specifications.
    uint32_t min_interval_us;
    uint32_t max_interval_us;
    bool enabled;
    Config() : min_interval_us(0), max_interval_us(0), enabled(false) {}
};

inline bool validConfig(const Config& c) {
    if (c.min_interval_us >= 0x80000000u) return false;
    if (c.max_interval_us >= 0x80000000u) return false;
    if (c.min_interval_us != 0u && c.max_interval_us != 0u &&
        c.min_interval_us > c.max_interval_us) return false;
    return true;
}

struct EdgeResult {
    uint32_t timestamp_us;
    uint32_t interval_us;
    EventStatus status;
    bool interval_valid;
};

inline void satInc(uint32_t& value) {
    if (value != 0xFFFFFFFFu) ++value;
}

class CrankCapture {
public:
    explicit CrankCapture(const Config& cfg = Config())
        : cfg_(cfg), config_valid_(validConfig(cfg)), have_previous_(false),
          previous_us_(0), accepted_(0), rejected_early_(0), long_gaps_(0),
          ambiguous_(0) {}

    void configure(const Config& cfg) {
        cfg_ = cfg;
        config_valid_ = validConfig(cfg);
        reset();
    }

    void reset() {
        have_previous_ = false;
        previous_us_ = 0;
        accepted_ = rejected_early_ = long_gaps_ = ambiguous_ = 0;
    }

    // Deferred/task context only. ISR must enqueue captured CCR timestamps.
    // Unsigned subtraction supports one uint32 wrap if elapsed time is < 2^31 us.
    EdgeResult onEdge(uint32_t timestamp_us) {
        EdgeResult out = {timestamp_us, 0u, EDGE_REJECTED_DISABLED, false};
        if (!cfg_.enabled) return out;
        if (!config_valid_) {
            out.status = EDGE_REJECTED_INVALID_CONFIG;
            return out;
        }
        if (!have_previous_) {
            rebase(timestamp_us);
            out.status = EDGE_FIRST;
            return out;
        }

        const uint32_t dt = static_cast<uint32_t>(timestamp_us - previous_us_);
        out.interval_us = dt;
        if (dt == 0u || dt >= 0x80000000u) {
            satInc(ambiguous_);
            rebase(timestamp_us);
            out.status = EDGE_REBASED_AMBIGUOUS;
            return out;
        }
        if (cfg_.min_interval_us != 0u && dt < cfg_.min_interval_us) {
            satInc(rejected_early_);
            out.status = EDGE_REJECTED_TOO_SOON;
            return out; // Ignore glitch; preserve last accepted reference.
        }
        if (cfg_.max_interval_us != 0u && dt > cfg_.max_interval_us) {
            satInc(long_gaps_);
            rebase(timestamp_us); // Recover after stop/stall; do not emit an interval.
            out.status = EDGE_REBASED_LONG_GAP;
            return out;
        }

        rebase(timestamp_us);
        satInc(accepted_);
        out.status = EDGE_ACCEPTED;
        out.interval_valid = true;
        return out;
    }

    bool configValid() const { return config_valid_; }
    bool hasPrevious() const { return have_previous_; }
    uint32_t acceptedCount() const { return accepted_; }
    uint32_t rejectedEarlyCount() const { return rejected_early_; }
    uint32_t longGapCount() const { return long_gaps_; }
    uint32_t ambiguousCount() const { return ambiguous_; }

private:
    void rebase(uint32_t timestamp_us) {
        previous_us_ = timestamp_us;
        have_previous_ = true;
    }
    Config cfg_;
    bool config_valid_;
    bool have_previous_;
    uint32_t previous_us_;
    uint32_t accepted_, rejected_early_, long_gaps_, ambiguous_;
};

// Single-producer (capture ISR), single-consumer (main/task) bounded queue.
// Capacity must be a power of two. No allocation and no blocking.
// Confirm uint32 atomics are lock-free in the exact STM32 toolchain before ISR use.
template <size_t Capacity>
class CaptureQueue {
    static_assert(Capacity >= 2u, "Queue capacity must be >= 2");
    static_assert((Capacity & (Capacity - 1u)) == 0u,
                  "Queue capacity must be a power of two");
    static_assert(Capacity < 0x80000000u, "Queue capacity too large");
public:
    CaptureQueue() : head_(0u), tail_(0u), overflow_(0u) {}

    bool pushFromIsr(uint32_t timestamp_us) {
        const uint32_t head = head_.load(std::memory_order_relaxed);
        const uint32_t tail = tail_.load(std::memory_order_acquire);
        if (static_cast<uint32_t>(head - tail) >= Capacity) {
            satAtomicInc(overflow_);
            return false;
        }
        slots_[head & static_cast<uint32_t>(Capacity - 1u)] = timestamp_us;
        head_.store(head + 1u, std::memory_order_release);
        return true;
    }

    bool pop(uint32_t& timestamp_us) {
        const uint32_t tail = tail_.load(std::memory_order_relaxed);
        const uint32_t head = head_.load(std::memory_order_acquire);
        if (tail == head) return false;
        timestamp_us = slots_[tail & static_cast<uint32_t>(Capacity - 1u)];
        tail_.store(tail + 1u, std::memory_order_release);
        return true;
    }

    uint32_t overflowCount() const { return overflow_.load(std::memory_order_relaxed); }
    bool atomicsLockFree() const {
        return head_.is_lock_free() && tail_.is_lock_free() && overflow_.is_lock_free();
    }

private:
    static void satAtomicInc(std::atomic<uint32_t>& value) {
        uint32_t old = value.load(std::memory_order_relaxed);
        while (old != 0xFFFFFFFFu &&
               !value.compare_exchange_weak(old, old + 1u,
                   std::memory_order_relaxed, std::memory_order_relaxed)) {}
    }
    std::atomic<uint32_t> head_;
    std::atomic<uint32_t> tail_;
    std::atomic<uint32_t> overflow_;
    uint32_t slots_[Capacity];
};

// Complete software path: ISR only enqueues; task context drains and processes.
template <size_t Capacity>
class D0Pipeline {
public:
    explicit D0Pipeline(const Config& cfg = Config()) : capture_(cfg) {}

    bool captureFromIsr(uint32_t timestamp_us) {
        return queue_.pushFromIsr(timestamp_us);
    }

    bool processOne(EdgeResult& result) {
        uint32_t timestamp = 0u;
        if (!queue_.pop(timestamp)) return false;
        result = capture_.onEdge(timestamp);
        return true;
    }

    uint32_t queueOverflowCount() const { return queue_.overflowCount(); }
    bool atomicsLockFree() const { return queue_.atomicsLockFree(); }
    const CrankCapture& captureState() const { return capture_; }

private:
    CaptureQueue<Capacity> queue_;
    CrankCapture capture_;
};

// milli-RPM. PPR is an externally verified number of accepted edges per crank revolution.
// Zero means unknown: calculation is intentionally disabled.
inline bool intervalToRpm(uint32_t interval_us,
                          uint16_t verified_pulses_per_rev,
                          uint32_t& rpm_milli) {
    rpm_milli = 0u;
    if (interval_us == 0u || verified_pulses_per_rev == 0u) return false;
    const uint64_t denominator = static_cast<uint64_t>(interval_us) *
                                 verified_pulses_per_rev;
    const uint64_t value = 60000000000ULL / denominator;
    if (value > 0xFFFFFFFFULL) return false;
    rpm_milli = static_cast<uint32_t>(value);
    return true;
}

}} // namespace volvo940::d0
#endif
