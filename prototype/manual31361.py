"""TP31361/1 (1988), 240 B230F 556/561 reference only. Offline, no I/O."""
import math
SOURCE='TP31361/1'
DTC=dict(zip('111 112 113 121 123 131 132 133 212 213 221 223 231 232 233 311 312 322'.split(),['No stored fault','Control unit','Injector circuit or flow','AMM signal','ECT signal','RPM signal absent','Battery voltage','Idle switch','Oxygen sensor signal','Full load switch','Lambda regulation','Idle valve signal','Adaptive lambda','Adaptive lambda','Idle valve closed / possible air leak','Speed signal','Knock enrichment signal','AMM burn-off']))
INPUT={'333':'Full load switch','332':'Idle switch','331':'RPM input','114':'AC request','134':'AC compressor','124':'Gear selector'}
# Printed pages, connector references, nominal observations; not live thresholds.
CHECKS={
'E4':(39,'4 / 12','Supply 12 V; diagnostic idle 12 V, button 0 V'),
'E5':(40,'35','Ignition supply present during cranking'),
'E6':(41,'5,17,19,29','Ground continuity approximately 0 ohm'),
'E7':(41,'5','Oxygen sensor shield continuity'),
'E8':(41,'1','Cranking voltmeter reading battery voltage; not waveform amplitude'),
'E9':(41,'2,3','Idle closed 0 ohm, open 2–3 kohm; full load open circuit / 0 ohm'),
'E10':(42,'6–7','AMM 2.5–4 ohm'),
'E11':(42,'9,21','System relay supply; original procedure active'),
'E12':(43,'20','Pump relay; original procedure active'),
'E13':(43,'AMM 1,5','AMM supply approximately 12 V'),
'E14':(44,'13','ECT -10 C 8260–10560; 20 C 2280–2720; 80 C 290–364 ohm'),
'E15':(44,'14','AC compressor circuit 0–5 ohm'),
'E16':(45,'15','AC request off approximately 1 kohm; on approximately 0 ohm'),
'E17':(45,'9–18','Injector parallel resistance approximately 4 ohm'),
'E18':(46,'9–32','Optional cold start valve approximately 10 ohm'),
'E19':(46,'28','Knock enrichment approximately 0.7 V ignition on'),
'E20':(46,'9–33','IAC approximately 8 ohm'),
'E21':(47,'34','Speed signal wiring continuity'),
'E22':(47,'30','N approximately 0 ohm; D open circuit'),
'E23':(47,'heater','Heater supply and resistance; original procedure active'),
'E24':(48,'ECU','Final check after other tests'),
'E25':(49,'CO','External CO meter'),
'E26':(49,'O2','Sensor oscillation; original procedure includes active grounding'),
'E27':(50,'AMM 1–4','Warm >60 C, prior approximately 2100 rpm, delay approximately 4 s, duration approximately 1 s'),
'E28':(50,'CO','Final CO check')}
def reference(code,mode=1):
    if type(mode) is not int or mode not in (1, 2):
        raise ValueError('passive modes only')
    if not isinstance(code, str) or len(code) != 3 or any(digit not in '123456789' for digit in code):
        raise ValueError('three nonzero flash digits required')
    description = (DTC if mode == 1 else INPUT).get(code)
    record = {
        'source': SOURCE,
        'source_locator': 'A3, printed p.27' if mode == 1 else 'A9–A13, printed pp.29–31',
        'profile': '240_B230F_556_561',
        'target_applicability': 'UNVERIFIED',
        'socket': 'A2',
        'mode': mode,
        'namespace': 'dtm1_dtc' if mode == 1 else 'dtm2_input_confirmation',
        'code': code,
        'description': description,
    }
    if mode == 2 and code == '124':
        record['scope_note'] = 'Historical response for automatic-transmission idle-speed compensation input.'
    return record
def decode_groups(groups,mode=1):
    if not isinstance(groups,list) or len(groups)!=3 or any(type(x) is not int or not 1<=x<=9 for x in groups): raise ValueError('three complete pulse groups required')
    return reference(''.join(map(str,groups)),mode)
