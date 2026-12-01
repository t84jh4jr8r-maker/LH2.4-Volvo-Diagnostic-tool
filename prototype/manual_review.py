"""TP31361/1 offline reference extensions; never drives a vehicle."""
import math
from manual_extended import decode_edges, virtual_model
from manual31361 import scan_codes

def result(status, **kw):
    return dict(status=status, source='TP31361/1', target_applicability='UNVERIFIED', vehicle_control_allowed=False, **kw)

def number(x): return type(x) in (int,float) and math.isfinite(x)

# Explicit observations, not automatic electrical tests. p36–37, 42–47.
BRANCHES={
 'D2': {'no_supply':['battery_to_relay_wiring'], 'pump_no_run':['relay_to_pump_wiring','pump'], 'relay_coil_open':['relay']},
 'D3': {'high':['return_line','vacuum_line','regulator'], 'low_rapid_rise':['regulator'], 'low_slow_rise':['filter','strainer','fuel_lines'], 'low_no_rise':['pump']},
 'D4': {'pressure_not_tracking':['regulator','vacuum_reference']},
 'E4': {'no_supply':['supply_wiring','fuse'], 'no_button_transition':['diagnostic_socket','wiring']},
 'E9': {'incorrect_resistance':['throttle_switch','wiring','intake_ground']},
 'E14': {'incorrect_resistance':['sensor','wiring','intake_ground']},
 'E17': {'high_resistance':['injector_branch','wiring']},
 'E21': {'continuity_ok_signal_missing':['speedometer_signal_source']},
 'F1': {'fault_follows_connector':['wiring'], 'fault_stays_injector':['injector']}}

def branch(step, observation):
    candidates=BRANCHES.get(step,{}).get(observation)
    return result('REFERENCE_ONLY' if candidates else 'NOT_TESTED', candidates=candidates or [], cause_confirmed=False)

def regulator_tracking(pressure_drop_kpa, vacuum_drop_kpa, uncertainty_kpa):
    if not all(number(x) and x>=0 for x in (pressure_drop_kpa,vacuum_drop_kpa,uncertainty_kpa)) or vacuum_drop_kpa==0: return result('NOT_TESTED')
    return result('REFERENCE_ONLY', residual_kpa=pressure_drop_kpa-vacuum_drop_kpa, compatible=abs(pressure_drop_kpa-vacuum_drop_kpa)<=uncertainty_kpa)

def decode_voltage(samples, *, low_v, high_v, max_gap_us, active_low, continuity=False, complete=False, **timing):
    """Offline sampled voltage; hysteresis, explicit boundaries, no invented timing."""
    bad=result('INCONCLUSIVE',code=None)
    if continuity is not True or complete is not True or type(active_low) is not bool or not all(number(x) for x in (low_v,high_v)) or low_v>=high_v or type(max_gap_us) is not int or max_gap_us<=0 or not isinstance(samples,list) or len(samples)<3: return bad
    edges=[]; last=None; state=None
    for s in samples:
        if not isinstance(s,(list,tuple)) or len(s)!=2: return bad
        t,v=s
        if type(t) is not int or t<0 or not number(v) or last is not None and not 0<t-last<=max_gap_us: return bad
        new=(int(not active_low) if v>=high_v else int(active_low) if v<=low_v else state)
        if new is None or state is None and new!=0: return bad
        if state is not None and new!=state: edges.append([t,new])
        state=new; last=t
    if state!=0:return bad
    # Sampling uncertainty can shift each measured interval by max_gap_us.
    if any(type(timing.get(k)) is not int for k in ('pulse_min_us','pulse_max_us','intra_min_us','intra_max_us','group_min_us','group_max_us')):return bad
    safe=dict(timing)
    for name in ('pulse','intra','group'):
        safe[name+'_min_us']+=max_gap_us; safe[name+'_max_us']-=max_gap_us
    out=decode_edges(edges,continuity=True,complete=True,**safe)
    return result(out['status'],code=out['code'],sampling_uncertainty_us=max_gap_us)

def replay(frames):
    """Multi-fault qualitative timeline, not a calibrated ECU simulator."""
    if not isinstance(frames,list):raise ValueError('frames')
    out=[]; last=-1
    for frame in frames:
        t=frame['timestamp_us']
        if type(t) is not int or t<=last:raise ValueError('timestamp')
        state=virtual_model(**frame['inputs']); last=t
        out.append(dict(timestamp_us=t,**state))
    return result('SYNTHETIC_ONLY',frames=out)

def analyze_review(data):
    return {'branches':[branch(**x) for x in data.get('manual_branches',[])], 'regulator':[regulator_tracking(**x) for x in data.get('regulator_tests',[])], 'voltage_decodes':[decode_voltage(**x) for x in data.get('manual_voltage_decodes',[])], 'replays':[replay(x) for x in data.get('manual_replays',[])]}
