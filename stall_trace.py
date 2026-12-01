"""Analyze annotated pre-stall observations and optional recorded CPS voltages."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from cps_voltage_audit import audit_capture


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


def analyze_stall(record):
    """Interpret a caller-checked, synchronous window in which rotation persisted."""
    if not isinstance(record, dict):
        raise ValueError("expected an object")
    capture = record.get("capture", {})
    observations = record.get("observations", {})
    if not isinstance(capture, dict) or not isinstance(observations, dict):
        raise ValueError("capture and observations must be objects")
    unknown = observations.keys() - SIGNALS
    if unknown:
        raise ValueError("unknown observations: " + ", ".join(sorted(unknown)))
    if any(value is not None and type(value) is not bool for value in observations.values()):
        raise ValueError("observations must be true, false, or null")

    report = {"cause_confirmed": False}
    if "cps_capture" in record:
        report["cps_voltage"] = audit_capture(record["cps_capture"])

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
    if issues:
        return {"status": "NOT_TESTED", "issues": issues, "candidates": [], **report}

    candidates = [
        {
            "circuit": rule.circuit,
            "observations": dict(rule.observations),
            "components": rule.candidates,
            "discriminator": rule.discriminator,
            "evidence": rule.evidence,
        }
        for rule in RULES
        if all(observations.get(signal) is expected for signal, expected in rule.observations.items())
    ]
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
