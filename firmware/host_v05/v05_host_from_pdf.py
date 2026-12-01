#!/usr/bin/env python3
"""
Volvo 940 Owner Diagnostic Engine v0.5
Target profile: 1994 Volvo 940 GL / B230FB / LH2.4 / EZ116K / AW
Read-only diagnostics. No ECU tuning, ROM modification, or vehicle control.
CSV columns:
timestamp_us,channel_id,voltage,state,signal_valid
For crank:
- Each CRANK_EDGE row represents one detected crank sensor edge (one edge type per tooth).
- timestamp_us must be the edge timestamp.
- RPM is disabled unless --pulses-per-rev AND --trigger-pattern-verified are supplied.
- --pulses-per-rev is the NOMINAL number of tooth positions per revolution, missing teeth
  included (a 60-2 wheel is 60), because RPM = 60e6 / (normal interval x positions).
- A declaration that contradicts a consistent long-gap structure in the data blocks RPM.
If the CSV was written by volvo940_protocol.py, timestamps are already unwrapped.
For raw CSV with 32-bit timestamps in acquisition order, use --unwrap-32bit.
"""
from __future__ import annotations
import argparse
import bisect
import csv
import json
import math
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path
from typing import Optional
VERSION = "0.5"
U32 = 1 << 32
ANALOG_CHANNELS = ("AMM", "ECT_LH", "ECT_EZK", "O2")
DIGITAL_CHANNELS = ("IDLE_LH", "IDLE_EZK", "LOAD_LH", "LOAD_EZK")
EXPECTED_CHANNELS = ANALOG_CHANNELS + DIGITAL_CHANNELS + ("CRANK_EDGE",)
ANALOG_MIN_V = -0.05
ANALOG_MAX_V = 5.25
ECT_MISMATCH_V = None   # observation only until the LH/EZK ECT wiring relationship is verified
CAPTURE_GAP_RATIO = 20.0
DIGITAL_HOLD_TOLERANCE_US = 1_500_000
O2_FLAT_SPAN_V = 0.05
O2_FLAT_MIN_SECONDS = 30.0
GAP_RPM_DISAGREE_PCT = 5.0
RPM_STEADY_SPREAD_PCT = 10.0
LOCAL_RADIUS = 4
TICK_QUANTIZATION_WARN_PCT = 2.0
SUPPLY_LOW_MV = 11000
O2_SWITCH_V = 0.45
OBSERVATION_STALE_US = 5_000_000   # provisional: a channel silent this long before the log end is STALE
# Every threshold below is a provisional software default, not a verified vehicle value.
THRESHOLDS = {
    "analog_input_min_v": {"value": ANALOG_MIN_V, "basis": "electrical input window of the logger, not a sensor normal range"},
    "analog_input_max_v": {"value": ANALOG_MAX_V, "basis": "electrical input window of the logger, not a sensor normal range"},
    "ect_mismatch_v": {"value": ECT_MISMATCH_V, "basis": "disabled: observation only"},
    "o2_flat_span_v": {"value": O2_FLAT_SPAN_V, "basis": "provisional"},
    "o2_flat_min_seconds": {"value": O2_FLAT_MIN_SECONDS, "basis": "provisional"},
    "o2_switch_v": {"value": O2_SWITCH_V, "basis": "common narrowband midpoint, not vehicle specific"},
    "crank_variation_p95_pct": {"value": 12.0, "basis": "provisional"},
    "crank_capture_gap_ratio": {"value": CAPTURE_GAP_RATIO, "basis": "provisional"},
    "gap_rpm_disagree_pct": {"value": GAP_RPM_DISAGREE_PCT, "basis": "provisional"},
    "timer_quantization_warn_pct": {"value": TICK_QUANTIZATION_WARN_PCT, "basis": "provisional"},
    "supply_low_mv": {"value": SUPPLY_LOW_MV, "basis": "provisional"},
    "observation_stale_s": {"value": OBSERVATION_STALE_US / 1_000_000, "basis": "provisional"},
}
for _t in THRESHOLDS.values():
    _t["status"] = "UNVERIFIED_DEFAULT"
class FindingState(str, Enum):
    CONFIRMED = "CONFIRMED"            # reserved for conclusions backed by independent signals; unused so far
    SUSPECTED = "SUSPECTED"
    INCONCLUSIVE = "INCONCLUSIVE"      # insufficient or conflicting data, or nothing found by this test alone
    NOT_OBSERVABLE = "NOT_OBSERVABLE"  # current inputs cannot measure it
    NOT_TESTED = "NOT_TESTED"          # test not performed (for example no calibrated baseline)
class DataQuality(str, Enum):
    VALID = "VALID"
    PARTIAL = "PARTIAL"            # usable, but something was lost, rejected or inconsistent
    INSUFFICIENT = "INSUFFICIENT"  # too few valid samples to analyse
    INVALID = "INVALID"            # nothing usable
class EvidenceLevel(str, Enum):
    LOW = "LOW"        # single signal
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"      # reserved: needs independent corroborating signals, none implemented yet
@dataclass
class Sample:
    timestamp_us: int
    channel: str
    voltage: Optional[float]
    state: Optional[int]
    valid: bool
@dataclass
class Finding:
    severity: str
    code: str
    title: str
    detail: str
    recommendation: str
def number(value) -> Optional[float]:
    try:
        if value is None or str(value).strip() == "":
            return None
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, TypeError):
        return None
def integer_state(value) -> Optional[int]:
    try:
        if value is None or str(value).strip() == "":
            return None
        parsed = int(value)
        return parsed if parsed in (0, 1) else None
    except (ValueError, TypeError):
        return None
def parse_signal_valid(value: object) -> bool:
    text = str(value if value is not None else "1").strip().lower()
    if text in {"1", "true", "yes", "valid"}:
        return True
    if text in {"0", "false", "no", "invalid"}:
        return False
    raise ValueError(f"invalid signal_valid value: {value!r}")
