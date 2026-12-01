"""Read-only reverse engineering references; never a vehicle calibration."""
import math
SOURCE='https://github.com/redblockpowered/lh-jetronic'
PINS={1:'RPM',2:'TPS_IDLE',3:'TPS_WOT',12:'OBD_A2',14:'AC_CLUTCH',15:'AC_REQUEST',20:'PUMP_RELAY',28:'KNOCK_RELATED',30:'PN',33:'IAC_PWM'}
def num(x):return type(x) in (int,float) and math.isfinite(x)
def ref(**kw):return dict(status='REFERENCE_ONLY',source_ecu='0280000937',target_ecu='0280000935',target_applicability='UNVERIFIED',source=SOURCE+'/blob/main/hardware/lh2.4_hybrid.txt',**kw)
def pin_reference(pin, levels=None):
    if type(pin) is not int or pin not in PINS:return ref(observation=None)
    if levels is not None and (not isinstance(levels,(list,tuple)) or len(levels)!=2 or not all(num(v) for v in levels)):
        raise ValueError('pin levels must contain two finite voltages')
    return ref(pin=pin,signal=PINS[pin],observed_levels_v=list(levels) if levels is not None else None,
               levels_caller_supplied=levels is not None,electrical_limit_verified=False)
def lambda_model(samples,max_gap_us):
    if type(max_gap_us) is not int or max_gap_us<=0:raise ValueError('gap')
    states=[None,None];out=[];last=None
    for t,v in samples:
        if type(t) is not int or t<0 or last is not None and t<=last:raise ValueError('timestamp')
        if last is not None and t-last>max_gap_us:states=[None,None]
        if not num(v) or not 0<=v<=1:states=[None,None]
        else:
            for i,(lo,hi) in enumerate(((.50,.60),(.59,.68))):
                if v<lo:states[i]=False
                elif v>hi:states[i]=True
        out.append(dict(timestamp_us=t,rich_candidates=states.copy()));last=t
    return ref(samples=out,afr=None)
def pump_timing(rpm_first_us=None,pump_on_us=None,rpm_last_us=None,pump_off_us=None):
    def delta(a,b):return b-a if type(a) is int and type(b) is int and 0<=a<=b else None
    return ref(on_delay_us=delta(rpm_first_us,pump_on_us),off_delay_us=delta(rpm_last_us,pump_off_us),reference_on_us=100,reference_off_us=1000000,reference_prime_us=1000000,reference_rpm_ok_off_us=770000,cause_confirmed=False)
def analyze(data):
    pin_levels = data.get('reverse_pin_levels', {})
    if not isinstance(pin_levels, dict):
        raise ValueError('reverse_pin_levels must be an object')
    return {'pins':[pin_reference(x, pin_levels.get(str(x))) for x in data.get('reverse_pins',[])],
            'lambda':[lambda_model(**x) for x in data.get('reverse_lambda',[])],
            'pump':[pump_timing(**x) for x in data.get('reverse_pump',[])],
            'xdf_candidates':{},'xdf_status':'REFERENCE_NOT_PROVIDED','vehicle_connection_allowed':False}