def scan_codes(codes):
    """Check already decoded DTM1 responses through the first complete historical read cycle."""
    if isinstance(codes, (str, bytes, dict)) or not hasattr(codes, '__iter__'):
        raise ValueError('a sequence of separate DTM1 responses is required')
    seen = []
    complete = False
    for c in codes:
        if not isinstance(c, str) or c not in DTC:
            return {'codes': seen, 'status': 'UNKNOWN_CODE'}
        if c in seen:
            if c != seen[0]:
                return {'codes': seen, 'status': 'INCONSISTENT'}
            complete = True
            break
        if (c == '111' and seen) or '111' in seen or len(seen) >= 3:
            return {'codes': seen, 'status': 'INCONSISTENT'}
        seen.append(c)
    return {'codes':seen,'status':'COMPLETE_REFERENCE' if complete else 'INCOMPLETE','memory_may_be_full':len(seen)==3,'vehicle_healthy':None}
def injector_candidates(resistance,uncertainty,coil_min,coil_max,isolated=False):
    vals=(resistance,uncertainty,coil_min,coil_max)
    if isolated is not True or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in vals) or not 0<coil_min<=coil_max: return {'status':'NOT_TESTED','candidates':[]}
    candidates=[n for n in range(1,5) if resistance+uncertainty>=coil_min/n and resistance-uncertainty<=coil_max/n]
    return {'status':'REFERENCE_ONLY','candidates':candidates,'cylinder_identified':False,'target_applicability':'UNVERIFIED'}
def burnoff(stop_us,start_us,end_us,temp_c,prior_rpm,continuity=False):
    vals=(stop_us,start_us,end_us,temp_c,prior_rpm)
    if continuity is not True or any(type(x) not in (int,float) or not math.isfinite(x) for x in vals) or not 0<=stop_us<=start_us<end_us or temp_c<=60: return {'status':'NOT_TESTED'}
    return {'status':'REFERENCE_ONLY','delay_s':(start_us-stop_us)/1e6,'duration_s':(end_us-start_us)/1e6,'prior_rpm':prior_rpm,'reference_rpm':2100,'reference_delay_s':4,'reference_duration_s':1,'target_applicability':'UNVERIFIED'}
def stall_order(events,continuity=False,uncertainty_us=None):
    if continuity is not True or type(uncertainty_us) is not int or uncertainty_us<0 or not isinstance(events,dict) or not events or any(type(t) is not int or t<0 for t in events.values()): return {'status':'NOT_TESTED'}
    first=min(events.values()); candidates=sorted(k for k,t in events.items() if t-first<=2*uncertainty_us)
    return {'status':'INCONCLUSIVE' if len(candidates)>1 else 'OBSERVED_ORDER_ONLY','first_candidates':candidates,'cause_confirmed':False}
def virtual_expectations(state):
    return {'source':SOURCE,'target_applicability':'UNVERIFIED','injections_per_rev':{'CRANKING':2,'NORMAL_DRIVING':1}.get(state),'pump_expected_off':True if state=='STALL' else None,'synthetic_only':True}
def analyze_manual(data):
    references = [reference(**item) for item in data.get('manual_codes', [])]
    return {
        'reference_only': True,
        'dtc': [item for item in references if item['mode'] == 1],
        'dtc_scans': [scan_codes(codes) for codes in data.get('manual_dtc_scans', [])],
        'input_confirmations': [item for item in references if item['mode'] == 2],
        'input_groups': [decode_groups(groups, 2) for groups in data.get('input_groups', [])],
        'checks': {key: CHECKS[key] for key in data.get('manual_checks', []) if key in CHECKS},
        'injector': [injector_candidates(**item) for item in data.get('injector_tests', [])],
        'burnoff': [burnoff(**item) for item in data.get('burnoff_tests', [])],
        'stall': [stall_order(**item) for item in data.get('stall_tests', [])],
        'virtual': [virtual_expectations(state) for state in data.get('virtual_states', [])],
    }
