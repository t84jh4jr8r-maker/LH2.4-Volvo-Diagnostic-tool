"""Offline-only quality gates. No hardware or vehicle commands."""
import math, statistics

def finite(x):
    return type(x) in (int,float) and math.isfinite(x)

def continuity(meta):
    required={'status_last':('dropped_crank_edges','dropped_samples','tx_overruns'), 'stream':('crc_errors','frames_lost','bad_payloads','other_errors')}
    if not isinstance(meta,dict): return False
    return all(isinstance(meta.get(s),dict) and all(type(meta[s].get(k)) is int and meta[s][k]==0 for k in ks) for s,ks in required.items()) and meta.get('restarts')==[]

def idle_metrics(cycles, idle_confirmed=False, continuity_verified=False):
    out={'status':'NOT_TESTED','cv':None,'mean_rpm':None,'fault_confirmed':False}
    if idle_confirmed is not True or continuity_verified is not True or len(cycles)<3 or not all(finite(x) and x>0 for x in cycles): return out
    mean=statistics.mean(cycles)
    out.update(status='OBSERVATION_ONLY',cv=statistics.pstdev(cycles)/mean,mean_rpm=mean)
    return out

def pulse_width(start,end,verified=False):
    if verified is not True or type(start) is not int or type(end) is not int or start<0 or end<=start: return None
    return end-start

def jitter_metrics(expected,observed):
    if len(expected)!=len(observed) or len(expected)<3 or not all(finite(x) for x in (*expected,*observed)): return None
    if any(b<=a for seq in (expected,observed) for a,b in zip(seq,seq[1:])): return None
    errors=[(b-a)-(d-c) for a,b,c,d in zip(observed,observed[1:],expected,expected[1:])]
    if not all(finite(x) for x in errors): return None
    return {'interval_error_rms_us':math.hypot(*errors)/math.sqrt(len(errors)), 'interval_error_max_us':max(map(abs,errors)), 'count':len(errors)}
