"""Offline reference discriminator; NOT a calibrated vehicle diagnostic.
Inputs are externally validated symbolic observations, not ADC thresholds.
Never use this module to operate a starter, change gear or defeat an interlock.
Evidence: TP3904202 pp22,34,42,68,132; Volvo 940 1993 B230FD JE3-6;
TP32134 pp149-150 (older comparison); exact 935 hardware unverified.
"""
from dataclasses import dataclass

PN = frozenset(('P', 'N'))
DRIVE = frozenset(('R', 'D', '1', '2', '3'))
RUNTIME_ENABLED = False
VEHICLE_CONNECTION_APPROVED = False

@dataclass(frozen=True)
class Observation:
    key: str = 'UNKNOWN'          # RUN / START / OFF / UNKNOWN
    gear: str = 'UNKNOWN'         # independent of pin30; 3 only if fitted
    lh30: str = 'UNKNOWN'         # LOW / HIGH / AMBIGUOUS / UNKNOWN
    run_supply: str = 'UNKNOWN'   # all relevant qualified RUN supplies
    throttle: str = 'UNKNOWN'     # IDLE / NON_IDLE / UNKNOWN
    rpm: str = 'UNKNOWN'          # STABLE / FALLING / STOPPED / UNKNOWN
    source50: str = 'UNKNOWN'     # ACTIVE / INACTIVE / UNKNOWN: independently qualified key50 source, NOT raw LH30/C166:6 voltage
    starter50: str = 'UNKNOWN'    # qualified downstream solenoid signal
    cranking: str = 'UNKNOWN'     # YES / NO / UNKNOWN; independent observation
    qualified: bool = False       # symbolic fixture qualification, not safety approval


def classify_reference(o: Observation) -> str:
    """Return a bounded hypothesis, never a confirmed cause or live command."""
    if not o.qualified:
        return 'INSUFFICIENT_QUALIFIED_DATA'
    if o.key == 'OFF':
        return 'KEY_OFF_NO_PNP_INFERENCE'
    if o.key not in ('RUN', 'START'):
        return 'UNKNOWN_KEY_STATE'
    if o.run_supply == 'DROP':
        return 'SUPPLY_DISTURBANCE_PRIORITY_CAUSE_UNRESOLVED'
    if o.key == 'START':
        if o.gear not in PN:
            return 'START_INHIBIT_EXPECTED_OR_GEAR_UNKNOWN'
        if o.source50 == 'INACTIVE':
            return 'UPSTREAM_START_REQUEST_MISSING'
        if o.source50 == 'ACTIVE' and o.starter50 == 'LOW' and o.cranking == 'NO':
            return 'START_PERMISSION_PATH_CANDIDATE'
        if o.source50 == 'ACTIVE' and o.starter50 == 'HIGH' and o.cranking == 'NO':
            return 'DOWNSTREAM_STARTER_PATH_CANDIDATE'
        if o.cranking == 'YES':
            return 'CRANKING_NO_PNP_INFERENCE'
        return 'START_EVIDENCE_INCOMPLETE'
    # In RUN, LH30 HIGH may be a normal drive indication, not a crank request.
    if o.run_supply != 'STABLE':
        return 'RUN_SUPPLY_NOT_QUALIFIED'
    if o.source50 != 'INACTIVE' or o.starter50 != 'LOW' or o.cranking != 'NO':
        return 'RUN_START_CIRCUIT_STATE_UNRESOLVED'
    if o.gear not in PN | DRIVE or o.lh30 not in ('LOW', 'HIGH'):
        return 'PNP_STATE_UNRESOLVED'
    if o.gear in DRIVE and o.lh30 == 'LOW':
        if o.throttle == 'IDLE' and o.rpm in ('FALLING', 'STOPPED'):
            return 'FALSE_PN_IDLE_LOAD_COMPENSATION_CANDIDATE'
        return 'FALSE_PN_SIGNAL_CAUSE_UNRESOLVED'
    if o.gear in PN and o.lh30 == 'HIGH':
        return 'FALSE_DRIVE_SIGNAL_OPEN_PATH_CANDIDATE'
    if o.rpm in ('FALLING', 'STOPPED'):
        return 'PNP_CONSISTENT_OTHER_CAUSES_OR_UNCAPTURED_TRANSIENT'
    return 'PNP_CONSISTENT_AT_OBSERVED_SAMPLE'


