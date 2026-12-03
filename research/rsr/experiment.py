"""Generate blinded offline ADC captures with ngspice, analyze, then join truth for scoring."""
import argparse
import csv
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import gzip
import hashlib
import json
from pathlib import Path
import random
from statistics import median

import numpy as np
from .spice import Fixture, Simulator, netlist
from .waveform import (ADC_MAX, CHANNELS, N_FRAMES, PERIOD_US, POSSIBLE_SUPPLY_DROP,
                       START_US, SUPPLY_DROP, analyze, checksum, metadata, unpack)

# Each stratum cycles through distinct scenarios; each trial draws new circuit/acquisition parameters.
STRATA = {
    "normal": ("normal","key_off","fuel_cut","common_sag"),
    "relay": ("contact_r","socket_r","wire_r","coil_open","contact_open","welded"),
    "pump_main": ("pump_open","pump_request_off","main_open","lh9_open","feed_open","ballast_common_open"),
    "rpm_power": ("no_rotation","crank_no_signal","ground_shift","ecu_reset","driver_open"),
    "intermittent": ("bounce","one_injector","weak_contact","marginal_contact"),
    "quality_multiple": ("gap","long_gap","clock_reset","crc","missing_channel","clipping","multiple","profile_mismatch"),
}
QUALITY = {"gap","long_gap","clock_reset","crc","missing_channel","clipping","profile_mismatch"}
_sim = None


