"""Quantify matched-circuit counterexamples on a fixed ADC sampling grid."""
import csv
import json
from dataclasses import replace
from itertools import combinations
from pathlib import Path
import argparse
import numpy as np
from .experiment import digitize
from .spice import Fixture, Simulator, netlist
from .waveform import CHANNELS, analyze


def measure(out):
    sim = Simulator()
    report = []
    for top,faults in [("na",("contact_r","socket_r","wire_r")),
                       ("turbo",("feed_open","ballast_common_open"))]:
        analog = {}
        sampled = {}
        for f in faults:
            v = sim.run(netlist(Fixture(topology=top,fault=f)))
            capture = digitize(v,top,4270)
            codes = np.array([row[5] for row in capture["frames"]])
            physical = np.array([10*np.interp(
                [(row[1]+ch["offset_us"])*1e-6 for row in capture["frames"]],
                v["time"],v["adc"+ch["id"]]) for ch in capture["header"]["channels"]])
            sampled[f] = (codes,analyze(capture))
            analog[f] = physical
        for a,b in combinations(faults,2):
            ca,fa = sampled[a]
            cb,fb = sampled[b]
            report.append({"fixture":top,"pair":[a,b],"max_deviation_v_by_pin":
                           dict(zip(CHANNELS,abs(analog[a]-analog[b]).max(axis=1).tolist())),
                           "max_delta_adc_counts":int(abs(ca-cb).max()),
                           "changed_codes":int(np.count_nonzero(ca-cb)),
                           "compared_codes":int(ca.size),
                           "same_feature_labels":{v["kind"] for v in fa["findings"]}==
                                                 {v["kind"] for v in fb["findings"]}})
    out.write_text(json.dumps(report,indent=2))


def export_analog(folder):
    folder.mkdir(parents=True, exist_ok=True)
    simulator = Simulator()
    na = [Fixture(fault=fault) for fault in ("normal", "contact_r")]
    turbo = [Fixture(topology="turbo", fault="contact_open", bias=bias, clamp=clamp)
             for bias in ("pullup", "pulldown", "leak", "backfeed")
             for clamp in ("avalanche", "recirculate")]
    means = {}
    for fixture in (*na, *turbo):
        name = f"{fixture.topology}-{fixture.fault}-{fixture.bias}-{fixture.clamp}"
        deck = netlist(fixture)
        (folder / (name + ".cir")).write_text(deck)
        vectors = simulator.run(deck)
        with (folder / (name + ".csv")).open("w", newline="") as stream:
            rows = csv.writer(stream)
            rows.writerow(vectors)
            rows.writerows(zip(*vectors.values()))
        time = vectors["time"]
        window = (time > 0.005) & (time < 0.006)
        means[name] = {key: round(float(vectors[key][window].mean()), 4)
                       for key in ("lh4", "lh9", "lh18", "contactout", "feed")}
    (folder / "analog-summary.json").write_text(json.dumps(means, indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--analog-dir", type=Path)
    args = parser.parse_args()
    measure(args.output)
    if args.analog_dir:
        export_analog(args.analog_dir)
