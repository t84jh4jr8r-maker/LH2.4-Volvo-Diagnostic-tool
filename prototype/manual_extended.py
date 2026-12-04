"""Offline TP31361/1 reference workflow. No vehicle I/O or target approval."""
from manual31361 import CHECKS, DTC, INPUT, reference
import math
PROFILE='240_B230F_556_561'
PRECHECKS={'E1':'Inspect ECU grounds and access','E2':'Ignition off before connector removal','E3':'Inspect from connector side; avoid terminal damage','B1':'Inspect intake and oxygen sensor grounds','B2':'Inspect pump fuses','B3':'Inspect sensor connectors','B4':'Check connector identity','C1':'Inspect intake leaks','C2':'Inspect throttle contamination','C3':'Inspect basic throttle setting','C4':'Inspect throttle switch','C5':'Inspect cable and pulley','C6':'Inspect linkage clearance','D1':'External pressure gauge setup','D2':'External pump operation test','D3':'External pressure test','D4':'External regulator response test','D5':'Restore pump circuit','D6':'Remove gauge and restore lines','F1':'Individual injector inspection'}
# A3 printed p27; preserve older definitions, not 935 DTC meanings.
ROUTES={'111':[], '112':['E24'],'113':['E17','D1','D2','D3','D4','D5','F1'],'121':['E10','E27'],'123':['E14'],'131':['E6','E8'],'132':['B1','E4','E5'],'133':['C4','E9'],'212':['E12','E25','E26','E27'],'213':['C4','E9'],'221':['C1','D1','D2','D3','D4','D5'],'223':['E20'],'231':['C1','D1','D2','D3','D4','D5'],'232':['C1','D1','D2','D3','D4','D5'],'233':['C1','E20'],'311':['E21'],'312':['E19'],'322':['E27']}
INPUT_ROUTES={'333':['C4','E9'],'332':['C4','E9'],'331':['E8'],'114':['E16'],'134':['E15'],'124':['E22']}
ACTIVE={'D1','D2','D3','D4','D5','D6','E2','E3','E11','E12','E13','E23','E24','E25','E26','E27','E28','F1'}
FLASH_TIMING_FIELDS = {
    'pulse_min_us', 'pulse_max_us', 'intra_min_us', 'intra_max_us', 'group_min_us', 'group_max_us',
}


def workflow(code,mode=1,observations=None):
    if type(mode) is not int or mode not in (1,2): raise ValueError('unsupported mode')
    obs={} if observations is None else observations
    if not isinstance(obs,dict) or any(v not in ('PASS','FAIL','UNKNOWN') for v in obs.values()): raise ValueError('invalid observations')
    routes=ROUTES if mode==1 else INPUT_ROUTES
    if code not in routes: return {'status':'UNKNOWN_CODE','steps':[]}
    steps=list(dict.fromkeys(['B1','B2','B3','B4']+routes[code])) if routes[code] else []
    return {'status':'REFERENCE_ONLY','target_applicability':'UNVERIFIED','steps':[{'id':s,'description':PRECHECKS[s] if s in PRECHECKS else CHECKS[s][2],'observation':obs.get(s,'UNKNOWN'),'external_procedure':s in ACTIVE} for s in steps],'next_check':next((s for s in steps if obs.get(s)!='PASS'),None),'cause_confirmed':False,'vehicle_control_allowed':False}
