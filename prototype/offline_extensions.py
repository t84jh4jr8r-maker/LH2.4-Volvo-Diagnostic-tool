"""Host-only diagnostic extensions. No physical transport or actuation."""
import argparse
import json
from pathlib import Path
import queue
import sys

from factory_spec_engine import load_specs
from integrated import engine_state, dtc, run
from offline_quality import idle_metrics
from rom_reference import load_offsets, load_rom

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

COUNTERS=('dropped_crank_edges','dropped_samples','tx_overruns')
def history_verified(meta):
    if not isinstance(meta,dict) or meta.get('history_complete') is not True: return False
    h=meta.get('status_history')
    return isinstance(h,list) and bool(h) and all(isinstance(s,dict) and all(type(s.get(k)) is int and s[k]==0 for k in COUNTERS) for s in h) and h[-1]==meta.get('status_last')

def analyze_session(data, *, specs=None, rom=None, rom_offsets=None):
    out=run(data, specs=specs); t=out['timing']; verified=t['continuity_verified'] and history_verified(data.get('meta'))
    t['continuity_verified']=verified
    if not verified:
        t.update(rpm=None,cycle_rpm=[],status='NOT_TESTED_HISTORY')
    # A single idle flag cannot establish an entire interval.
    out['idle_metrics']=idle_metrics(t.get('cycle_rpm',[]),False,verified)
    out['engine_state']=engine_state(t['rpm'],**data.get('state',{}))
    from manual_extended import analyze_extended
    out["manual_extended"]=analyze_extended(data)
    from manual_review import analyze_review
    from manual31361 import analyze_manual
    out["manual_review"]=analyze_review(data)
    from reverse_reference import analyze as analyze_reverse
    out["reverse_reference"]=analyze_reverse(data)
    from rom935_data import analyze as analyze_rom935
    out["rom935_reference"]=analyze_rom935(data, rom, rom_offsets)
    out["manual_reference"]=analyze_manual(data)
    from trip_diagnostics import analyze as analyze_trip
    out["trip_diagnostics"]=analyze_trip(data,history_verified(data.get("meta")))
    if "component_research" in data:
        from component_research import analyze as analyze_components
        out["component_research"] = analyze_components(data["component_research"], rom)
    if "driveability" in data:
        from driveability import analyze_driveability
        out["driveability"] = analyze_driveability(data["driveability"])
    if "diagnostic_capture" in data:
        from dlc_capture import analyze_diagnostic_capture
        out["diagnostic_capture"] = analyze_diagnostic_capture(data["diagnostic_capture"])
    return out

def synthetic_edges(revs=6,tooth_us=1000):
    if type(revs) is not int or not 3<=revs<=10000 or type(tooth_us) is not int or tooth_us<=0: raise ValueError('synthetic parameters')
    t=0; result=[]
    for _ in range(revs):
        for i in range(58):
            result.append({'timestamp_us':t}); t+=3*tooth_us if i==57 else tooth_us
    return result

class VirtualECU:
    """Abstract replay state machine; deliberately not an electrical VST protocol."""
    def __init__(self, codes):
        if not codes or any(not isinstance(c,str) or len(c)!=3 or any(x not in '12345' for x in c) for c in codes): raise ValueError('codes')
        self.codes=tuple(codes); self.index=0; self.socket=None
    def connect(self,socket):
        if socket not in ('A2','A6'): raise ValueError('socket')
        self.socket=socket; self.index=0
    def read(self):
        if self.socket is None: raise RuntimeError('not connected')
        c=self.codes[self.index]; self.index=(self.index+1)%len(self.codes)
        return dtc(self.socket,c)
    def disconnect(self): self.socket=None

class CaptureQueue:
    """Bounded nonblocking host queue; overflow is sticky and visible."""
    def __init__(self,capacity):
        if type(capacity) is not int or capacity<1: raise ValueError('capacity')
        self.q=queue.Queue(capacity); self.dropped=0
    def push(self,record):
        payload=json.dumps(record,allow_nan=False)
        try: self.q.put_nowait(payload); return True
        except queue.Full: self.dropped+=1; return False
    def pop(self):
        try: return json.loads(self.q.get_nowait())
        except queue.Empty: return None

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input')
    parser.add_argument('--specs', help='optional local specification JSON')
    parser.add_argument('--rom', help='optional local 32 KiB image for provisional calculations')
    parser.add_argument('--rom-offsets', help='optional JSON mapping of candidate table names to offsets')
    args = parser.parse_args()
    if bool(args.rom) != bool(args.rom_offsets):
        parser.error('--rom and --rom-offsets must be supplied together')
    try:
        specs = load_specs(args.specs) if args.specs else None
        blob = load_rom(args.rom) if args.rom else None
        offsets = load_offsets(args.rom_offsets) if args.rom_offsets else None
        with open(args.input, encoding='utf-8') as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError('input must be a JSON object')
        out = analyze_session(data, specs=specs, rom=blob, rom_offsets=offsets)
        print(json.dumps(out, allow_nan=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f'offline diagnosis: {error}\n')


if __name__=='__main__':
    main()
