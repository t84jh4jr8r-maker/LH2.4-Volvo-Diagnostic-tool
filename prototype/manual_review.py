"""TP31361/1 offline reference extensions; never drives a vehicle."""
from factory_spec_engine import finite as number
from manual_extended import decode_edges, virtual_model

def result(status, **kw):
    return dict(status=status, source='TP31361/1', target_applicability='UNVERIFIED', vehicle_control_allowed=False, **kw)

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

def decode_voltage(samples, *, low_v, high_v, max_gap_us, active_low,
                   continuity=False, complete=False, mode=1, **timing):
    """Offline sampled voltage; hysteresis, explicit boundaries, no invented timing."""
    bad = result('INCONCLUSIVE', code=None)
    if (continuity is not True or complete is not True or type(active_low) is not bool
            or not number(low_v) or not number(high_v) or low_v >= high_v
            or type(max_gap_us) is not int or max_gap_us <= 0
            or not isinstance(samples, list) or len(samples) < 3
            or timing.keys() != {'pulse_min_us', 'pulse_max_us', 'intra_min_us',
                                 'intra_max_us', 'group_min_us', 'group_max_us'}):
        return bad

    edges = []
    previous = None
    state = None
    for sample in samples:
        if not isinstance(sample, (list, tuple)) or len(sample) != 2:
            return bad
        timestamp, voltage = sample
        if (type(timestamp) is not int or timestamp < 0 or not number(voltage)
                or (previous is not None and not 0 < timestamp - previous <= max_gap_us)):
            return bad
        new_state = state
        if voltage >= high_v:
            new_state = int(not active_low)
        elif voltage <= low_v:
            new_state = int(active_low)
        if new_state is None or (state is None and new_state != 0):
            return bad
        if state is not None and new_state != state:
            edges.append([timestamp, new_state])
        state = new_state
        previous = timestamp
    if state != 0:
        return bad
    # Each transition occurred within its preceding sample interval.
    decoded = decode_edges(edges, continuity=True, complete=True, mode=mode,
                           interval_uncertainty_us=max_gap_us, **timing)
    return result(sampling_uncertainty_us=max_gap_us, **decoded)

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