def decode_flash_code(edges, *, pulse_min_us, pulse_max_us, intra_min_us, intra_max_us,
                      group_min_us, group_max_us, continuity=False, complete=False,
                      interval_uncertainty_us=0):
    """Extract three flash digits without applying a module's code table."""
    bounds = (pulse_min_us, pulse_max_us, intra_min_us, intra_max_us, group_min_us, group_max_us)
    if (continuity is not True or complete is not True
            or any(type(bound) is not int or bound <= 0 for bound in bounds)
            or not (pulse_min_us <= pulse_max_us
                    and intra_min_us <= intra_max_us < group_min_us <= group_max_us)
            or type(interval_uncertainty_us) is not int or interval_uncertainty_us < 0):
        return None
    if not isinstance(edges, list) or not 6 <= len(edges) <= 54 or len(edges) % 2:
        return None

    def within(interval, lower, upper):
        return lower + interval_uncertainty_us <= interval <= upper - interval_uncertainty_us

    groups = [0]
    previous = None
    for index, edge in enumerate(edges):
        if not isinstance(edge, (list, tuple)) or len(edge) != 2:
            return None
        timestamp, active = edge
        if (type(timestamp) is not int or timestamp < 0
                or type(active) is not int or active != 1 - index % 2):
            return None
        if previous is not None:
            interval = timestamp - previous
            if index % 2:
                if not within(interval, pulse_min_us, pulse_max_us):
                    return None
                groups[-1] += 1
            elif within(interval, group_min_us, group_max_us):
                groups.append(0)
            elif not within(interval, intra_min_us, intra_max_us):
                return None
        previous = timestamp
    if len(groups) != 3 or any(not 1 <= group <= 9 for group in groups):
        return None

    return ''.join(map(str, groups))


def decode_edges(edges, *, mode=1, **timing):
    """Decode one segmented response using the historical A2 reference."""
    code = decode_flash_code(edges, **timing)
    if code is None:
        return {'status': 'INCONCLUSIVE', 'code': None}
    details = reference(code, mode)
    return {
        'status': 'DECODED_REFERENCE' if details['description'] is not None else 'DECODED_UNMAPPED',
        'code': code,
        'reference': details,
        'timing_verified_on_vehicle': False,
    }
def virtual_model(*,rpm,temp_c,cranking=False,idle=False,full_load=False,accelerating=False,decelerating=False,amm_ok=True,rpm_signal=True,knock_enrichment=False,ac=False,gear_load=False):
    """Qualitative synthetic expectations; no invented fuel map or learned trim."""
    flags=(cranking,idle,full_load,accelerating,decelerating,amm_ok,rpm_signal,knock_enrichment,ac,gear_load)
    if any(type(x) is not bool for x in flags) or any(type(x) not in (int,float) or not math.isfinite(x) for x in (rpm,temp_c)) or rpm<0 or idle and full_load: raise ValueError('invalid state')
    cut=not rpm_signal or (rpm==0 and not cranking)
    # p10 gives overlapping cutoff/resume ranges: no deterministic hysteresis assumed.
    decel_candidate=decelerating and rpm>1800 and not cranking
    return {'synthetic_only':True,'target_applicability':'UNVERIFIED','injections_per_rev':0 if cut else None if decel_candidate else 2 if cranking else 1,'fuel_cut_candidate':decel_candidate,'rpm_signal_lost':not rpm_signal,'limp_home_candidate':not amm_ok,'enrichment_reasons':[k for k,v in [('warmup',temp_c<60),('acceleration',accelerating),('full_load',full_load),('knock',knock_enrichment)] if v],'idle_compensation_inputs':{'idle':idle,'ac':ac,'gear_load':gear_load},'adaptive_trim':None,'actual_pulse_width':None}
def fault_scenario(kind):
    scenarios={'rpm_loss':{'rpm_signal':False},'amm_loss':{'amm_ok':False},'ac_load':{'ac':True,'idle':True},'gear_load':{'gear_load':True,'idle':True},'knock':{'knock_enrichment':True},'decel':{'decelerating':True,'rpm':2200},'cold_start':{'cranking':True,'rpm':200,'temp_c':-10}}
    if kind not in scenarios: raise ValueError('unknown scenario')
    state={'rpm':775,'temp_c':80};state.update(scenarios[kind]);return virtual_model(**state)
def analyze_extended(data):
    return {'workflows':[workflow(**x) for x in data.get('manual_workflows',[])],'edge_decodes':[decode_edges(**x) for x in data.get('manual_edge_decodes',[])],'models':[virtual_model(**x) for x in data.get('manual_models',[])],'scenarios':[fault_scenario(x) for x in data.get('manual_scenarios',[])]}
