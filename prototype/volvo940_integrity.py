"""Conservative preflight for v0.5; no vehicle I/O or factory thresholds."""
from collections.abc import Mapping
from dataclasses import dataclass

@dataclass(frozen=True)
class Integrity:
    reasons: tuple
    @property
    def rpm_allowed(self):
        return not self.reasons

def inspect_crank(samples, meta=None, load_quality=None):
    reasons = []
    previous = None
    for s in samples:
        t = s.timestamp_us
        if s.valid is not True or type(t) is not int or t < 0:
            reasons.append('INVALID_CRANK_SAMPLE')
            continue
        if previous is not None and t <= previous:
            reasons.append('DUPLICATE_CRANK_TIMESTAMP' if t == previous else 'REVERSED_CRANK_TIMESTAMP')
        previous = t
    for obj, fields in ((meta, {'status_last': ('dropped_crank_edges','dropped_samples','tx_overruns'), 'stream': ('crc_errors','frames_lost','bad_payloads','other_errors'), 'time_regressions': ('large_count',)}),):
        if obj is None:
            continue
        if not isinstance(obj, Mapping):
            reasons.append('INVALID_METADATA'); continue
        for section, keys in fields.items():
            block = obj.get(section)
            if block is None:
                continue
            if not isinstance(block, Mapping):
                reasons.append('INVALID_METADATA:'+section); continue
            for key in keys:
                value = block.get(key, 0)
                if type(value) is not int or value < 0:
                    reasons.append('INVALID_COUNTER:'+key)
                elif value:
                    reasons.append('LOSS_OR_ERROR:'+key)
        if obj.get('restarts'):
            reasons.append('SESSION_RESTART')
    if load_quality is not None:
        if not isinstance(load_quality, Mapping):
            reasons.append('INVALID_LOAD_QUALITY')
        else:
            count = load_quality.get('rejected_row_count', 0)
            if type(count) is not int or count != 0:
                reasons.append('CSV_REJECTIONS_OR_INVALID_COUNT')
            order = load_quality.get('out_of_order_rows', {})
            if not isinstance(order, Mapping) or order.get('CRANK_EDGE', 0) != 0:
                reasons.append('CSV_CRANK_ORDER_UNCERTAIN')
    return Integrity(tuple(dict.fromkeys(reasons)))

def gate_crank(crank, integrity):
    """Call before idle/reference analysis. Preserve raw observations separately."""
    result = dict(crank)
    reasons = list(integrity.reasons)
    if result.get('capture_gap_count', 0):
        reasons.append('CAPTURE_GAP')
    gap = result.get('gap_analysis') or {}
    if gap.get('gap_pattern_consistent') is False:
        reasons.append('INCONSISTENT_GAP_PATTERN')
    result['integrity_reasons'] = reasons
    if reasons:
        result['estimated_rpm'] = None
        result['rpm_status'] = 'DISABLED_INTEGRITY'
        result['rpm_series'] = []
        result['rolling_windows'] = [dict(w, estimated_rpm=None) for w in result.get('rolling_windows', [])]
        if gap:
            result['gap_analysis'] = dict(gap, gap_cycle_rpm_candidate=None)
        for key in tuple(result):
            if key.startswith('rolling_rpm') or key in ('rpm_min','rpm_max','gap_cycle_rpm_candidate'):
                result[key] = None
    return result