def digitize(analog, topology, seed, defect=None):
    head = metadata(topology)
    rng = np.random.default_rng(seed)
    times = START_US + np.arange(N_FRAMES)*PERIOD_US + rng.integers(-2,3,N_FRAMES)
    counts, masks = [], np.zeros(N_FRAMES,dtype=int)
    for i,ch in enumerate(head["channels"]):
        ts = (times+ch["offset_us"])*1e-6
        measured = 10*np.interp(ts,analog["time"],analog["adc"+ch["id"]])
        measured += rng.normal(0,0.007,N_FRAMES)  # synthetic input-referred noise (V)
        if defect=="clipping" and ch["id"]=="lh18":
            measured[N_FRAMES//2] = ch["max_v"]+5
        raw = (measured-ch["min_v"])*ADC_MAX/(ch["max_v"]-ch["min_v"])
        masks |= ((raw<0)|(raw>ADC_MAX)).astype(int)<<i
        counts.append(np.clip(np.rint(raw),0,ADC_MAX).astype(int))
    rows = []
    for i,codes in enumerate(np.array(counts).T.tolist()):
        row = [i,int(times[i]),0,255,int(masks[i]),codes]
        if i==N_FRAMES//2:
            if defect=="clock_reset":
                row[1:3] = [0,1]
            if defect=="missing_channel":
                row[3] &= ~(1<<CHANNELS.index("lh18"))
            if defect=="long_gap":
                row[1] += 10_000_000_000
        row.append(checksum(row))
        if i==N_FRAMES//2 and defect=="crc":
            row[-1] ^= 1
        rows.append(row)
    if defect=="gap":
        del rows[N_FRAMES//2]
    if defect=="profile_mismatch":
        head["profile"] = "generic-na"
    return {"header":head, "frames":rows}


def draw(stratum,index,seed):
    scenario = STRATA[stratum][index%len(STRATA[stratum])]
    rng = random.Random(seed)
    top = rng.choice(("na","na","turbo"))
    if scenario=="lh9_open":
        top = "na"
    elif scenario in {"main_open","ballast_common_open"}:
        top = "turbo"
    f = "normal" if scenario in QUALITY else scenario
    resistance = rng.uniform(0.4,3.0)
    if scenario in {"weak_contact","marginal_contact"}:
        f = "contact_r"
        resistance = rng.uniform(0.04,0.15) if scenario=="weak_contact" else rng.uniform(0.15,0.55)
    return scenario,Fixture(top,f,rng.uniform(10,15),rng.uniform(0.03,0.18),resistance,
                            rng.uniform(11,19),rng.uniform(0.002,0.007),
                            rng.choice(("pullup","pulldown","backfeed","leak")),
                            rng.choice(("avalanche","recirculate")),rng.uniform(1.0,2.2),
                            rng.choice(("diode","resistor")))


def generate_one(args):
    global _sim
    folder,stratum,index,seed = args
    if _sim is None:
        _sim = Simulator()
    case = hashlib.sha256(f"rsr-v1/{seed}".encode()).hexdigest()[:16]
    scenario,fixture = draw(stratum,index,seed)
    deck = netlist(fixture)
    analog = _sim.run(deck)
    raw = digitize(analog,fixture.topology,seed,scenario)
    content = json.dumps(raw,separators=(",",":")).encode()
    (folder/"captures"/(case+".json.gz")).write_bytes(gzip.compress(content,mtime=0))
    if index<len(STRATA[stratum]):
        (folder/"decks"/(case+".cir")).write_text(deck)
    return {"id":case,"stratum":stratum,"scenario":scenario,"seed":seed,"fixture":asdict(fixture),
            "deck_sha256":hashlib.sha256(deck.encode()).hexdigest(),
            "capture_sha256":hashlib.sha256(content).hexdigest()}


def generate(folder,per_stratum,seed,workers):
    # Refuse mixing separate experiments in one output directory.
    folder.mkdir(parents=True,exist_ok=True)
    for name in ("captures","decks"):
        (folder/name).mkdir()
    jobs = [(folder,k,i,seed+j*100000+i) for j,k in enumerate(STRATA) for i in range(per_stratum)]
    random.Random(seed).shuffle(jobs)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        key = list(pool.map(generate_one,jobs,chunksize=4))
    (folder/"truth.json").write_text(json.dumps(key,indent=1))


def read_capture(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def blind(capture_dir,output):
    # No truth path or generator metadata enters the classifier.
    results = {}
    for path in sorted(capture_dir.glob("*.json.gz")):
        results[path.name.split(".")[0]] = analyze(read_capture(path))
    if not results:
        raise ValueError("empty experiment")
    output.write_text(json.dumps(results,separators=(",",":")))


def _sag_verdict(positive, evaluated, detected):
    if not evaluated:
        return "abstain_positive" if positive else "abstain_negative"
    if positive:
        return "tp" if detected else "fn"
    return "fp" if detected else "tn"


def score(folder):
    key = json.loads((folder/"truth.json").read_text())
    findings = json.loads((folder/"blind.json").read_text())
    if {row["id"] for row in key}!=set(findings) or len(key)!=len(findings):
        raise ValueError("truth/capture mismatch")
    counts, types, metrics, candidate_metrics = Counter(), Counter(), Counter(), Counter()
    rows = []
    for case in key:
        f = findings[case["id"]]
        names = {obs["kind"] for obs in f["findings"]}
        topology = case["fixture"]["topology"]
        label = case["scenario"]
        positive = label in {"contact_r","wire_r","socket_r","multiple","weak_contact","marginal_contact"}
        negative = label in {"normal","common_sag"}
        counts[f["status"]] += 1
        types.update(names)
        detected = SUPPLY_DROP in names
        candidate = POSSIBLE_SUPPLY_DROP in names
        verdict = candidate_verdict = "out_of_scope"
        if topology=="na" and (positive or negative):
            evaluated = f["status"] == "FIXTURE_WINDOW_EVALUATED"
            verdict = _sag_verdict(positive, evaluated, detected)
            candidate_verdict = _sag_verdict(positive, evaluated, detected or candidate)
            metrics[verdict] += 1
            candidate_metrics[candidate_verdict] += 1
        pulses = f["pulses"]
        events = [e for e in f["findings"] if e["kind"] == SUPPLY_DROP]
        rows.append([case["id"],case["stratum"],label,topology,f["status"],f.get("reason",""),
                     "|".join(sorted(names)),verdict,len(pulses),
                     round(median([p["sag_v"] for p in pulses]),5) if pulses else "",
                     events[2]["buffer_seq"][1] if len(events)>=3 else "", candidate_verdict])
    with (folder/"scores.csv").open("w",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["id","stratum","case","topology","status","reason","features","sag_score",
                         "pulses","median_sag_v","third_event_postbuffer_seq","sag_score_including_candidates"])
        writer.writerows(rows)
    report = {"trials":len(key),"per_stratum":dict(Counter(r["stratum"] for r in key)),
              "status":counts,"traces_with_feature":types,"na_increased_series_r_vs_normal_or_common_sag":metrics,
              "na_increased_series_r_vs_normal_or_common_sag_including_candidates":candidate_metrics}
    (folder/"summary.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


def export_example(path,dest):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    raw = read_capture(path)
    profile,t,v = unpack(raw)
    with dest.with_suffix(".csv").open("w",newline="") as stream:
        w = csv.writer(stream)
        w.writerow(["frame_time_us",*[ch+"_V" for ch in CHANNELS]])
        w.writerows(zip(t,*(v[ch] for ch in CHANNELS)))
    ms = np.array(t)/1000
    fig,axes = plt.subplots(3,1,figsize=(8,5.5),sharex=True,layout="constrained")
    for ch in ("lh4","lh9"):
        axes[0].plot(ms,v[ch],label=ch.upper())
    axes[0].legend(ncol=2)
    axes[1].plot(ms,v["lh18"],color="#6d4290",label="LH18")
    axes[1].legend()
    axes[2].plot(ms,np.subtract(v["lh4"],v["lh9"]),color="#216d57",label="LH4 minus LH9")
    axes[2].legend()
    for ax in axes:
        ax.set_ylabel("V")
        ax.grid(alpha=0.2)
    axes[-1].set_xlabel("Frame time (ms)")
    fig.suptitle(f"Synthetic ADC capture · {profile.upper()} fixture · {path.name[:16]}")
    fig.savefig(dest.with_suffix(".png"),dpi=145)
    plt.close(fig)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("folder",type=Path)
    gen.add_argument("--per-stratum",type=int,default=100)
    gen.add_argument("--seed",type=int,default=714253)
    gen.add_argument("--workers",type=int,default=3)
    run = sub.add_parser("blind")
    run.add_argument("captures",type=Path)
    run.add_argument("results",type=Path)
    scoring = sub.add_parser("score")
    scoring.add_argument("folder",type=Path)
    example = sub.add_parser("example")
    example.add_argument("capture",type=Path)
    example.add_argument("dest",type=Path)
    args = parser.parse_args()
    if args.command=="generate":
        generate(args.folder,args.per_stratum,args.seed,args.workers)
    elif args.command=="blind":
        blind(args.captures,args.results)
    elif args.command=="score":
        score(args.folder)
    else:
        export_example(args.capture,args.dest)
