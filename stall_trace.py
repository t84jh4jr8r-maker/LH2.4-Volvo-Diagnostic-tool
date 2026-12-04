"""Analyze annotated pre-stall observations, event timing, and recorded CPS voltages."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from cps_voltage_audit import audit_capture
from research.rsr.waveform import event_order


@dataclass(frozen=True)
class Rule:
    circuit: str
    observations: dict[str, bool]
    candidates: tuple[str, ...]
    discriminator: str
    evidence: str


RULES = (
    Rule(
        "switched_supply",
        {"battery_supply_ok": True, "key_in_run": True, "lh35_ok": False, "ezk6_ok": False},
        ("점화 스위치 RUN 공급", "퓨즈박스 또는 공통 전원 배선 접속"),
        "공통 공급단과 두 ECU 단자의 전압 관측을 같은 시간축에서 비교한다.",
        "Mitchell 1994 PDF 7, 14–15쪽; Volvo TP32053/1 EQ",
    ),
    Rule(
        "ecu_ground",
        {"ecu_ground_ok": False},
        ("전압 강하가 관측된 ECU 접지 단자", "접지 하네스와 엔진 접지 접속부"),
        "어느 단자에서 기준 접지 대비 전압 강하가 먼저 나타났는지 확인한다.",
        "Volvo TP32053/1 ED; Volvo SB 200-2-23-211 p.2; Volvo 배선도 인쇄 22, 34쪽",
    ),
    Rule(
        "lh_relay_supply",
        {"lh4_ok": True, "lh35_ok": True, "ecu_ground_ok": True, "lh9_ok": False},
        ("메인 릴레이 공급 접점", "릴레이 제어 또는 LH 9번까지의 전원 경로"),
        "릴레이 공급·제어·출력과 LH 9번을 비교해 끊기는 구간을 찾는다.",
        "Volvo TP32053/1 EG, EL; Mitchell 1994 PDF 14–15쪽",
    ),
    Rule(
        "crank_input",
        {"ezk_power_ok": True, "ecu_ground_ok": True, "cps_at_ezk_ok": False},
        ("크랭크 위치 센서", "C156 및 EZK 10·23까지의 신호 쌍"),
        "센서 쪽과 EZK 쪽에 같은 크랭크 신호가 도달하는지 비교한다.",
        "Volvo 인쇄 34쪽; Mitchell 1994 PDF 14–15쪽; Volvo TP32053/1 GD",
    ),
    Rule(
        "ezk_rpm_output",
        {"ezk_power_ok": True, "ecu_ground_ok": True, "cps_at_ezk_ok": True, "ezk17_ok": False},
        ("EZK RPM 출력 경로", "출력선의 단락 또는 과부하"),
        "EZK 17번의 출력과 LH 연결 경로를 대조해 출력 자체와 외부 부하를 구분한다.",
        "Volvo TP32053/1 GD; Volvo 배선도 인쇄 22, 34쪽",
    ),
    Rule(
        "rpm_to_lh",
        {"ecu_ground_ok": True, "ezk17_ok": True, "lh1_ok": False},
        ("EZK 17→LH 1 배선", "C2·C3 단자 접촉과 LH 입력 접속"),
        "두 ECU 단자에서 관측한 같은 RPM 신호를 비교한다.",
        "Volvo 배선도 인쇄 22, 34쪽; Volvo TP32053/1 GD",
    ),
    Rule(
        "ignition_trigger",
        {"ecu_ground_ok": True, "ezk16_ok": True, "stage5_trigger_ok": False},
        ("EZK 16→파워스테이지 5번 배선", "파워스테이지 입력 커넥터"),
        "EZK 출력과 파워스테이지 입력의 트리거를 같은 시각에 비교한다.",
        "Volvo TP32053/1 GC; Volvo 배선도 인쇄 34쪽",
    ),
    Rule(
        "ignition_primary",
        {
            "stage5_trigger_ok": True, "stage_supply_ok": True, "stage_ground_ok": True,
            "coil_supply_ok": True, "coil_primary_current_ok": False,
        },
        ("점화 파워스테이지", "점화 코일 1차 회로와 배선"),
        "파워스테이지 스위칭 관측과 코일 1차 전류를 함께 비교한다.",
        "Volvo 배선도 인쇄 34쪽; Mitchell 1994 PDF 14쪽; Volvo TP32053/1 GC",
    ),
    Rule(
        "ignition_secondary",
        {"coil_primary_current_ok": True, "secondary_spark_ok": False},
        ("점화 코일 2차", "디스트리뷰터 캡·로터", "고압선과 점화 플러그"),
        "검증된 코일 2차 출력과 각 실린더의 점화 관측을 비교한다.",
        "Volvo 배선도 인쇄 34쪽; Mitchell 1994 PDF 14쪽",
    ),
    Rule(
        "injector_feed",
        {"lh18_pulses_ok": True, "injector_supply_ok": False},
        ("인젝터 공급 릴레이 2/12", "인젝터 공통 전원 접속과 배선"),
        "릴레이 출력과 인젝터 공통 공급의 동시 기록을 확인한다.",
        "Volvo 배선도 인쇄 22쪽; Volvo SB 200-2-23-211 p.3",
    ),
    Rule(
        "injector_current",
        {"lh18_pulses_ok": True, "injector_supply_ok": True, "injector_current_ok": False},
        ("관측한 인젝터의 전기 부하", "해당 커넥터 또는 구동 경로"),
        "공통 제어 펄스와 인젝터별 전류를 비교한다.",
        "Volvo 배선도 인쇄 22쪽; Volvo Owners Club Scope Use for Volvo p.1",
    ),
    Rule(
        "injection_command",
        {
            "injection_expected": True, "lh_power_ok": True, "ecu_ground_ok": True,
            "lh1_ok": True, "lh18_pulses_ok": False,
        },
        ("LH 18 제어 경로", "분사 제어 출력 또는 그 회로의 부하"),
        "연료 차단 조건과 제어선 계측 기준을 확인한 상태에서 LH 18 양단을 비교한다.",
        "Volvo TP32053/1 EJ; Volvo 배선도 인쇄 22쪽",
    ),
    Rule(
        "fuel_pump_feed",
        {"lh20_pump_command_ok": True, "pump_supply_ok": False},
        ("연료 펌프 릴레이와 접점", "릴레이 제어선·퓨즈·펌프 공급 배선"),
        "릴레이 입력·출력과 펌프 단자에서 전원이 사라지는 지점을 비교한다.",
        "Volvo 배선도 인쇄 22쪽; Mitchell 1994 PDF 14–15쪽; Volvo SB 200-2-23-211 p.3",
    ),
    Rule(
        "fuel_pump_current",
        {"lh20_pump_command_ok": True, "pump_supply_ok": True, "pump_current_ok": False},
        ("연료 펌프 모터", "펌프 접지와 커넥터"),
        "관측한 펌프 분기의 공급 전압과 접지 전압 강하를 전류 기록과 비교한다.",
        "Volvo SB 200-2-23-211 p.3; Volvo Owners Club Scope Use for Volvo p.2",
    ),
    Rule(
        "fuel_pressure",
        {"pump_supply_ok": True, "pump_current_ok": True, "fuel_pressure_ok": False},
        ("펌프 유량 또는 탱크 쪽 공급", "필터·레귤레이터 및 연료 경로"),
        "정비 절차에 따른 연료 압력·유량과 레귤레이터 기준 상태를 비교한다.",
        "Volvo Owners Club Scope Use for Volvo p.2; 역사 자료 TP31361/1 D2–D4",
    ),
    Rule(
        "idle_switch",
        {"throttle_closed": True, "lh1_ok": True, "tps_idle_ok": False},
        ("TPS 아이들 접점·조정", "TPS 접지 또는 LH 2·EZK 7 배선"),
        "실제 스로틀 위치와 LH 2·EZK 7에 들어오는 스위치 상태를 비교한다.",
        "Volvo TP32053/1 EA, EB; Volvo 배선도 인쇄 22, 34쪽; Mitchell 1994 PDF 15쪽",
    ),
    Rule(
        "idle_valve",
        {
            "throttle_closed": True, "lh1_ok": True, "tps_idle_ok": True,
            "iac_command_ok": True, "iac_response_ok": False,
        },
        ("공회전 제어 밸브 IAC", "밸브 전원·커넥터와 배선"),
        "LH 33 명령과 밸브 공급, 전류 또는 실제 작동의 관측을 비교한다.",
        "Volvo TP32053/1 EP; Volvo 배선도 인쇄 22쪽; Mitchell 1994 PDF 15쪽",
    ),
)
SIGNALS = {signal for rule in RULES for signal in rule.observations}
RULE_BY_CIRCUIT = {rule.circuit: rule for rule in RULES}
RULE_BY_CIRCUIT["battery_supply"] = Rule(
    "battery_supply", {},
    ("배터리 단자와 주 전원 접속부", "공통 상시 전원 공급 경로"),
    "배터리 단자와 상시 공급 분기의 동시 전압 기록에서 처음 저하한 지점을 비교한다.",
    "Volvo TP3904202 인쇄 22, 34, 40쪽",
)

RELAY_CONTEXT = {
    "lh_relay_supply": ("rsr_input_supply_ok", "lh21_system_command_ok"),
    "fuel_pump_feed": ("pump_relay_input_supply_ok", "pump_relay_coil_supply_ok", "lh20_pump_command_ok"),
}
RELAY_OUTPUTS = {"rsr_output_ok", "pump_relay_output_ok"}
EXTRA_SIGNALS = RELAY_OUTPUTS | {signal for names in RELAY_CONTEXT.values() for signal in names}
EVENT_SIGNALS = (SIGNALS | EXTRA_SIGNALS) - {"throttle_closed", "injection_expected"}

IGNITION_LOSSES = {"ezk16_ok", "stage5_trigger_ok", "coil_primary_current_ok", "secondary_spark_ok"}
INJECTOR_LOSSES = {"lh18_pulses_ok", "injector_current_ok"}
RPM_LOSSES = {"ezk17_ok", "lh1_ok"}
ENGINE_LOSSES = IGNITION_LOSSES | INJECTOR_LOSSES | RPM_LOSSES
PUMP_LOSSES = {"pump_relay_output_ok", "pump_supply_ok", "pump_current_ok", "fuel_pressure_ok"}


@dataclass(frozen=True)
class TimingRule:
    circuit: str
    losses: frozenset[str]
    effects: set[str]
    required_healthy: tuple[str, ...] | None = None
    related: frozenset[str] = frozenset()


# These identify dependencies in the annotations. Tuple order assigns no priority.
TIMING_RULES = (
    TimingRule("battery_supply", frozenset({"battery_supply_ok"}),
               ENGINE_LOSSES | {"lh35_ok", "ezk6_ok", "lh4_ok", "ezk_power_ok", "lh_power_ok"} | RELAY_OUTPUTS),
    TimingRule("switched_supply", frozenset({"lh35_ok", "ezk6_ok"}), ENGINE_LOSSES,
               ("battery_supply_ok", "key_in_run")),
    TimingRule("ecu_ground", frozenset({"ecu_ground_ok"}), ENGINE_LOSSES | {"cps_at_ezk_ok"}),
    TimingRule("crank_input", frozenset({"cps_at_ezk_ok"}), ENGINE_LOSSES),
    TimingRule("lh_relay_supply", frozenset({"rsr_output_ok"}),
               INJECTOR_LOSSES | PUMP_LOSSES | {"lh9_ok", "injector_supply_ok"},
               (), frozenset({"lh9_ok", "injector_supply_ok"})),
    TimingRule("lh_relay_supply", frozenset({"lh9_ok"}),
               INJECTOR_LOSSES | PUMP_LOSSES | {"injector_supply_ok"},
               related=frozenset({"rsr_output_ok", "injector_supply_ok"})),
    TimingRule("fuel_pump_feed", frozenset({"pump_relay_output_ok"}), PUMP_LOSSES - {"pump_relay_output_ok"},
               (), frozenset({"pump_supply_ok"})),
    TimingRule("fuel_pump_feed", frozenset({"pump_supply_ok"}), {"pump_current_ok", "fuel_pressure_ok"},
               related=frozenset({"pump_relay_output_ok"})),
    TimingRule("ezk_rpm_output", frozenset({"ezk17_ok"}), {"lh1_ok"} | INJECTOR_LOSSES),
    TimingRule("rpm_to_lh", frozenset({"lh1_ok"}), INJECTOR_LOSSES),
    TimingRule("ignition_trigger", frozenset({"stage5_trigger_ok"}),
               {"coil_primary_current_ok", "secondary_spark_ok"}),
    TimingRule("ignition_primary", frozenset({"coil_primary_current_ok"}), {"secondary_spark_ok"}),
    TimingRule("injection_command", frozenset({"lh18_pulses_ok"}), {"injector_current_ok"}),
)


def _candidate(rule, observations):
    return {
        "circuit": rule.circuit,
        "observations": observations,
        "components": rule.candidates,
        "discriminator": rule.discriminator,
        "evidence": rule.evidence,
    }


def match_circuit_observations(observations, rules=RULES):
    """Return circuit candidates for matching, independently qualified observations."""
    return [
        _candidate(rule, dict(rule.observations))
        for rule in rules
        if all(observations.get(signal) is expected for signal, expected in rule.observations.items())
    ]


def _capture_issues(capture):
    issues = []
    if capture.get("history_complete") is not True:
        issues.append("CAPTURE_HISTORY_UNVERIFIED")
    if capture.get("common_timebase") is not True:
        issues.append("TIMEBASE_UNVERIFIED")
    end, rotation, error = (capture.get(key) for key in (
        "observation_end_us", "independent_rotation_through_us", "uncertainty_us",
    ))
    if any(type(value) is not int or value < 0 for value in (end, rotation, error)):
        issues.append("OBSERVATION_TIMING_UNVERIFIED")
    elif rotation - end <= 2 * error:
        issues.append("ROTATION_NOT_ESTABLISHED_PAST_OBSERVATION")
    return issues


def _interval(event):
    """Return caller-supplied bounds, including sampling and filter delay uncertainty."""
    timing_keys = event.keys() & {"interval_us", "t_us", "uncertainty_us"}
    if timing_keys == {"interval_us"}:
        bounds = event["interval_us"]
        if isinstance(bounds, (list, tuple)) and len(bounds) == 2:
            lo, hi = bounds
            if type(lo) is int and type(hi) is int and 0 <= lo <= hi:
                return lo, hi
    if timing_keys == {"t_us", "uncertainty_us"}:
        t, error = event["t_us"], event["uncertainty_us"]
        if type(t) is int and type(error) is int and 0 <= error <= t:
            return t - error, t + error
    return None


def _qualified_events(events, end):
    intervals, issues = {}, {}
    for signal, event in events.items():
        if signal not in EVENT_SIGNALS or not isinstance(event, dict):
            issues[signal] = ["UNKNOWN_SIGNAL" if signal not in EVENT_SIGNALS else "EVENT_OBJECT_REQUIRED"]
            continue
        reasons = []
        if event.get("valid") is not True:
            reasons.append("VALIDITY_UNVERIFIED")
        if event.get("clipped") is not False:
            reasons.append("CLIPPED_OR_UNVERIFIED")
        if event.get("gap_free") is not True:
            reasons.append("GAP_OR_UNVERIFIED")
        bounds = _interval(event)
        if bounds is None:
            reasons.append("INVALID_TIMING_BOUNDS")
        elif type(end) is not int or bounds[1] > end:
            reasons.append("OUTSIDE_OBSERVATION_WINDOW")
        if reasons:
            issues[signal] = reasons
        else:
            intervals[signal] = bounds
    return intervals, issues


def _state_during(signal, bounds, intervals, observations):
    """Read the caller-checked state or its relation to the annotated loss."""
    if signal not in intervals:
        return observations.get(signal)
    relation = event_order(bounds, intervals[signal])
    return {"first_before_second": True, "second_before_first": False}.get(relation)


def _timed_candidates(intervals, leads, observations):
    candidates = {}
    for timing_rule in TIMING_RULES:
        circuit, losses = timing_rule.circuit, timing_rule.losses
        if circuit in candidates or not (leads & losses and losses <= intervals.keys()):
            continue
        if leads - losses - timing_rule.related:
            continue
        loss_intervals = [intervals[signal] for signal in losses | leads]
        window = min(lo for lo, _ in loss_intervals), max(hi for _, hi in loss_intervals)
        if any(event_order(window, intervals[signal]) != "first_before_second"
               for signal in intervals.keys() - losses - leads - timing_rule.related):
            continue
        rule = RULE_BY_CIRCUIT[circuit]
        required = timing_rule.required_healthy
        if required is None:
            required = tuple(signal for signal, expected in rule.observations.items() if expected)
        context = {
            signal: _state_during(signal, window, intervals, observations)
            for signal in dict.fromkeys(required + RELAY_CONTEXT.get(circuit, ()))
        }
        if any(context[signal] is not True for signal in required):
            continue
        if circuit == "crank_input" and observations.get("cps_at_ezk_ok") is not False:
            continue
        if _state_during("key_in_run", window, intervals, observations) is not True:
            continue
        effects = timing_rule.effects
        if observations.get("injection_expected") is not True:
            effects = effects - {"lh18_pulses_ok"}
        following = sorted(
            signal for signal in effects & intervals.keys()
            if event_order(window, intervals[signal]) == "first_before_second"
            and _state_during("key_in_run", intervals[signal], intervals, observations) is True
        )
        if not following:
            continue
        candidates[circuit] = {
            **_candidate(rule, {**dict.fromkeys(sorted(losses | leads), False), **context}),
            "lead_events": sorted(losses | leads),
            "following_events": following,
        }
        if circuit in RELAY_CONTEXT:
            candidates[circuit]["limitation"] = "출력 소실 시각만으로 릴레이 접점·코일·제어의 이상을 구분할 수 없다."
    return list(candidates.values())


def _analyze_chronology(events, capture, observations, capture_issues):
    chronology = {"status": "INDETERMINATE", "issues": [], "event_intervals_us": {},
                  "lead_events": [], "context": {signal: observations.get(signal) for signal in (
                      "key_in_run", "injection_expected",
                  )}}
    report = {"status": "INCONCLUSIVE", "candidates": [], "chronology": chronology}
    if not isinstance(events, dict) or not events:
        chronology["issues"].append("EVENTS_OBJECT_REQUIRED")
        return report

    end = capture.get("observation_end_us")
    intervals, event_issues = _qualified_events(events, end)
    chronology["event_intervals_us"] = {signal: list(bounds) for signal, bounds in intervals.items()}
    if event_issues:
        chronology["event_issues"] = event_issues
        chronology["issues"].append("EVENT_QUALITY_UNVERIFIED")
    if any(capture.get(name) is not True for name in ("history_complete", "common_timebase")):
        chronology["issues"].extend(capture_issues)
        report.update(status="NOT_TESTED", issues=capture_issues)
    if chronology["issues"]:
        return report

    # Fuel cut can stop LH18 pulses while the engine continues to turn.
    if observations.get("injection_expected") is False:
        intervals = {signal: bounds for signal, bounds in intervals.items() if signal != "lh18_pulses_ok"}
    if not intervals:
        chronology["issues"].append("NO_QUALIFIED_LOSS_EVENTS")
        return report

    first = min(intervals.values(), key=lambda bounds: bounds[1])
    leads = {signal for signal, bounds in intervals.items() if event_order(first, bounds) == "overlap"}
    chronology["lead_events"] = sorted(leads)
    if leads == {"key_in_run"}:
        chronology["status"] = report["status"] = "KEY_OFF"
        chronology["context"]["key_in_run"] = False
        return report
    if "key_in_run" in leads:
        chronology["issues"].append("OVERLAPPING_LEAD_EVENTS")
        return report
    if capture_issues:
        chronology["issues"].extend(capture_issues)
        report.update(status="NOT_TESTED", issues=capture_issues)
        return report
    key_state = _state_during("key_in_run", first, intervals, observations)
    chronology["context"]["key_in_run"] = key_state
    if key_state is not True:
        chronology["issues"].append("KEY_OFF_TIMING_UNVERIFIED" if key_state is False else "KEY_RUN_UNVERIFIED")
        return report

    candidates = _timed_candidates(intervals, leads, observations)
    if candidates:
        chronology["status"] = "LEAD_OBSERVED"
        report.update(status="SUSPECTED", candidates=candidates)
    else:
        chronology["issues"].append("OVERLAPPING_LEAD_EVENTS" if len(leads) > 1 else "LEAD_CONTEXT_INCOMPLETE")
    return report


def analyze_stall(record):
    """Interpret a caller-checked synchronous window and optional bounded loss events.

    Each events key identifies a signal's transition from observed healthy to
    observed loss. The key_in_run event specifically means a separately
    observed RUN to OFF transition. The caller attests valid, unclipped,
    gap-free signal coverage over the relevant window using the three flags.
    Timing bounds use the shared capture clock and include measurement and
    processing error. An event is evidence of timing, not a component diagnosis.
    """
    if not isinstance(record, dict):
        raise ValueError("expected an object")
    capture = record.get("capture", {})
    observations = record.get("observations", {})
    if not isinstance(capture, dict) or not isinstance(observations, dict):
        raise ValueError("capture and observations must be objects")
    known = SIGNALS | EXTRA_SIGNALS if "events" in record else SIGNALS
    unknown = observations.keys() - known
    if unknown:
        raise ValueError("unknown observations: " + ", ".join(sorted(unknown)))
    if any(value is not None and type(value) is not bool for value in observations.values()):
        raise ValueError("observations must be true, false, or null")

    report = {"cause_confirmed": False}
    if "cps_capture" in record:
        report["cps_voltage"] = audit_capture(record["cps_capture"])

    issues = _capture_issues(capture)
    if "events" in record:
        return {**_analyze_chronology(record["events"], capture, observations, issues), **report}
    if issues:
        return {"status": "NOT_TESTED", "issues": issues, "candidates": [], **report}

    candidates = match_circuit_observations(observations)
    return {
        "status": "SUSPECTED" if candidates else "INCONCLUSIVE",
        "candidates": candidates,
        **report,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", nargs="?", default="-", help="capture JSON file, or - for stdin")
    args = parser.parse_args()
    try:
        if args.capture == "-":
            record = json.load(sys.stdin)
        else:
            record = json.loads(Path(args.capture).read_text(encoding="utf-8"))
        print(json.dumps(analyze_stall(record), ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError) as error:
        parser.exit(1, f"stall trace: {error}\n")


if __name__ == "__main__":
    main()