def self_test() -> int:
    from dataclasses import replace
    base = Observation(key='RUN', gear='D', lh30='HIGH', run_supply='STABLE',
                       throttle='IDLE', rpm='STABLE', source50='INACTIVE',
                       starter50='LOW', cranking='NO', qualified=True)
    cases = [
        ({}, 'PNP_CONSISTENT_AT_OBSERVED_SAMPLE'),
        ({'gear':'R'}, 'PNP_CONSISTENT_AT_OBSERVED_SAMPLE'),
        ({'gear':'P','lh30':'LOW'}, 'PNP_CONSISTENT_AT_OBSERVED_SAMPLE'),
        ({'gear':'N','lh30':'HIGH'}, 'FALSE_DRIVE_SIGNAL_OPEN_PATH_CANDIDATE'),
        ({'lh30':'LOW','rpm':'FALLING'}, 'FALSE_PN_IDLE_LOAD_COMPENSATION_CANDIDATE'),
        ({'lh30':'LOW','rpm':'STOPPED'}, 'FALSE_PN_IDLE_LOAD_COMPENSATION_CANDIDATE'),
        ({'lh30':'LOW','rpm':'FALLING','throttle':'NON_IDLE'}, 'FALSE_PN_SIGNAL_CAUSE_UNRESOLVED'),
        ({'rpm':'STOPPED'}, 'PNP_CONSISTENT_OTHER_CAUSES_OR_UNCAPTURED_TRANSIENT'),
        ({'run_supply':'DROP','lh30':'LOW','rpm':'STOPPED'}, 'SUPPLY_DISTURBANCE_PRIORITY_CAUSE_UNRESOLVED'),
        ({'run_supply':'UNKNOWN'}, 'RUN_SUPPLY_NOT_QUALIFIED'),
        ({'gear':'UNKNOWN'}, 'PNP_STATE_UNRESOLVED'),
        ({'lh30':'AMBIGUOUS'}, 'PNP_STATE_UNRESOLVED'),
        ({'starter50':'HIGH'}, 'RUN_START_CIRCUIT_STATE_UNRESOLVED'),
        ({'key':'START','gear':'P','source50':'ACTIVE','starter50':'LOW'}, 'START_PERMISSION_PATH_CANDIDATE'),
        ({'key':'START','gear':'N','source50':'ACTIVE','starter50':'HIGH'}, 'DOWNSTREAM_STARTER_PATH_CANDIDATE'),
        ({'key':'START','gear':'P','source50':'INACTIVE'}, 'UPSTREAM_START_REQUEST_MISSING'),
        ({'key':'START','gear':'P','source50':'ACTIVE','starter50':'HIGH','cranking':'YES'}, 'CRANKING_NO_PNP_INFERENCE'),
        ({'key':'START','gear':'D','source50':'ACTIVE'}, 'START_INHIBIT_EXPECTED_OR_GEAR_UNKNOWN'),
        ({'key':'START','gear':'P','source50':'UNKNOWN','lh30':'HIGH'}, 'START_EVIDENCE_INCOMPLETE'),
        ({'source50':'UNKNOWN'}, 'RUN_START_CIRCUIT_STATE_UNRESOLVED'),
        ({'key':'OFF'}, 'KEY_OFF_NO_PNP_INFERENCE'),
        ({'qualified':False}, 'INSUFFICIENT_QUALIFIED_DATA'),
    ]
    for delta, expected in cases:
        actual = classify_reference(replace(base, **delta))
        assert actual == expected, (delta, actual, expected)
    assert not RUNTIME_ENABLED and not VEHICLE_CONNECTION_APPROVED
    return len(cases)

if __name__ == '__main__':
    print(f'{self_test()} synthetic symbolic cases passed; no hardware/ECU simulation or vehicle approval')
