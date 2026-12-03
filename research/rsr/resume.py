"""Reproduce a 600-case experiment with bounded, isolated ngspice calls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from .experiment import STRATA, digitize, draw
from .spice import Simulator, netlist

BASE_SEED = 714253
# These trials time out with Gear. Preserve topology and parameters under trapezoidal integration.
TRAPEZOID_CASES = {914275, 20461260, 20461296}


def write_atomic(path, data):
    temp = path.with_suffix(path.suffix + ".partial")
    temp.write_bytes(data)
    temp.replace(path)


def case_setup(stratum, index, seed):
    scenario, fixture = draw(stratum, index, seed)
    original = netlist(fixture)
    deck = original.replace("method=gear", "method=trap") if seed in TRAPEZOID_CASES else original
    case = hashlib.sha256(f"rsr-v1/{seed}".encode()).hexdigest()[:16]
    return case, scenario, fixture, original, deck


def solve(folder, stratum, index, seed):
    case, scenario, fixture, _, deck = case_setup(stratum, index, seed)
    vectors = Simulator().run(deck)
    raw = digitize(vectors, fixture.topology, seed, scenario)
    payload = json.dumps(raw, separators=(",", ":")).encode()
    write_atomic(folder / "captures" / (case + ".json.gz"), gzip.compress(payload, mtime=0))


def recover(folder, stratum, index, seed):
    case, scenario, fixture, original, deck = case_setup(stratum, index, seed)
    path = folder / "captures" / (case + ".json.gz")
    if not path.exists():
        subprocess.run([sys.executable, "-m", "research.rsr.resume", str(folder),
                        "--one", stratum, str(index), str(seed)], timeout=20, check=True)
    if index < len(STRATA[stratum]) or deck != original:
        write_atomic(folder / "decks" / (case + ".cir"), deck.encode())
    if deck != original:
        write_atomic(folder / "decks" / (case + "-gear.cir"), original.encode())
    payload = gzip.decompress(path.read_bytes())
    return {"id": case, "stratum": stratum, "scenario": scenario, "seed": seed,
            "fixture": asdict(fixture), "solver": "trap" if deck != original else "gear",
            "deck_sha256": hashlib.sha256(deck.encode()).hexdigest(),
            "capture_sha256": hashlib.sha256(payload).hexdigest()}


def resume(folder, workers, *, seed=BASE_SEED):
    for name in ("captures", "decks"):
        (folder / name).mkdir(parents=True, exist_ok=True)
    jobs = [(stratum, index, seed + j * 100000 + index)
            for j, stratum in enumerate(STRATA) for index in range(100)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(recover, folder, *job) for job in jobs]
        key = [future.result() for future in futures]
    expected = {row["id"] + ".json.gz" for row in key}
    if expected != {path.name for path in (folder / "captures").glob("*.json.gz")}:
        raise ValueError("Unexpected capture files in experiment folder")
    write_atomic(folder / "truth.json", json.dumps(key, indent=1).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--seed", type=int, default=BASE_SEED)
    parser.add_argument("--one", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.one:
        stratum, index, seed = args.one
        solve(args.folder, stratum, int(index), int(seed))
    else:
        resume(args.folder, args.workers, seed=args.seed)