def validate_sample_row(row: dict, line_no: int) -> Sample:
    try:
        timestamp = int(row["timestamp_us"])
        if timestamp < 0:
            raise ValueError("negative timestamp")
        channel = row["channel_id"].strip().upper()
        if not channel:
            raise ValueError("empty channel_id")
        valid = parse_signal_valid(row.get("signal_valid", "1"))
        voltage_text = str(row.get("voltage") or "").strip()
        voltage = number(voltage_text)
        if voltage_text and voltage is None:
            raise ValueError("invalid voltage")
        state_text = str(row.get("state") or "").strip()
        state = integer_state(state_text)
        if state_text and state is None:
            raise ValueError("state must be 0 or 1")
        if channel in DIGITAL_CHANNELS and state is None and valid:
            raise ValueError("valid digital sample has no state")
        if channel in ANALOG_CHANNELS and voltage is None and valid:
            raise ValueError("valid analog sample has no voltage")
        return Sample(timestamp_us=timestamp, channel=channel,
                      voltage=voltage, state=state, valid=valid)
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        raise ValueError(f"Invalid CSV sample at line {line_no}: {exc}") from exc
def load_csv_ex(path: Path, unwrap_32bit: bool = False,
                lenient: bool = False) -> tuple[dict[str, list[Sample]], dict]:
    """Load and validate a CSV. Returns (channels, quality) with file-order anomalies.
    Strict by default: a malformed row raises. With lenient=True malformed rows are skipped but
    recorded (line, channel, reason) so the report marks the data PARTIAL instead of hiding them.
    """
    channels: dict[str, list[Sample]] = defaultdict(list)
    last_raw: Optional[int] = None
    last_unwrapped = 0
    last_ts: dict[str, int] = {}
    out_of_order: dict[str, int] = defaultdict(int)
    rejected: list = []
    rejected_count = 0
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {"timestamp_us", "channel_id"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV columns missing: {sorted(missing)}")
        for line_no, row in enumerate(reader, start=2):
            try:
                sample = validate_sample_row(row, line_no)
            except ValueError as exc:
                if not lenient:
                    raise
                rejected_count += 1
                if len(rejected) < 20:
                    rejected.append({"line": line_no,
                                     "channel": str(row.get("channel_id") or "").strip().upper(),
                                     "reason": str(exc)})
                continue
            timestamp = sample.timestamp_us
            if unwrap_32bit:
                if not 0 <= timestamp < U32:
                    raise ValueError(f"32-bit timestamp out of range at CSV line {line_no}")
                if last_raw is None:
                    last_unwrapped = timestamp
                else:
                    delta = (timestamp - last_raw) & 0xFFFFFFFF
                    if delta >= U32 >> 1:
                        delta -= U32
                    last_unwrapped += delta
                last_raw = timestamp
                sample.timestamp_us = last_unwrapped
            previous = last_ts.get(sample.channel)
            if previous is not None and sample.timestamp_us < previous:
                out_of_order[sample.channel] += 1
            last_ts[sample.channel] = sample.timestamp_us
            channels[sample.channel].append(sample)
    for samples in channels.values():
        samples.sort(key=lambda sample: sample.timestamp_us)
    return dict(channels), {
        "out_of_order_rows": dict(out_of_order),
        "rejected_row_count": rejected_count,
        "rejected_rows": rejected,
    }
def load_csv(path: Path, unwrap_32bit: bool = False) -> dict[str, list[Sample]]:
    return load_csv_ex(path, unwrap_32bit)[0]
def duplicate_timestamp_count(samples: list[Sample]) -> int:
    seen: set[int] = set()
    duplicates = 0
    for s in samples:
        if s.timestamp_us in seen:
            duplicates += 1
        seen.add(s.timestamp_us)
    return duplicates
def quantile(values: list[float], q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return (
        ordered[lower] * (upper - position)
        + ordered[upper] * (position - lower)
    )
def local_median(values: list[float], index: int, radius: int = LOCAL_RADIUS) -> float:
    """Median of the neighbours around index (index itself excluded)."""
    lo = max(0, index - radius)
    hi = min(len(values), index + radius + 1)
    neighbours = values[lo:index] + values[index + 1:hi]
    return statistics.median(neighbours) if neighbours else values[index]
def channel_summary(samples: list[Sample]) -> dict:
    valid = [s for s in samples if s.valid]
    volts = [s.voltage for s in valid if s.voltage is not None]
    states = [s.state for s in valid if s.state is not None]
    result = {
        "sample_count": len(samples),
        "valid_count": len(valid),
        "invalid_count": len(samples) - len(valid),
        "duplicate_timestamp_count": duplicate_timestamp_count(samples),
        "voltage_min": min(volts) if volts else None,
        "voltage_max": max(volts) if volts else None,
        "voltage_mean": statistics.mean(volts) if volts else None,
        "state_0_count": states.count(0),
        "state_1_count": states.count(1),
        "first_timestamp_us": samples[0].timestamp_us if samples else None,
        "last_timestamp_us": samples[-1].timestamp_us if samples else None,
    }
    if len(volts) >= 2:
        result["voltage_first"] = volts[0]
        result["voltage_last"] = volts[-1]
        result["voltage_change"] = volts[-1] - volts[0]
    else:
        result["voltage_first"] = None
        result["voltage_last"] = None
        result["voltage_change"] = None
    return result
def crank_analysis(
    samples: list[Sample],
    pulses_per_rev: Optional[float],
    long_gap_ratio: float = 1.5,
    window_size: int = 12,
    trigger_pattern_verified: bool = False,
) -> tuple[dict, list[Finding]]:
    findings: list[Finding] = []
    if pulses_per_rev is not None and (not math.isfinite(pulses_per_rev) or pulses_per_rev <= 0):
        raise ValueError("pulses_per_rev must be a finite positive number")
    valid = [s for s in samples if s.valid]
    timestamps = [s.timestamp_us for s in valid]
    if len(timestamps) < 12:
        return (
            {
                "status": "INSUFFICIENT_DATA",
                "edge_count": len(timestamps),
                "estimated_rpm": None,
                "rpm_status": "DISABLED_INSUFFICIENT_DATA",
            },
            findings + [Finding(
                "INFO",
                "CRANK_INSUFFICIENT",
                "크랭크 입력 데이터 부족",
                "회전 간격 분석을 위한 유효 에지 수가 부족합니다.",
                "크랭크 센서 입력과 데이터 수집 상태를 확인하십시오.",
            )],
        )
    # Keep positive intervals only, remembering the end time of each interval.
    intervals: list[float] = []
    interval_end_us: list[int] = []
    for a, b in zip(timestamps, timestamps[1:]):
        if b - a > 0:
            intervals.append(float(b - a))
            interval_end_us.append(b)
    # Very long silences are not part of the trigger pattern: engine stop, wiring loss, input
    # saturation, missed edges and link loss all look the same here, so they are only reported.
    capture_gap_values: list[float] = []
    if intervals:
        overall_median = statistics.median(intervals)
        keep = [i for i, x in enumerate(intervals) if x <= overall_median * CAPTURE_GAP_RATIO]
        capture_gap_values = [x for x in intervals if x > overall_median * CAPTURE_GAP_RATIO]
        intervals = [intervals[i] for i in keep]
        interval_end_us = [interval_end_us[i] for i in keep]
    if capture_gap_values:
        findings.append(Finding(
            "INFO",
            "CRANK_SIGNAL_GAP",
            "크랭크 신호 공백 구간",
            f"일반 간격의 {CAPTURE_GAP_RATIO:g}배를 넘는 공백이 {len(capture_gap_values)}개 "
            f"(최대 {max(capture_gap_values) / 1000:.0f}ms) 있습니다. 엔진 정지, 센서나 배선 단선, "
            "입력 포화, MCU 에지 누락, 전송 유실을 이 데이터만으로는 구분할 수 없습니다.",
            "펌웨어 STATUS의 유실 카운터, 링크 통계, 기록 당시 엔진 상태를 함께 대조하십시오.",
        ))
    if len(intervals) < 10:
        return (
            {"status": "INVALID_TIMESTAMPS", "estimated_rpm": None,
             "rpm_status": "DISABLED_INVALID_TIMESTAMPS"},
            findings + [Finding(
                "WARNING",
                "CRANK_TIMESTAMP_INVALID",
                "크랭크 타임스탬프 오류",
                "유효한 양수 회전 간격이 충분하지 않습니다.",
                "타임스탬프 단위, 오버플로 처리 및 에지 검출 코드를 점검하십시오.",
            )],
        )
    # Classify against the local neighbourhood so acceleration does not look like a gap.
    local = [local_median(intervals, i) for i in range(len(intervals))]
    is_long = [x > lm * long_gap_ratio for x, lm in zip(intervals, local)]
    normal = [x for x, flag in zip(intervals, is_long) if not flag]
    normal_local = [lm for lm, flag in zip(local, is_long) if not flag]
    normal_end = [e for e, flag in zip(interval_end_us, is_long) if not flag]
    long_gap_idx = [i for i, flag in enumerate(is_long) if flag]
    long_gaps = [intervals[i] for i in long_gap_idx]
    if len(normal) < 8:
        return (
            {"status": "UNSTABLE_PATTERN", "estimated_rpm": None,
             "rpm_status": "DISABLED_UNSTABLE_PATTERN"},
            findings + [Finding(
                "WARNING",
                "CRANK_PATTERN_UNSTABLE",
                "크랭크 펄스 패턴 불안정",
                "일반 간격과 긴 간격을 안정적으로 구분할 수 없습니다.",
                "센서 파형, 노이즈, 트리거 휠 및 에지 검출을 확인하십시오.",
            )],
        )
    normal_median = statistics.median(normal)
    deviations = [abs(x - lm) / lm * 100 for x, lm in zip(normal, normal_local)]
    p95 = quantile(deviations, 0.95)
    # RPM stays locked until the user confirms that the effective detected-edge count per
    # revolution has been verified for this exact trigger pattern.
    rpm_enabled = pulses_per_rev is not None and trigger_pattern_verified
    pattern_mismatch = False
    rpm = None
    if rpm_enabled:
        rpm = 60_000_000 / (normal_median * pulses_per_rev)
    elif pulses_per_rev is not None:
        findings.append(Finding(
            "WARNING",
            "CRANK_PATTERN_NOT_VERIFIED",
            "크랭크 트리거 패턴 미검증",
            "펄스 수가 입력됐지만 실제 차량의 트리거 패턴이 확인되지 않아 회전수를 계산하지 않았습니다.",
            "실제 파형으로 회전당 공칭 치 위치 수(결손 치 포함)를 확인한 뒤 "
            "--trigger-pattern-verified를 지정하십시오.",
        ))
    # Window means show whether the run is steady; the RPM cross-check needs a steady run.
    window_means = []
    for start in range(0, len(normal) - window_size + 1, window_size):
        window_means.append((start, statistics.mean(normal[start:start + window_size])))
    spread_pct = None
    if len(window_means) >= 2:
        means = [m for _, m in window_means]
        spread_pct = (max(means) - min(means)) / statistics.median(means) * 100
    steady = spread_pct is None or spread_pct <= RPM_STEADY_SPREAD_PCT
    # Long-gap structure: cycle = distance between consecutive long gaps.
    gap_info: dict = {
        "long_gap_ratio_median": None,
        "edges_between_long_gaps": None,
        "inferred_nominal_pulses": None,
        "gap_cycle_period_us": None,
        "gap_cycle_rpm_candidate": None,
        "gap_pattern_consistent": None,
    }
    if len(long_gap_idx) >= 2:
        ratios = [intervals[i] / local[i] for i in long_gap_idx]
        ratio_median = statistics.median(ratios)
        cycle_normal_counts = [
            long_gap_idx[k + 1] - long_gap_idx[k] - 1
            for k in range(len(long_gap_idx) - 1)
        ]
        cycle_periods = [
            float(interval_end_us[long_gap_idx[k + 1]] - interval_end_us[long_gap_idx[k]])
            for k in range(len(long_gap_idx) - 1)
        ]
        typical_count = statistics.median(cycle_normal_counts)
        consistent = all(c == cycle_normal_counts[0] for c in cycle_normal_counts)
        nominal = int(typical_count + round(ratio_median))
        period = statistics.median(cycle_periods)
        gap_info.update({
            "long_gap_ratio_median": ratio_median,
            "edges_between_long_gaps": typical_count,
            "inferred_nominal_pulses": nominal,
            "gap_cycle_period_us": period,
            "gap_cycle_rpm_candidate": 60_000_000 / period if period > 0 else None,
            "gap_pattern_consistent": consistent,
        })
        if not consistent:
            findings.append(Finding(
                "WARNING",
                "CRANK_GAP_PATTERN_INCONSISTENT",
                "긴 간격 주기 불일치",
                "긴 간격 사이의 일반 간격 수가 일정하지 않습니다. "
                "에지 누락, 노이즈 또는 급격한 회전수 변화일 수 있습니다.",
                "센서 파형과 에지 검출 임계값을 확인하고 정상 회전수 구간에서 다시 기록하십시오.",
            ))
        if rpm_enabled and consistent and nominal != int(round(pulses_per_rev)):
            # The user declared a pattern that the data contradicts: do not trust the declaration.
            rpm_enabled = False
            rpm = None
            pattern_mismatch = True
            findings.append(Finding(
                "WARNING",
                "CRANK_PATTERN_DECLARATION_MISMATCH",
                "선언한 트리거 패턴과 데이터 불일치",
                f"일정하게 반복되는 긴 간격 구조에서 추정한 공칭 치 위치 수는 {nominal}인데 "
                f"선언값은 {pulses_per_rev:g}입니다. 회전수를 계산하지 않았습니다.",
                "트리거 휠 사양, 에지 검출 방식, 결손 치 포함 여부를 다시 확인하십시오.",
            ))
        elif pulses_per_rev is not None and nominal != int(round(pulses_per_rev)):
            findings.append(Finding(
                "INFO",
                "CRANK_PULSE_COUNT_MISMATCH",
                "설정 펄스 수와 관측 패턴 불일치(참고)",
                f"긴 간격 구조로 추정한 공칭 펄스 수는 {nominal}, 설정값은 {pulses_per_rev:g}입니다. "
                "추정은 한 바퀴에 긴 간격이 한 번이라는 가정에 기반한 참고 정보이며 "
                "트리거 패턴 확정 근거가 아닙니다.",
                "트리거 휠 사양을 확인한 뒤 --pulses-per-rev 값을 검증하십시오.",
            ))
        cand = gap_info["gap_cycle_rpm_candidate"]
        if rpm is not None and cand and steady:
            diff_pct = abs(cand - rpm) / rpm * 100
            gap_info["gap_vs_pulse_rpm_diff_pct"] = diff_pct
            if diff_pct > GAP_RPM_DISAGREE_PCT:
                findings.append(Finding(
                    "WARNING",
                    "CRANK_RPM_CROSSCHECK_DISAGREE",
                    "회전수 교차검증 불일치",
                    f"펄스 간격 기반 {rpm:.0f}rpm과 긴 간격 주기 기반 {cand:.0f}rpm이 "
                    f"{diff_pct:.1f}% 차이납니다.",
                    "펄스 수 설정과 한 바퀴당 긴 간격 수 가정을 다시 확인하십시오.",
                ))
    # Time-stamped RPM series, one point per roughly one revolution of tooth positions, only when
    # RPM is enabled. Windows never span a capture gap (a removed silent interval).
    rpm_series: list = []
    if rpm_enabled:
        k = max(window_size, int(round(pulses_per_rev)))
        segment_start = 0
        for i in range(1, len(normal) + 1):
            at_break = i == len(normal) or (normal_end[i] - normal_end[i - 1]) > 10 * normal_median
            if not at_break:
                continue
            for w in range(segment_start, i - k + 1, k):
                mean_period = statistics.mean(normal[w:w + k])
                rpm_series.append((normal_end[w + k - 1], 60_000_000 / (mean_period * pulses_per_rev)))
            segment_start = i
    # Non-overlapping windows keep the report size bounded on long logs.
    rolling = []
    for start, mean_period in window_means:
        window = normal[start:start + window_size]
        rolling.append({
            "interval_index": start,
            "mean_period_us": mean_period,
            "estimated_rpm": (
                60_000_000 / (mean_period * pulses_per_rev) if rpm_enabled else None
            ),
            "variation_pct": (
                statistics.pstdev(window) / mean_period * 100 if mean_period else None
            ),
        })
    rpm_min = rpm_max = None
    if rpm_enabled and window_means:
        periods = [m for _, m in window_means]
        rpm_max = 60_000_000 / (min(periods) * pulses_per_rev)
        rpm_min = 60_000_000 / (max(periods) * pulses_per_rev)
    if p95 is not None and p95 >= 12.0:
        findings.append(Finding(
            "WARNING",
            "CRANK_INTERVAL_VARIATION",
            "크랭크 회전 간격 변동",
            (
                f"일반 간격의 편차 95백분위 값은 {p95:.2f}%입니다. "
                "이는 회전 불균일 징후이지 실린더별 실화 확정 결과가 아닙니다."
            ),
            "동일 시점의 AMM, ECT, O₂, 점화 및 아이들 상태를 함께 확인하십시오.",
        ))
    result = {
        "status": "OK",
        "edge_count": len(timestamps),
        "interval_count": len(intervals),
        "normal_interval_count": len(normal),
        "long_gap_count": len(long_gaps),
        "median_normal_interval_us": normal_median,
        "interval_deviation_p95_pct": p95,
        "interval_deviation_max_pct": max(deviations),
        "configured_pulses_per_rev": pulses_per_rev,
        "estimated_rpm": rpm,
        "rpm_series": rpm_series,
        "rpm_min": rpm_min,
        "rpm_max": rpm_max,
        "period_spread_pct": spread_pct,
        "steady_state": steady,
        "gap_analysis": gap_info,
        "rolling_windows": rolling,
        "trigger_pattern_verified": trigger_pattern_verified,
        "capture_gap_count": len(capture_gap_values),
        "capture_gap_max_us": max(capture_gap_values) if capture_gap_values else None,
        "rpm_status": (
            "ESTIMATED_WITH_VERIFIED_EDGE_COUNT" if rpm is not None
            else "DISABLED_PATTERN_MISMATCH" if pattern_mismatch
            else "DISABLED_VERIFICATION_REQUIRED" if pulses_per_rev is not None
            else "DISABLED_PATTERN_NOT_CONFIRMED"
        ),
    }
    return result, findings
def compare_digital_states(
    channels: dict[str, list[Sample]],
    left_name: str,
    right_name: str,
    tolerance_us: int = DIGITAL_HOLD_TOLERANCE_US,
) -> tuple[dict, list[Finding]]:
    """Compare each left sample with the most recent right state at or before it.
    Digital frames are state reports, so the last reported state is the one in force. The
    tolerance is the maximum age of that state; keep it above the firmware refresh period.
    """
    left = sorted(
        [s for s in channels.get(left_name, []) if s.valid and s.state is not None],
        key=lambda s: s.timestamp_us,
    )
    right = sorted(
        [s for s in channels.get(right_name, []) if s.valid and s.state is not None],
        key=lambda s: s.timestamp_us,
    )
    if not left or not right:
        return (
            {"status": "INSUFFICIENT_DATA"},
            [Finding(
                "INFO",
                f"{left_name}_{right_name}_MISSING",
                f"{left_name}/{right_name} 비교 불가",
                "두 채널 모두 유효한 정규화 디지털 상태가 필요합니다.",
                "입력 회로에서 각 채널의 상태 판정 및 극성을 검증하십시오.",
            )],
        )
    right_times = [s.timestamp_us for s in right]
    mismatches = 0
    compared = 0
    max_age = 0
    for a in left:
        pos = bisect.bisect_right(right_times, a.timestamp_us) - 1
        if pos < 0:
            continue
        b = right[pos]
        age = a.timestamp_us - b.timestamp_us
        if age > tolerance_us:
            continue
        compared += 1
        max_age = max(max_age, age)
        if a.state != b.state:
            mismatches += 1
    mismatch_pct = mismatches / compared * 100 if compared else None
    findings = []
    if compared == 0:
        findings.append(Finding(
            "INFO",
            f"{left_name}_{right_name}_NO_OVERLAP",
            f"{left_name}/{right_name} 시간대 불일치",
            "비교 가능한 시간대가 발견되지 않았습니다.",
            "공통 타임스탬프 기준과 기록 시작 시점을 확인하십시오.",
        ))
    elif mismatches:
        findings.append(Finding(
            "WARNING",
            f"{left_name}_{right_name}_MISMATCH",
            f"{left_name}/{right_name} 상태 불일치 관측",
            f"{compared}회 비교 중 {mismatches}회 불일치 ({mismatch_pct:.1f}%)가 관측됐습니다.",
            "신호 극성, 배선 연속성, 입력 기준 및 시간 동기화를 확인하십시오.",
        ))
    return (
        {
            "status": "OK" if compared else "NO_OVERLAP",
            "comparison_method": "PREVIOUS_STATE_HOLD",
            "compared_samples": compared,
            "mismatches": mismatches,
            "mismatch_pct": mismatch_pct,
            "max_state_age_us": max_age,
        },
        findings,
    )
def compare_analog_channels(
    channels: dict[str, list[Sample]],
    left_name: str,
    right_name: str,
    tolerance_us: int = 200_000,
    max_diff_v: Optional[float] = ECT_MISMATCH_V,
) -> tuple[dict, list[Finding]]:
    left = [s for s in channels.get(left_name, []) if s.valid and s.voltage is not None]
    right = [s for s in channels.get(right_name, []) if s.valid and s.voltage is not None]
    if not left or not right:
        return {"status": "INSUFFICIENT_DATA"}, []
    right_times = [s.timestamp_us for s in right]
    diffs: list[float] = []
    for a in left:
        pos = bisect.bisect_left(right_times, a.timestamp_us)
        candidates = [i for i in (pos - 1, pos) if 0 <= i < len(right)]
        i = min(candidates, key=lambda k: abs(right_times[k] - a.timestamp_us))
        if abs(right_times[i] - a.timestamp_us) <= tolerance_us:
            diffs.append(abs(a.voltage - right[i].voltage))
    if not diffs:
        return {"status": "NO_OVERLAP"}, []
    mean_diff = statistics.mean(diffs)
    max_diff = max(diffs)
    if max_diff_v is None:
        return {
            "status": "OBSERVATION_ONLY",
            "compared_samples": len(diffs),
            "mean_abs_diff_v": mean_diff,
            "max_abs_diff_v": max_diff,
        }, []
    result = {
        "status": "OK",
        "compared_samples": len(diffs),
        "mean_abs_diff_v": mean_diff,
        "max_abs_diff_v": max_diff,
    }
    findings = []
    if mean_diff > max_diff_v:
        findings.append(Finding(
            "WARNING",
            f"{left_name}_{right_name}_VOLTAGE_DIFF",
            f"{left_name}/{right_name} 전압 차이",
            f"평균 절대 차이 {mean_diff:.2f}V (기준 {max_diff_v:.2f}V)가 관측됐습니다. "
            "두 입력이 같은 센서를 공유하는 배선인지는 별도 확인이 필요합니다.",
            "배선도로 두 채널의 센서 공유 여부를 확인하고 접촉 저항과 기준 전압을 점검하십시오.",
        ))
    return result, findings
def sensor_trend(channels: dict[str, list[Sample]], name: str) -> dict:
    samples = [s for s in channels.get(name, []) if s.valid and s.voltage is not None]
    if not samples:
        return {"status": "NO_DATA"}
    values = [s.voltage for s in samples]
    timestamps = [s.timestamp_us for s in samples]
    return {
        "status": "OBSERVED",
        "count": len(values),
        "min": min(values),
        "max": max(values),
        "mean": statistics.mean(values),
        "first": values[0],
        "last": values[-1],
        "change": values[-1] - values[0],
        "duration_s": (
            (timestamps[-1] - timestamps[0]) / 1_000_000
            if len(timestamps) > 1 else 0
        ),
    }
def sensor_findings(trends: dict[str, dict]) -> list[Finding]:
    findings: list[Finding] = []
    for name, t in trends.items():
        if t.get("status") != "OBSERVED":
            continue
        if t["min"] < ANALOG_MIN_V or t["max"] > ANALOG_MAX_V:
            findings.append(Finding(
                "WARNING",
                f"{name}_OUT_OF_RANGE",
                f"{name} 전압 범위 이탈",
                f"관측 범위 {t['min']:.2f}~{t['max']:.2f}V가 입력 허용 범위"
                f"({ANALOG_MIN_V:g}~{ANALOG_MAX_V:g}V)를 벗어났습니다.",
                "분압 회로, 기준 전압, 접지 및 ADC 설정을 확인하십시오.",
            ))
    o2 = trends.get("O2", {})
    if (
        o2.get("status") == "OBSERVED"
        and o2["duration_s"] >= O2_FLAT_MIN_SECONDS
        and (o2["max"] - o2["min"]) < O2_FLAT_SPAN_V
    ):
        findings.append(Finding(
            "INFO",
            "O2_FLAT",
            "O₂ 신호 변화 없음",
            f"{o2['duration_s']:.0f}초 동안 변동폭이 {o2['max'] - o2['min']:.3f}V입니다. "
            "냉간 상태의 오픈루프나 센서 미작동 구간에서도 나타날 수 있습니다.",
            "엔진이 충분히 예열된 상태에서 다시 기록하고 센서 배선을 확인하십시오.",
        ))
    return findings
def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data
def calibrate(value: float, points: list) -> Optional[float]:
    """Piecewise-linear lookup over [[input, output], ...]. No extrapolation: None if outside."""
    table = sorted((float(a), float(b)) for a, b in points)
    if len(table) < 2 or value < table[0][0] or value > table[-1][0]:
        return None
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x0 <= value <= x1:
            if x1 == x0:
                return y0
            return y0 + (y1 - y0) * (value - x0) / (x1 - x0)
    return None
def validate_calibration_points(name: str, points: object) -> list:
    if not isinstance(points, list) or len(points) < 2:
        raise ValueError(f"calibration for {name} needs at least two points")
    cleaned = []
    for item in points:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError(f"calibration for {name}: each point must be [input, output]")
        x, y = number(item[0]), number(item[1])
        if x is None or y is None:
            raise ValueError(f"calibration for {name}: points must be finite numbers")
        cleaned.append((x, y))
    xs = [x for x, _ in cleaned]
    if len(set(xs)) != len(xs):
        raise ValueError(f"calibration for {name}: duplicate input values")
    return sorted(cleaned)
def engineering_units(channels: dict[str, list[Sample]], calibration: dict) -> dict:
    """Apply user-supplied calibration tables. No built-in sensor curves are assumed."""
    out: dict = {}
    for name, spec in calibration.items():
        if name.startswith("_") or name not in channels:
            continue
        points = validate_calibration_points(
            name, spec.get("points") if isinstance(spec, dict) else None)
        values: list[float] = []
        outside = 0
        for sample in channels[name]:
            if not sample.valid or sample.voltage is None:
                continue
            converted = calibrate(sample.voltage, points)
            if converted is None:
                outside += 1
            else:
                values.append(converted)
        out[name] = {
            "unit": spec.get("unit", ""),
            "count": len(values),
            "outside_table_count": outside,
            "min": min(values) if values else None,
            "max": max(values) if values else None,
            "mean": statistics.mean(values) if values else None,
            "last": values[-1] if values else None,
        }
    return out
def threshold_crossings(samples: list[Sample], threshold: float) -> dict:
    volts = [(s.timestamp_us, s.voltage) for s in samples if s.valid and s.voltage is not None]
    if len(volts) < 2:
        return {"crossings": 0, "per_second": None}
    crossings = 0
    previous_high = volts[0][1] >= threshold
    for _, v in volts[1:]:
        high = v >= threshold
        if high != previous_high:
            crossings += 1
        previous_high = high
    seconds = (volts[-1][0] - volts[0][0]) / 1_000_000
    return {
        "threshold_v": threshold,
        "crossings": crossings,
        "per_second": crossings / seconds if seconds > 0 else None,
    }
IDLE_DEFAULT_MIN_DURATION_S = 5.0
IDLE_DEFAULT_MIN_SAMPLES = 30
IDLE_NOTE = "공회전 RPM 변동 지표일 뿐이며 원인은 특정하지 않습니다."
# Eligibility says how confidently the analysed stretch is idle. It is separate from the result.
IDLE_ELIGIBLE = "IDLE_ELIGIBLE"            # idle switch confirms idle
IDLE_CANDIDATE = "IDLE_CANDIDATE"          # idle inferred from RPM band and load inputs only
IDLE_NOT_OBSERVABLE = "IDLE_NOT_OBSERVABLE"
IDLE_NOT_TESTED = "IDLE_NOT_TESTED"
def _finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
def _valid_state(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value in (0, 1)
def validate_idle_baseline(baseline: object) -> tuple:
    """Return (config, None) or (None, reason). No defaults exist for thresholds or polarities.
    Required: cv_warn, cv_fail. Needed for the idle-switch route: idle_active_state.
    Optional candidate route (no idle switch): idle_rpm_min and idle_rpm_max, and
    load_inactive_state to use the load inputs.
    """
    cfg = baseline.get("idle_stability") if isinstance(baseline, dict) else None
    if not isinstance(cfg, dict):
        return None, "공회전 기준이 보정되지 않았습니다"
    warn, fail = cfg.get("cv_warn"), cfg.get("cv_fail")
    if not (_finite_number(warn) and _finite_number(fail) and 0 < warn < fail):
        return None, "cv_warn/cv_fail 기준이 없거나 유효하지 않습니다 (0 < cv_warn < cv_fail)"
    duration = cfg.get("min_duration_s", IDLE_DEFAULT_MIN_DURATION_S)
    count = cfg.get("min_samples", IDLE_DEFAULT_MIN_SAMPLES)
    if not _finite_number(duration) or duration <= 0 or isinstance(count, bool) \
            or not isinstance(count, int) or count < 2:
        return None, "분석 설정(min_duration_s, min_samples)이 유효하지 않습니다"
    active = cfg.get("idle_active_state")
    if active is not None and not _valid_state(active):
        return None, "idle_active_state는 0 또는 1이어야 합니다"
    lo, hi = cfg.get("idle_rpm_min"), cfg.get("idle_rpm_max")
    if (lo is None) != (hi is None):
        return None, "idle_rpm_min과 idle_rpm_max는 함께 지정해야 합니다"
    if lo is not None and not (_finite_number(lo) and _finite_number(hi) and 0 < lo < hi):
        return None, "공회전 RPM 범위가 유효하지 않습니다 (0 < idle_rpm_min < idle_rpm_max)"
    load_inactive = cfg.get("load_inactive_state")
    if load_inactive is not None and not _valid_state(load_inactive):
        return None, "load_inactive_state는 0 또는 1이어야 합니다"
    if active is None and lo is None:
        return None, "아이들 스위치 극성(idle_active_state) 또는 공회전 RPM 범위가 필요합니다"
    return {"cv_warn": float(warn), "cv_fail": float(fail), "idle_active_state": active,
            "idle_rpm_min": None if lo is None else float(lo),
            "idle_rpm_max": None if hi is None else float(hi),
            "load_inactive_state": load_inactive,
            "min_duration_s": float(duration), "min_samples": count}, None
def _state_tables(channels: dict, names: tuple) -> dict:
    tables = {}
    for name in names:
        usable = sorted(
            (s for s in channels.get(name, []) if s.valid and s.state is not None),
            key=lambda s: s.timestamp_us,
        )
        if usable:
            tables[name] = ([s.timestamp_us for s in usable], [s.state for s in usable])
    return tables
def _held_states(tables: dict, t: int):
    """State of every channel in force at time t, or None if any is missing or too old."""
    found = []
    for times, values in tables.values():
        pos = bisect.bisect_right(times, t) - 1
        if pos < 0 or t - times[pos] > DIGITAL_HOLD_TOLERANCE_US:
            return None
        found.append(values[pos])
    return found
def analyze_idle_stability(
    rpm_series: list,
    channels: dict[str, list[Sample]],
    baseline: object,
    rpm_status: Optional[str],
    idle_channels: tuple = ("IDLE_LH", "IDLE_EZK"),
    load_channels: tuple = ("LOAD_LH", "LOAD_EZK"),
) -> dict:
    """Idle RPM variation indicator (coefficient of variation) over the longest idle stretch.
    Eligibility (how sure we are the stretch is idle) is reported apart from the result:
    - IDLE_ELIGIBLE: the idle switch confirms idle; the result may be SUSPECTED.
    - IDLE_CANDIDATE: no idle switch data; idle is inferred from a user-supplied RPM band (and
      load inputs when their polarity is given). The result can never exceed INCONCLUSIVE.
    A result inside the baseline is also INCONCLUSIVE: one test cannot show the engine is healthy.
    """
    observation = {"rpm": "OBSERVED" if rpm_series else "MISSING",
                   "idle_switch": "MISSING", "load": "MISSING"}
    def out(state: FindingState, eligibility: str, reason: str, **extra) -> dict:
        result = {"state": state.value, "eligibility": eligibility,
                  "evidence": EvidenceLevel.LOW.value, "observation": observation,
                  "reason": reason, "diagnosis": None, "note": IDLE_NOTE}
        result.update(extra)
        return result
    if not rpm_series:
        return out(FindingState.NOT_OBSERVABLE, IDLE_NOT_OBSERVABLE,
                   f"RPM을 산출하지 못했습니다 ({rpm_status})")
    cfg, error = validate_idle_baseline(baseline)
    if cfg is None:
        return out(FindingState.NOT_TESTED, IDLE_NOT_TESTED, error)
    idle_tables = _state_tables(channels, idle_channels)
    load_tables = _state_tables(channels, load_channels)
    observation["idle_switch"] = "OBSERVED" if idle_tables else "MISSING"
    observation["load"] = "OBSERVED" if load_tables else "MISSING"
    if idle_tables and cfg["idle_active_state"] is not None:
        eligibility = IDLE_ELIGIBLE
    elif cfg["idle_rpm_min"] is not None:
        eligibility = IDLE_CANDIDATE
    elif idle_tables:
        return out(FindingState.NOT_TESTED, IDLE_NOT_TESTED,
                   "아이들 스위치 데이터는 있으나 극성(idle_active_state)이 지정되지 않았습니다")
    else:
        return out(FindingState.NOT_OBSERVABLE, IDLE_NOT_OBSERVABLE,
                   "아이들 스위치 데이터가 없고 후보 판정용 RPM 범위 기준도 없습니다")
    use_load = (eligibility == IDLE_CANDIDATE and bool(load_tables)
                and cfg["load_inactive_state"] is not None)
    def verdict(t: int, rpm: float) -> str:
        if eligibility == IDLE_ELIGIBLE:
            held = _held_states(idle_tables, t)
            if held is None:
                return "unknown"
            if len(set(held)) > 1:
                return "disagree"
            return "idle" if held[0] == cfg["idle_active_state"] else "off"
        if not cfg["idle_rpm_min"] <= rpm <= cfg["idle_rpm_max"]:
            return "off"
        if use_load:
            held = _held_states(load_tables, t)
            if held is None:
                return "unknown"
            if len(set(held)) > 1:
                return "disagree"
            return "idle" if held[0] == cfg["load_inactive_state"] else "off"
        return "idle"
    spacing = [b[0] - a[0] for a, b in zip(rpm_series, rpm_series[1:])]
    max_spacing = 3 * statistics.median(spacing) if spacing else 0
    runs: list = []
    current: list = []
    unknown_points = disagree_points = 0
    previous_t = None
    for t, rpm in rpm_series:
        v = verdict(t, rpm)
        unknown_points += v == "unknown"
        disagree_points += v == "disagree"
        broken = v != "idle" or (previous_t is not None and max_spacing and t - previous_t > max_spacing)
        if broken and current:
            runs.append(current)
            current = []
        if v == "idle":
            current.append((t, rpm))
        previous_t = t
    if current:
        runs.append(current)
    if unknown_points == len(rpm_series):
        observation["idle_switch" if eligibility == IDLE_ELIGIBLE else "load"] = "STALE"
    best = max(runs, key=lambda r: r[-1][0] - r[0][0], default=[])
    duration = (best[-1][0] - best[0][0]) / 1_000_000 if len(best) > 1 else 0.0
    observed = {"longest_idle_run_samples": len(best), "longest_idle_run_s": round(duration, 2),
                "unknown_idle_points": unknown_points, "idle_channel_disagreement_points": disagree_points,
                "load_inputs_used": use_load}
    if len(best) < cfg["min_samples"] or duration < cfg["min_duration_s"]:
        return out(FindingState.INCONCLUSIVE, eligibility,
                   "유효한 공회전 연속 관측 구간이 부족합니다", **observed)
    values = [r for _, r in best]
    mean_rpm = statistics.fmean(values)
    cv = statistics.pstdev(values) / mean_rpm
    measured = {"mean_rpm": round(mean_rpm, 1), "rpm_cv": round(cv, 5),
                "sample_count": len(values), "duration_s": round(duration, 2)}
    if eligibility == IDLE_ELIGIBLE and cv >= cfg["cv_warn"]:
        status = "ROUGHNESS_SUSPECTED_HIGH" if cv >= cfg["cv_fail"] else "ROUGHNESS_SUSPECTED"
        return out(FindingState.SUSPECTED, eligibility,
                   "측정 구간의 RPM 변동이 보정 기준을 넘었습니다", status=status, **measured, **observed)
    if eligibility == IDLE_ELIGIBLE:
        return out(FindingState.INCONCLUSIVE, eligibility,
                   "측정 구간의 RPM 변동이 기준 이내입니다. 이 시험만으로 정상을 단정할 수 없습니다",
                   status="WITHIN_BASELINE", **measured, **observed)
    status = "VARIATION_ABOVE_BASELINE_CANDIDATE" if cv >= cfg["cv_warn"] else "WITHIN_BASELINE_CANDIDATE"
    return out(FindingState.INCONCLUSIVE, eligibility,
               "아이들 스위치로 공회전이 확인되지 않아 후보 구간으로만 보고하며 부조 의심으로 올리지 않습니다",
               status=status, **measured, **observed)
def firmware_findings(meta: dict, crank: dict) -> list[Finding]:
    """Findings from firmware-side session data written by volvo940_protocol.py --meta."""
    findings: list[Finding] = []
    hello = meta.get("hello")
    status = meta.get("status_last")
    events = meta.get("events") or []
    stream = meta.get("stream") or {}
    if hello is None:
        findings.append(Finding(
            "INFO", "SESSION_NO_HELLO", "HELLO 프레임 없음",
            "펌웨어 버전, ADC 설정, 타이머 분해능 정보 없이 기록된 로그입니다.",
            "세션 시작 시 HELLO 프레임을 전송하도록 펌웨어를 확인하십시오.",
        ))
    if status:
        if status.get("dropped_crank_edges", 0) > 0:
            findings.append(Finding(
                "WARNING", "FW_DROPPED_CRANK_EDGES", "펌웨어 크랭크 에지 유실",
                f"펌웨어가 {status['dropped_crank_edges']}개의 크랭크 에지를 버렸다고 보고했습니다. "
                "회전 간격 분석 결과를 신뢰할 수 없습니다.",
                "ISR 처리 시간, 링 버퍼 크기, 시리얼 전송 속도를 점검하십시오.",
            ))
        if status.get("dropped_samples", 0) > 0:
            findings.append(Finding(
                "WARNING", "FW_DROPPED_SAMPLES", "펌웨어 샘플 유실",
                f"아날로그 또는 디지털 샘플 {status['dropped_samples']}개가 유실됐습니다.",
                "샘플링 주기와 전송 대역폭 예산을 다시 계산하십시오.",
            ))
        if status.get("tx_overruns", 0) > 0:
            findings.append(Finding(
                "WARNING", "FW_TX_OVERRUNS", "펌웨어 송신 버퍼 초과",
                f"송신 버퍼 초과가 {status['tx_overruns']}회 보고됐습니다.",
                "보드레이트를 올리거나 크랭크 배치 프레임 사용을 검토하십시오.",
            ))
        supply = status.get("supply_mv")
        if supply is not None and 0 < supply < SUPPLY_LOW_MV:
            findings.append(Finding(
                "INFO", "SUPPLY_LOW_OBSERVED", "공급 전압 낮음 관측",
                f"마지막 STATUS의 공급 전압이 {supply / 1000:.1f}V입니다. "
                "ADC 기준과 센서 신호에 영향을 줄 수 있습니다.",
                "기록 중 배터리 전압과 충전 상태를 함께 확인하십시오.",
            ))
    if stream.get("crc_errors", 0) or stream.get("frames_lost", 0):
        findings.append(Finding(
            "WARNING", "LINK_FRAME_LOSS", "시리얼 링크 프레임 손실",
            f"CRC 오류 {stream.get('crc_errors', 0)}건, 순서번호 기준 유실 "
            f"{stream.get('frames_lost', 0)}프레임이 관측됐습니다.",
            "케이블, 접지, 보드레이트 오차와 점화계 노이즈 유입을 확인하십시오.",
        ))
    event_counts: dict[str, int] = {}
    for event in events:
        event_counts[event.get("name", "UNKNOWN")] = event_counts.get(event.get("name", "UNKNOWN"), 0) + 1
    glitches = sum(e.get("arg", 0) for e in events if e.get("name") == "CRANK_GLITCH")
    if glitches:
        findings.append(Finding(
            "INFO", "CRANK_GLITCH_FILTERED", "펌웨어가 크랭크 글리치를 걸러냄",
            f"최소 간격 필터가 에지 {glitches}개를 제거했습니다. 필터 설정값이 실제 파형에 맞는지에 "
            "따라 정상 에지가 제거됐을 수도 있으므로 제거된 에지는 CRANK_REJECTED 채널에 보존됩니다. "
            "이 이벤트는 고장 판정이 아니라 필터링 기록입니다.",
            "필터 최소 간격을 검증된 파형 기준으로 확인하고 CRANK_REJECTED 에지를 검토하십시오.",
        ))
    for name in ("SENSOR_OUT_OF_RANGE", "BUFFER_OVERRUN", "SUPPLY_LOW"):
        if event_counts.get(name):
            findings.append(Finding(
                "WARNING", f"FW_EVENT_{name}", f"펌웨어 이벤트: {name}",
                f"세션 중 {event_counts[name]}회 보고됐습니다.",
                "이벤트 타임스탬프 전후의 채널 데이터를 확인하십시오.",
            ))
    regress = meta.get("time_regressions") or {}
    if regress.get("large_count", 0) > 0:
        findings.append(Finding(
            "WARNING", "TIME_REGRESSION_LARGE", "큰 시간 역행 관측",
            f"도착 순서에서 1초를 넘는 시간 역행이 {regress['large_count']}회 있습니다 "
            f"(최대 {regress.get('max_us', 0) / 1000:.0f}ms). 배치 지연으로 설명되지 않는 크기입니다.",
            "MCU 시계 재설정, 타임스탬프 부여 위치, 큐 병합 순서를 확인하십시오.",
        ))
    if meta.get("restarts"):
        findings.append(Finding(
            "INFO", "SESSION_RESTART_IN_LOG", "로그 안에 MCU 재시작 포함",
            f"{len(meta['restarts'])}회 재시작이 있어 세션 사이에 인위적 1초 간격이 삽입됐습니다.",
            "세션별로 따로 분석하십시오.",
        ))
    tick_us = (hello or {}).get("tick_us")
    median_us = crank.get("median_normal_interval_us") if crank else None
    if tick_us and median_us:
        pct = tick_us / median_us * 100
        crank["timer_quantization_pct"] = pct
        if pct > TICK_QUANTIZATION_WARN_PCT:
            findings.append(Finding(
                "WARNING", "TIMER_RESOLUTION_COARSE", "타이머 분해능 부족",
                f"타이머 분해능 {tick_us}us가 일반 크랭크 간격({median_us:.0f}us)의 "
                f"{pct:.1f}%라 간격 변동 분석에 양자화 오차가 큽니다.",
                "하드웨어 타이머 입력 캡처를 사용하거나 낮은 회전수 구간에서만 분석하십시오.",
            ))
    return findings
class ObservationStatus(str, Enum):
    """Whether a measurement exists and is usable. Separate from any diagnostic conclusion."""
    OBSERVED = "OBSERVED"
    MISSING = "MISSING"      # no samples at all
    INVALID = "INVALID"      # samples exist but none is usable
    STALE = "STALE"          # last usable sample is long before the end of the log
def observation_status(channels: dict[str, list[Sample]], expected: tuple = EXPECTED_CHANNELS) -> dict:
    """Per-channel measurement availability. A diagnostic result needs OBSERVED inputs."""
    all_times = [s.timestamp_us for samples in channels.values() for s in samples]
    log_end = max(all_times) if all_times else None
    result: dict = {}
    for name in expected:
        samples = channels.get(name, [])
        if name in ANALOG_CHANNELS:
            usable = [s for s in samples if s.valid and s.voltage is not None]
        elif name in DIGITAL_CHANNELS:
            usable = [s for s in samples if s.valid and s.state is not None]
        else:
            usable = [s for s in samples if s.valid]
        age_s = None
        if not samples:
            status = ObservationStatus.MISSING
        elif not usable:
            status = ObservationStatus.INVALID
        else:
            age_us = log_end - max(s.timestamp_us for s in usable)
            age_s = age_us / 1_000_000
            status = ObservationStatus.STALE if age_us > OBSERVATION_STALE_US else ObservationStatus.OBSERVED
        result[name] = {"status": status.value, "usable_samples": len(usable),
                        "total_samples": len(samples), "last_usable_age_s": age_s}
    return result
def validate_reference(reference: object) -> tuple:
    """Return (config, None) or (None, reason). A reference value without a source is refused."""
    idle = reference.get("idle_rpm") if isinstance(reference, dict) else None
    if not isinstance(idle, dict):
        return None, "기준 파일에 idle_rpm 항목이 없습니다"
    target, tolerance = idle.get("target"), idle.get("tolerance")
    if not (_finite_number(target) and target > 0 and _finite_number(tolerance) and tolerance > 0):
        return None, "idle_rpm의 target과 tolerance는 0보다 큰 유한한 수여야 합니다"
    source = idle.get("source")
    if not isinstance(source, str) or not source.strip():
        return None, "출처(source)가 없는 기준값은 사용하지 않습니다"
    return {"target": float(target), "tolerance": float(tolerance), "source": source.strip()}, None
REFERENCE_NOTE = ("공장 목표값은 웜업된 상태 기준입니다. 이 로그가 웜업 공회전인지는 확인하지 않았으므로 "
                  "비교는 참고 정보이며 고장 판정이 아닙니다.")
def reference_check(idle: dict, reference: object) -> Optional[dict]:
    """Compare the measured idle RPM with a sourced reference. Informational only."""
    if reference is None:
        return None
    cfg, error = validate_reference(reference)
    if cfg is None:
        return {"state": FindingState.NOT_TESTED.value, "reason": error, "note": REFERENCE_NOTE}
    if "mean_rpm" not in idle:
        return {"state": idle["state"] if idle["state"] in (FindingState.NOT_OBSERVABLE.value,
                                                           FindingState.NOT_TESTED.value)
                else FindingState.INCONCLUSIVE.value,
                "reason": f"비교할 공회전 평균 RPM이 없습니다 ({idle['reason']})",
                "reference": cfg, "note": REFERENCE_NOTE}
    deviation = idle["mean_rpm"] - cfg["target"]
    within = abs(deviation) <= cfg["tolerance"]
    return {"state": FindingState.INCONCLUSIVE.value,
            "comparison": "WITHIN_REFERENCE_BAND" if within else "OUTSIDE_REFERENCE_BAND",
            "mean_rpm": idle["mean_rpm"], "deviation_rpm": round(deviation, 1),
            "eligibility": idle["eligibility"], "reference": cfg, "note": REFERENCE_NOTE}
def crank_data_loss_reported(meta: Optional[dict]) -> list:
    """Evidence that crank edges or frames may have been lost, from firmware and link stats."""
    if not meta:
        return []
    reasons = []
    status = meta.get("status_last") or {}
    stream = meta.get("stream") or {}
    if status.get("dropped_crank_edges", 0) > 0:
        reasons.append(f"펌웨어 크랭크 에지 유실 {status['dropped_crank_edges']}개")
    if status.get("tx_overruns", 0) > 0:
        reasons.append(f"송신 버퍼 초과 {status['tx_overruns']}회")
    if stream.get("crc_errors", 0) > 0:
        reasons.append(f"CRC 오류 {stream['crc_errors']}건")
    if stream.get("frames_lost", 0) > 0:
        reasons.append(f"프레임 유실 {stream['frames_lost']}개")
    return reasons
def sanitize_channels(channels: dict[str, list[Sample]]) -> dict[str, list[Sample]]:
    """Treat samples with a non-finite voltage as invalid so NaN/Infinity never reach the report."""
    cleaned = {}
    for name, samples in channels.items():
        cleaned[name] = [
            Sample(s.timestamp_us, s.channel, None, s.state, False)
            if s.voltage is not None and not math.isfinite(s.voltage) else s
            for s in samples
        ]
    return cleaned
def analyze(
    channels: dict[str, list[Sample]],
    pulses_per_rev: Optional[float],
    meta: Optional[dict] = None,
    calibration: Optional[dict] = None,
    trigger_pattern_verified: bool = False,
    load_quality: Optional[dict] = None,
    baseline: Optional[dict] = None,
    reference: Optional[dict] = None,
) -> dict:
    channels = sanitize_channels(channels)
    findings: list[Finding] = []
    report = {
        "software": "Volvo 940 Owner Diagnostic Engine",
        "version": VERSION,
        "vehicle_profile": "1994 Volvo 940 GL / B230FB / LH2.4 / EZ116K",
        "operating_policy": "READ_ONLY_NO_ECU_TUNING",
        "channel_summary": {},
        "sensor_trends": {},
        "crank": {},
        "state_comparisons": {},
        "analog_comparisons": {},
        "o2_switching": {},
        "idle_stability": {},
        "reference_check": None,
        "observation_status": {},
        "engineering_units": {},
        "session": meta,
        "findings": [],
    }
    for name, samples in channels.items():
        report["channel_summary"][name] = channel_summary(samples)
    for name in EXPECTED_CHANNELS:
        if name not in channels:
            findings.append(Finding(
                "INFO",
                f"{name}_CHANNEL_MISSING",
                f"{name} 채널 없음",
                "입력 파일에 해당 채널 데이터가 없습니다.",
                "의도적으로 연결하지 않은 채널이 아니라면 배선과 채널 ID 매핑을 확인하십시오.",
            ))
    for name in ANALOG_CHANNELS:
        report["sensor_trends"][name] = sensor_trend(channels, name)
    findings.extend(sensor_findings(report["sensor_trends"]))
    if "O2" in channels:
        report["o2_switching"] = threshold_crossings(channels["O2"], O2_SWITCH_V)
    if calibration:
        report["engineering_units"] = engineering_units(channels, calibration)
    crank, crank_findings = crank_analysis(
        channels.get("CRANK_EDGE", []), pulses_per_rev,
        trigger_pattern_verified=trigger_pattern_verified)
    report["crank"] = crank
    findings.extend(crank_findings)
    if meta is not None:
        findings.extend(firmware_findings(meta, crank))
    loss = crank_data_loss_reported(meta)
    rejected_rows = (load_quality or {}).get("rejected_row_count", 0)
    if rejected_rows:
        rejected_channels = sorted({r["channel"] for r in (load_quality or {}).get("rejected_rows", [])})
        findings.append(Finding(
            "WARNING", "CSV_ROWS_REJECTED", "형식 오류로 제외된 CSV 행",
            f"{rejected_rows}개 행이 검증에 실패해 제외됐습니다 (채널: {', '.join(rejected_channels) or '불명'}).",
            "원본 로그를 확인하고 변환 단계의 오류를 해결하십시오.",
        ))
        if "CRANK_EDGE" in rejected_channels or "" in rejected_channels:
            loss.append(f"크랭크 또는 채널 불명 CSV 행 {rejected_rows}개 제외")
    crank_filter = (meta or {}).get("crank_filter")
    report["crank_filter"] = {
        "recorded_setting": crank_filter,
        "rejected_edges_preserved": len(channels.get("CRANK_REJECTED", [])),
    }
    if crank.get("status") == "OK":
        crank["edge_filter"] = crank_filter
    if crank_filter and crank_filter.get("enabled"):
        findings.append(Finding(
            "INFO", "CRANK_FILTER_ACTIVE", "크랭크 글리치 필터를 켠 상태로 기록됨",
            f"최소 간격 {crank_filter['min_interval_us']}us 필터가 적용된 에지로 분석했습니다. "
            f"제거된 에지 {report['crank_filter']['rejected_edges_preserved']}개는 CRANK_REJECTED 채널에 보존돼 있습니다.",
            "필터를 끈 기록과 결과를 비교해 필터 값이 정상 에지를 제거하지 않았는지 확인하십시오.",
        ))
    if loss and crank.get("status") == "OK":
        crank["estimated_rpm"] = None
        crank["rpm_min"] = None
        crank["rpm_max"] = None
        crank["rpm_status"] = "DISABLED_DATA_LOSS_REPORTED"
        crank["rpm_series"] = []
        for window in crank.get("rolling_windows", []):
            window["estimated_rpm"] = None
        findings.append(Finding(
            "WARNING",
            "CRANK_ANALYSIS_LIMITED",
            "크랭크 분석 제한",
            "펌웨어 또는 링크에서 데이터 유실이 보고되어 회전수와 회전 변동 판단을 제한했습니다: "
            + "; ".join(loss),
            "유실 원인을 해결하고 다시 기록하십시오.",
        ))
    rpm_series = crank.pop("rpm_series", []) or []
    idle = analyze_idle_stability(rpm_series, channels, baseline, crank.get("rpm_status"))
    report["idle_stability"] = idle
    if idle["state"] == FindingState.SUSPECTED.value:
        findings.append(Finding(
            "WARNING", "IDLE_ROUGHNESS_SUSPECTED", "공회전 RPM 변동 기준 초과",
            f"공회전 구간 {idle['duration_s']}초 동안 RPM 변동계수 {idle['rpm_cv']:.4f}가 "
            f"보정 기준을 넘었습니다 ({idle['status']}). 원인은 특정하지 않습니다.",
            "점화, 연료, 흡기 상태를 별도로 점검하고 같은 조건에서 다시 기록하십시오.",
        ))
    report["crank"] = crank
    reference_result = reference_check(idle, reference)
    report["reference_check"] = reference_result
    if (reference_result and reference_result.get("comparison") == "OUTSIDE_REFERENCE_BAND"
            and reference_result["eligibility"] == IDLE_ELIGIBLE):
        ref = reference_result["reference"]
        findings.append(Finding(
            "INFO", "IDLE_RPM_OUTSIDE_REFERENCE", "공회전 평균 RPM이 참고 기준 밖",
            f"공회전 평균 {reference_result['mean_rpm']}rpm이 기준 {ref['target']:g}±{ref['tolerance']:g}rpm "
            f"({ref['source']})에서 {reference_result['deviation_rpm']:+g}rpm 벗어났습니다. {REFERENCE_NOTE}",
            "엔진이 충분히 웜업된 상태에서 다시 기록해 비교하십시오.",
        ))
    observation = observation_status(channels)
    report["observation_status"] = observation
    for name, info in observation.items():
        if info["status"] == ObservationStatus.STALE.value:
            findings.append(Finding(
                "INFO", f"{name}_STALE", f"{name} 마지막 유효 샘플이 오래됨",
                f"마지막 유효 샘플이 로그 끝보다 {info['last_usable_age_s']:.1f}초 전입니다. "
                "그 이후 구간은 관측되지 않았습니다.",
                "신호 끊김, 배선, 기록 중단 여부를 확인하십시오.",
            ))
        elif info["status"] == ObservationStatus.INVALID.value:
            findings.append(Finding(
                "INFO", f"{name}_NO_USABLE_DATA", f"{name} 사용 가능한 샘플 없음",
                f"{info['total_samples']}개 샘플이 모두 무효이거나 값이 없습니다. 이 채널에 의존하는 분석은 하지 않았습니다.",
                "입력 회로, 배선, ADC 범위를 확인하십시오.",
            ))
    for name, count in ((load_quality or {}).get("out_of_order_rows") or {}).items():
        if count:
            findings.append(Finding(
                "INFO",
                f"{name}_OUT_OF_ORDER_ROWS",
                f"{name} 시간 역순 행",
                f"파일 순서에서 시간이 거꾸로 가는 행이 {count}개 있어 정렬해 분석했습니다.",
                "기록 장치의 타임스탬프 부여와 큐 병합 순서를 확인하십시오.",
            ))
    for left, right in (("IDLE_LH", "IDLE_EZK"), ("LOAD_LH", "LOAD_EZK")):
        comparison, comparison_findings = compare_digital_states(channels, left, right)
        report["state_comparisons"][f"{left}_vs_{right}"] = comparison
        findings.extend(comparison_findings)
    comparison, comparison_findings = compare_analog_channels(channels, "ECT_LH", "ECT_EZK")
    report["analog_comparisons"]["ECT_LH_vs_ECT_EZK"] = comparison
    findings.extend(comparison_findings)
    for name, summary in report["channel_summary"].items():
        if summary["invalid_count"]:
            findings.append(Finding(
                "INFO",
                f"{name}_INVALID_SAMPLES",
                f"{name} 무효 샘플",
                f"무효 샘플 {summary['invalid_count']}개가 기록됐습니다.",
                "배선, 입력 보호회로, 샘플링 누락 및 신호 범위를 확인하십시오.",
            ))
        if summary["duplicate_timestamp_count"]:
            findings.append(Finding(
                "INFO",
                f"{name}_DUPLICATE_TIMESTAMPS",
                f"{name} 중복 타임스탬프",
                f"동일 타임스탬프 샘플 {summary['duplicate_timestamp_count']}개가 있습니다.",
                "타이머 분해능, 시리얼 전송 지연 및 타임스탬프 부여 위치를 확인하십시오.",
            ))
    if not findings:
        findings.append(Finding(
            "INFO",
            "NO_AUTOMATIC_FINDING",
            "자동 경고 없음",
            "현재 분석 항목에서 자동 경고가 발생하지 않았습니다.",
            "자동 경고가 없다는 사실만으로 차량의 정상 상태를 보증하지 않습니다.",
        ))
    limits = []
    if not trigger_pattern_verified:
        limits.append("크랭크 트리거 패턴 미검증: 회전수를 계산하지 않음")
    if meta is None:
        limits.append("펌웨어 세션 정보 없음: 데이터 유실 여부를 확인할 수 없음")
    if loss:
        limits.append("데이터 유실 보고: 크랭크 분석 제한")
    if idle["state"] in (FindingState.NOT_TESTED.value, FindingState.NOT_OBSERVABLE.value):
        limits.append(f"공회전 안정성 {idle['state']}: {idle['reason']}")
    if not calibration:
        limits.append("보정 테이블 없음: 전압은 공학 단위로 환산하지 않음")
    limits.append("모든 임계값은 미검증 기본값이며 정상 또는 고장 판정 근거가 아님")
    summaries = report["channel_summary"].values()
    total_samples = sum(sm["sample_count"] for sm in summaries)
    valid_samples = sum(sm["valid_count"] for sm in summaries)
    partial_reasons = []
    if valid_samples < total_samples:
        partial_reasons.append("무효 샘플 포함")
    if rejected_rows:
        partial_reasons.append("형식 오류로 제외된 CSV 행")
    if any((load_quality or {}).get("out_of_order_rows", {}).values()):
        partial_reasons.append("시간 역순 행")
    if loss:
        partial_reasons.append("데이터 유실 보고")
    if crank.get("capture_gap_count"):
        partial_reasons.append("크랭크 신호 공백")
    if any(sm["duplicate_timestamp_count"] for sm in report["channel_summary"].values()):
        partial_reasons.append("중복 타임스탬프")
    if ((meta or {}).get("time_regressions") or {}).get("large_count"):
        partial_reasons.append("큰 시간 역행")
    if any(i["status"] in (ObservationStatus.INVALID.value, ObservationStatus.STALE.value)
           for i in observation.values()):
        partial_reasons.append("무효 또는 끊긴 채널")
    if not channels or valid_samples == 0:
        level = DataQuality.INVALID
    elif valid_samples < 10:
        level = DataQuality.INSUFFICIENT
    elif partial_reasons:
        level = DataQuality.PARTIAL
    else:
        level = DataQuality.VALID
    report["thresholds"] = THRESHOLDS
    report["data_quality"] = {
        "level": level.value,
        "partial_reasons": partial_reasons,
        "valid_sample_ratio": (valid_samples / total_samples) if total_samples else None,
        "trigger_pattern_verified": trigger_pattern_verified,
        "firmware_session_available": meta is not None,
        "data_loss_reported": bool(loss),
        "data_loss_details": loss,
        "calibration_provided": bool(calibration),
        "invalid_samples": {
            n: sm["invalid_count"] for n, sm in report["channel_summary"].items() if sm["invalid_count"]
        },
        "analysis_limits": limits,
    }
    report["findings"] = [asdict(f) for f in findings]
    return report
def main():
    parser = argparse.ArgumentParser(description="1994 Volvo 940 owner diagnostic analyzer")
    parser.add_argument("csv_file", type=Path)
    parser.add_argument(
        "--pulses-per-rev", type=float, default=None,
        help="Nominal tooth positions per revolution, missing teeth included (60-2 wheel = 60). "
             "RPM also needs --trigger-pattern-verified.",
    )
    parser.add_argument(
        "--trigger-pattern-verified", action="store_true",
        help="Declare that the tooth-position count was verified on the real signal of this "
             "vehicle. Without it RPM is never calculated; a declaration the data contradicts "
             "is rejected.",
    )
    parser.add_argument(
        "--unwrap-32bit", action="store_true",
        help="Unwrap raw 32-bit microsecond timestamps (CSV must be in acquisition order).",
    )
    parser.add_argument("--meta", type=Path, default=None,
                        help="Session metadata JSON from volvo940_protocol.py --meta.")
    parser.add_argument("--calibration", type=Path, default=None,
                        help="JSON with per-channel piecewise-linear tables (see calibration_example.json).")
    parser.add_argument("--reference", type=Path, default=None,
                        help="JSON with a sourced factory reference (see reference_example.json). "
                             "Used only for an informational comparison.")
    parser.add_argument("--lenient", action="store_true",
                        help="Skip malformed CSV rows instead of aborting; they are recorded and the "
                             "data is marked PARTIAL.")
    parser.add_argument("--baseline", type=Path, default=None,
                        help="JSON with the idle stability baseline measured from real logs of this "
                             "vehicle (see baseline_example.json). Without it the test is NOT_TESTED.")
    parser.add_argument("--output", type=Path, default=Path("volvo940_report.json"))
    args = parser.parse_args()
    channels, load_quality = load_csv_ex(args.csv_file, unwrap_32bit=args.unwrap_32bit, lenient=args.lenient)
    meta = load_json(args.meta) if args.meta else None
    calibration = load_json(args.calibration) if args.calibration else None
    baseline = load_json(args.baseline) if args.baseline else None
    reference = load_json(args.reference) if args.reference else None
    report = analyze(channels, args.pulses_per_rev, meta, calibration,
                     args.trigger_pattern_verified, load_quality, baseline, reference)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"VOLVO 940 OWNER DIAGNOSTIC ENGINE v{VERSION}")
    print("-" * 48)
    print(f"Loaded channels: {len(channels)}")
    crank = report["crank"]
    print(f"Crank status: {crank.get('status')}")
    if crank.get("estimated_rpm") is not None:
        print(f"Estimated RPM: {crank['estimated_rpm']:.1f}")
    else:
        print(f"RPM: disabled ({crank.get('rpm_status')})")
    print("\nFindings:")
    for item in report["findings"]:
        print(f"[{item['severity']}] {item['title']}")
        print(f"  {item['detail']}")
        print(f"  Action: {item['recommendation']}")
    print(f"\nJSON report: {args.output}")
if __name__ == "__main__":
    main()
