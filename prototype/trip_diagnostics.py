"""Independent host-side pulse analysis. No physical I/O. Times in microseconds."""
import math

def positive(x):
    return type(x) in (int,float) and math.isfinite(x) and x>0

def capture(edges, start, end, complete):
    if complete is not True or type(start) is not int or type(end) is not int or end<=start or not isinstance(edges,list): return False
    last=start-1
    for t in edges:
        if type(t) is not int or not start<=t<=end or t<=last: return False
        last=t
    return True

def injector(edges,start,end,complete,initial_inactive,flow=None,count=None,dead_us=None):
    out={'status':'NOT_TESTED','pulse_count':None,'duty_pct':None,'fuel_lph_estimate':None,'fuel_liters_estimate':None,'widths_us':None,'periods_us':None}
    if not isinstance(edges,list) or any(not isinstance(e,(list,tuple)) or len(e)!=2 or type(e[1]) is not int for e in edges): return out
    if initial_inactive is not True or not capture([e[0] for e in edges],start,end,complete): return out
    if len(edges)%2 or any(e[1] != (i%2) for i,e in enumerate(edges)): return out
    widths=[edges[i+1][0]-edges[i][0] for i in range(0,len(edges),2)]
    periods=[edges[i][0]-edges[i-2][0] for i in range(2,len(edges),2)]
    out.update(status='OBSERVED',pulse_count=len(widths),widths_us=widths,periods_us=periods,duty_pct=100*sum(widths)/(end-start),command_present=bool(widths))
    if positive(flow) and type(count) is int and 1<=count<=16 and type(dead_us) in (int,float) and math.isfinite(dead_us) and dead_us>=0:
        liters=sum(max(0,w-dead_us) for w in widths)*flow*count/60e9
        out.update(fuel_liters_estimate=liters,fuel_lph_estimate=liters*3.6e9/(end-start),fuel_quality='MODEL_ESTIMATE')
    return out

def speed(edges,start,end,complete,pulses_km=None,max_age_us=None):
    out={'status':'NOT_TESTED','kmh':None,'distance_km':None,'pulse_count':None}
    if not capture(edges,start,end,complete): return out
    out.update(status='OBSERVED',pulse_count=len(edges))
    if not positive(pulses_km): return out
    out['distance_km']=len(edges)/pulses_km
    if len(edges)>=2 and positive(max_age_us) and end-edges[-1]<=max_age_us and edges[-1]-edges[-2]<=max_age_us:
        out['kmh']=3.6e9/(pulses_km*(edges[-1]-edges[-2]))
    return out

def analyze(data,history_ok):
    d=data.get('trip_capture',{}); out={}
    if not isinstance(d,dict): return out
    common=(d.get('start_us'),d.get('end_us'),history_ok and d.get('complete') is True)
    out['injector']=injector(d.get('injector_edges'),*common,d.get('initial_inactive'),d.get('flow_cc_min') if d.get('fuel_calibration_verified') is True else None,d.get('injector_count'),d.get('dead_us'))
    out['vss']=speed(d.get('vss_rising_edges'),*common,d.get('pulses_km') if d.get('vss_calibration_verified') is True else None,d.get('max_age_us'))
    f=out['injector']['fuel_lph_estimate']; v=out['vss']['kmh']; out['l_per_100km_estimate']=100*f/v if f is not None and positive(v) else None
    return out
