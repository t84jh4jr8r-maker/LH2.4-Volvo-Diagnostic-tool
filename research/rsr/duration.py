"""Sweep one synthetic NA contact interruption against the frozen fixture settings."""
import argparse
import csv
from pathlib import Path

from .experiment import digitize
from .spice import Fixture, Simulator, netlist
from .waveform import analyze


def sweep(output):
    simulator = Simulator()
    base = netlist(Fixture(fault="bounce"))
    with output.open("w", newline="") as stream:
        rows = csv.writer(stream)
        rows.writerow(["open_us","phase_us","seed","supply_low_observed","analysis_status"])
        for width in (50,100,150,200,250,300,400,600,1000):
            for phase in (0,10,20,30,40):
                start = 14000 + phase
                end = start + width
                bounce = f"Vbounce bounce 0 PWL(0 5 {start}u 5 {start+2}u 0 {end}u 0 {end+2}u 5)"
                deck = "\n".join(bounce if line.startswith("Vbounce ") else line
                                  for line in base.splitlines()) + "\n"
                seed = 8100 + width + phase
                raw = digitize(simulator.run(deck), "na", seed)
                result = analyze(raw)
                observed = any(f["kind"]=="lh9_low_with_lh21_low" for f in result["findings"])
                rows.writerow([width,phase,seed,int(observed),result["status"]])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    sweep(parser.parse_args().output)
