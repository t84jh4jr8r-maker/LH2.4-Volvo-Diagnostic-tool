"""Offline integration prototype. No vehicle commands or hardware access."""
import math, json, statistics, argparse
from dataclasses import dataclass
from volvo940_integrity import inspect_crank
from factory_spec_engine import compare, load_specs
from offline_quality import continuity, idle_metrics

@dataclass(frozen=True)
class Edge:
    timestamp_us: int
    valid: bool = True

def timing(edges, meta, quality, tick_us, ppr=None, verified=False, jitter_us=None):
    integrity=inspect_crank(edges,meta,quality)
    out={'reasons':list(integrity.reasons),'rpm':None,'status':'NOT_TESTED','jitter_us':None,'continuity_verified':continuity(meta)}
    if type(tick_us) not in (int,float) or not math.isfinite(tick_us) or tick_us<=0: return out
    if integrity.reasons or len(edges)<12: return out
    d=[b.timestamp_us-a.timestamp_us for a,b in zip(edges,edges[1:])]
    med=statistics.median(d)
    out.update(median_interval_us=med,tick_ratio=tick_us/med)
    if jitter_us is not None and type(jitter_us) in (int,float) and math.isfinite(jitter_us) and jitter_us>=0: out['jitter_us']=jitter_us
    gaps=[i for i,x in enumerate(d) if x>1.5*med]
    if any(x>20*med for x in d): out['reasons'].append('CAPTURE_GAP'); return out
    if verified is not True or type(ppr) is not int or ppr<3 or len(gaps)<3: return out
    counts=[b-a for a,b in zip(gaps,gaps[1:])]
    # Only explicitly verified single missing-tooth gap pattern; infer no PPR.
    if len(set(counts))!=1 or counts[0]>=ppr or any(abs(d[i]/med-(ppr-counts[0]+1))>0.25 for i in gaps): return out
    periods=[edges[b+1].timestamp_us-edges[a+1].timestamp_us for a,b in zip(gaps,gaps[1:])]
    out.update(rpm=60e6/statistics.median(periods),status='ESTIMATE' if continuity(meta) else 'ESTIMATE_UNVERIFIED_CONTINUITY',cycle_rpm=[60e6/p for p in periods])
    return out

def engine_state(rpm, key_on=None, starter=None, idle=None):
    if type(rpm) is bool: return 'UNKNOWN'
    if key_on is False and rpm==0: return 'ENGINE_OFF'
    if starter is True: return 'CRANKING'
    if rpm is None or type(rpm) not in (int,float) or not math.isfinite(rpm) or rpm<0: return 'UNKNOWN'
    if rpm==0 and key_on is True: return 'KEY_ON'
    if rpm>0 and idle is True and starter is False: return 'IDLE_CANDIDATE'
    return 'UNKNOWN'

def ignition(angle=None,dwell_us=None,sync=False,calibrated=False):
    def valid(x): return type(x) in (int,float) and math.isfinite(x)
    return {'spark_advance_deg':angle if sync is True and calibrated is True and valid(angle) else None,'dwell_us':dwell_us if calibrated is True and valid(dwell_us) and dwell_us>=0 else None,'combustion_confirmed':False}

DTC={'A2':{'111':'No faults detected','121':'AMM signal fault','123':'ECT signal fault','131':'RPM signal absent','212':'Oxygen sensor signal fault'},'A6':{'111':'No faults detected','131':'RPM sensor signal absent','143':'Knock sensor signal fault','214':'Intermittent RPM sensor signal absent','224':'ECT signal fault'}}
def dtc(socket,code):
    return {'socket':socket,'code':code,'description':DTC.get(socket,{}).get(code),'support_verified':False,'mode':1}

def dashboard(records, period_us=100000):
    if type(period_us) is not int or period_us<=0: raise ValueError('period')
    last=None
    previous=None
    for r in records:
        t=r['timestamp_us']
        if type(t) is not int or t<0: raise ValueError('timestamp')
        if previous is not None and t<previous: raise ValueError('reversed timestamp')
        previous=t
        if last is None or t-last>=period_us:
            yield dict(r); last=t

def run(data, *, specs=None):
    edges=[Edge(**x) for x in data.get('edges',[])]
    t=timing(edges,data.get('meta'),data.get('quality'),data.get('tick_us'),data.get('ppr'),data.get('pattern_verified',False))
    return {'timing':t,'idle_metrics':idle_metrics(t.get('cycle_rpm',[]), False, t['continuity_verified']),'engine_state':engine_state(t['rpm'],**data.get('state',{})),'factory':[compare(**x, specs=specs) for x in data.get('inspections',[])],'ignition':ignition(**data.get('ignition',{})),'dtc':[dtc(**x) for x in data.get('dtc',[])],'hardware_status':'UNVERIFIED','vehicle_connection_allowed':False}

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input')
    parser.add_argument('--specs', help='optional local participant-supplied specification JSON')
    args = parser.parse_args()
    try:
        specs = load_specs(args.specs) if args.specs else None
        with open(args.input, encoding='utf-8') as stream:
            data = json.load(stream)
        print(json.dumps(run(data, specs=specs), allow_nan=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f'integration prototype: {error}\n')
