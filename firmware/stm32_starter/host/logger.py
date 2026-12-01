#!/usr/bin/env python3
"""CSV logger for synthetic or serial Volvo 940 data."""
import argparse
import csv
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

HEADER = ["timestamp_us", "rpm", "maf_v", "ect_v", "o2_v",
          "inj_pw_us", "load_raw", "vbat_v"]

def parse_row(line):
    parts = [p.strip() for p in line.strip().split(",")]
    if not parts or parts[0] == "timestamp_us":
        return None
    if len(parts) != len(HEADER):
        return None
    try:
        vals = [float(x) for x in parts]
        if vals[0] < 0 or vals[1] < 0 or vals[5] < 0:
            return None
        return vals
    except ValueError:
        return None

def main():
    ap = argparse.ArgumentParser(description="Volvo 940 LH logger")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--input", choices=["mock"])
    src.add_argument("--port", help="serial port, e.g. COM5")
    ap.add_argument("--baud", type=int, default=460800)
    ap.add_argument("--outdir", default="logs")
    ap.add_argument("--duration", type=float, default=30.0,
                    help="mock mode duration in seconds")
    args = ap.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = outdir / f"volvo940_{stamp}.csv"
    count = 0

    proc = None
    ser = None
    try:
        if args.input == "mock":
            sim = Path(__file__).with_name("simulator.py")
            proc = subprocess.Popen(
                [sys.executable, str(sim), "--duration", str(args.duration)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                bufsize=1
            )
            stream = proc.stdout
        else:
            try:
                import serial
            except ImportError:
                raise SystemExit("pyserial이 필요합니다: python -m pip install pyserial")
            ser = serial.Serial(args.port, args.baud, timeout=1)
            stream = ser

        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(HEADER)
            print(f"Logging to: {path.resolve()}")
            while True:
                raw = stream.readline()
                if not raw:
                    if proc and proc.poll() is not None:
                        break
                    continue
                if isinstance(raw, bytes):
                    raw = raw.decode("ascii", errors="ignore")
                vals = parse_row(raw)
                if vals is None:
                    continue
                writer.writerow(vals)
                count += 1
                if count % 20 == 0:
                    f.flush()
                    print(f"{count} rows | RPM {vals[1]:.0f} | inj {vals[5]:.0f} us")
        print(f"Finished: {count} rows saved.")
    except KeyboardInterrupt:
        print("\nStopped by user.")
    finally:
        if ser:
            ser.close()
        if proc and proc.poll() is None:
            proc.terminate()

if __name__ == "__main__":
    main()
