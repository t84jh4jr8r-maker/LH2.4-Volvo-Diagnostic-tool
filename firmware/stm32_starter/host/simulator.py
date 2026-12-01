#!/usr/bin/env python3
"""Generate safe, synthetic Volvo LH logger CSV rows. No vehicle I/O."""
import argparse
import math
import sys
import time

FIELDS = "timestamp_us,rpm,maf_v,ect_v,o2_v,inj_pw_us,load_raw,vbat_v"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=20.0, help="rows per second")
    ap.add_argument("--duration", type=float, default=0.0, help="seconds; 0 = run forever")
    args = ap.parse_args()
    if args.rate <= 0:
        ap.error("--rate must be positive")
    print(FIELDS, flush=True)
    start = time.monotonic()
    t0_us = time.time_ns() // 1000
    period = 1.0 / args.rate
    n = 0
    while True:
        elapsed = time.monotonic() - start
        if args.duration and elapsed >= args.duration:
            break
        # Synthetic warm idle -> gentle rev rise/fall.
        phase = elapsed % 18.0
        if phase < 5:
            rpm = 850 + 35 * math.sin(phase * 1.3)
        elif phase < 11:
            rpm = 850 + (phase - 5) * 520
        elif phase < 16:
            rpm = 3970 - (phase - 11) * 620
        else:
            rpm = 870 + 25 * math.sin(phase)
        maf_v = min(4.7, 0.55 + rpm / 1500.0 + 0.08 * math.sin(elapsed * 2))
        ect_v = 0.36 + 0.015 * math.sin(elapsed / 20.0)
        o2_v = 0.45 + 0.34 * math.sin(elapsed * 3.7)
        inj_pw_us = int(2200 + max(0, rpm - 850) * 1.15 + 250 * math.sin(elapsed * 1.7))
        load_raw = int(80 + (rpm - 850) / 35)
        vbat_v = 13.9 + 0.12 * math.sin(elapsed * 0.4)
        ts = t0_us + int(elapsed * 1_000_000)
        print(f"{ts},{rpm:.1f},{maf_v:.3f},{ect_v:.3f},{o2_v:.3f},{inj_pw_us},{load_raw},{vbat_v:.2f}", flush=True)
        n += 1
        target = start + n * period
        delay = target - time.monotonic()
        if delay > 0:
            time.sleep(delay)

if __name__ == "__main__":
    main()
