"""Route qualified offline observations to start and stall circuit checks."""

from specifications import target_profile
from stall_trace import EXTRA_SIGNALS, RULES, SIGNALS, Rule, analyze_stall, match_circuit_observations


START_PATH = "aw_transmission_lh_start_request"
AW_INTERLOCK = "aw_transmission_starter_and_selector_locks"
SUPPLY_EVIDENCE = ("lh24_935_supply_roles", "ez116k_175_supply_and_ground")
BATTERY_RULE = Rule(
    "battery_supply", {"battery_supply_ok": False},
    ("배터리 단자와 주 전원·접지 경로",),
    "시동 시도 중 배터리 단자와 각 공급·접지 경로의 전압 강하를 대조한다.",
    "Volvo TP3904202 인쇄 22·34·42쪽",
)

STARTER_RULES = (
    BATTERY_RULE,
    Rule("key_start_output", {"battery_supply_ok": True, "key50_source_ok": False},
         ("점화 스위치 START 접점", "단자 50 공급과 접속 경로"),
         "점화 스위치 입력과 독립적으로 관측한 단자 50 출력을 같은 시동 구간에서 확인한다.", START_PATH),
    Rule("inhibitor_input_feed", {"battery_supply_ok": True, "key50_source_ok": True,
                                 "inhibitor_input_ok": False},
         ("점화 스위치 단자 50에서 3/40 입력까지의 하네스·커넥터",),
         "단자 50에서 3/40 입력까지 공급이 사라지는 구간을 비교한다.", START_PATH),
    Rule("starter_inhibitor", {"battery_supply_ok": True, "key50_source_ok": True, "inhibitor_input_ok": True,
                               "selector_p_or_n": True, "inhibitor_output_ok": False},
         ("AW 시동 금지 스위치 3/40 접점·조정", "스위치 주변 하네스 접속부"),
         "기어 위치가 P/N인 동일한 START 구간에서 3/40 입력과 출력을 대조한다.", AW_INTERLOCK),
    Rule("starter_control_feed", {"battery_supply_ok": True, "key50_source_ok": True, "inhibitor_output_ok": True,
                                   "starter_terminal50_ok": False},
         ("3/40 출력에서 스타터 솔레노이드 50번까지의 배선·커넥터",),
         "스위치 출력과 스타터 단자 50의 동시 관측을 대조한다.", START_PATH),
    Rule("starter_delivery", {"battery_supply_ok": True, "key50_source_ok": True, "starter_terminal50_ok": True},
         ("스타터 주전원과 엔진 접지", "솔레노이드·스타터·기계적 맞물림"),
         "스타터 작동 전류와 주전원·접지 강하, 실제 크랭크축 회전을 따로 확인한다.", START_PATH),
)
CRANKING_RULES = (
    Rule("switched_supply", {"battery_supply_ok": True, "lh35_ok": False, "ezk6_ok": False},
         ("점화 스위치 15R 공급", "LH·EZK 공통 전원 분기와 접속부"),
         "START 중 스위치 15R과 두 ECU 단자의 전압을 같은 시간축에서 대조한다.",
         "Volvo TP3904202 인쇄 6·22·34쪽"),
    *(rule for rule in RULES if rule.circuit not in {"switched_supply", "idle_switch", "idle_valve"}),
)

START_SIGNALS = {
    "engine_running_before", "engine_running_after", "start_attempted", "crankshaft_rotated_during_start",
    "lh30_high", "key50_source_ok", "inhibitor_input_ok", "inhibitor_output_ok", "starter_terminal50_ok",
    "selector_p_or_n",
}

CHECKS = {
    "NO_CRANK": (
        ("배터리 공급과 독립적으로 확인한 키 START 출력부터 확인한다.", (START_PATH,)),
        ("기어 위치와 3/40 스위치 입력·출력, 스타터 50번을 순서대로 비교한다.", (AW_INTERLOCK, START_PATH)),
        ("스타터 50번이 관측되면 주전원·접지·작동 전류와 크랭크축 회전을 대조한다.", (START_PATH,)),
    ),
    "CRANK_NO_START": (
        ("크랭킹 때 LH·EZK 전원과 접지를 확인한다.", SUPPLY_EVIDENCE),
        ("EZK 10·23의 크랭크 입력과 EZK 17 → LH 1 회전 신호를 비교한다.",
         ("ez116k_175_raw_crank_interface", "wiring_1994_inter_ecu_links")),
        ("점화 명령과 실제 점화, 분사 명령과 인젝터 전원·전류·연료 압력을 각각 대조한다.",
         ("powerstage_command_and_delivery_evidence", "wiring_1994_na_system_relay", "wiring_1994_na_pump_relay")),
    ),
    "RUNNING_STALL": (
        ("키 RUN 상태와 ECU 전원·접지의 소실 시점을 확인한다.", SUPPLY_EVIDENCE),
        ("독립 회전이 이어진 구간에서 CPS·점화·분사·릴레이 신호의 소실 시각을 비교한다.",
         ("ez116k_175_raw_crank_interface", "wiring_1994_inter_ecu_links", "wiring_1994_na_system_relay")),
    ),
}
LABELS = {"NO_CRANK": "크랭크축이 돌지 않음", "CRANK_NO_START": "크랭킹은 되지만 시동 불발",
          "RUNNING_STALL": "운전 중 시동 꺼짐", "UNDETERMINED": "증상 분류 보류"}


def _starter_candidates(observations):
    selector = observations.get("selector_p_or_n")
    path = [observations.get(signal) for signal in (
        "key50_source_ok", "inhibitor_input_ok", "inhibitor_output_ok", "starter_terminal50_ok",
    )]
    if selector is False:
        issue = "SELECTOR_AND_START_OUTPUT_CONFLICT" if True in path[2:] else "INHIBIT_EXPECTED_OUTSIDE_P_N"
        return [], [issue]
    # A separately measured unexpected downstream voltage may be backfeed or a record mismatch.
    if any(state is False and True in path[index + 1:] for index, state in enumerate(path)):
        return [], ["START_PATH_OBSERVATIONS_CONFLICT"]
    issues = []
    if path[0] is None and True in path[1:]:
        issues.append("KEY50_SOURCE_UNVERIFIED")
    if selector is None and path[2] is False:
        issues.append("SELECTOR_POSITION_UNVERIFIED")
    return match_circuit_observations(observations, STARTER_RULES), issues


def analyze_driveability(record):
    """Interpret one episode. Mechanical rotation and key/gear states are independent annotations."""
    if not isinstance(record, dict):
        raise ValueError("driveability must be an object")
    capture, observations = record.get("capture", {}), record.get("observations", {})
    if not isinstance(capture, dict) or not isinstance(observations, dict):
        raise ValueError("driveability capture and observations must be objects")
    unknown = observations.keys() - (START_SIGNALS | SIGNALS | EXTRA_SIGNALS)
    if unknown:
        raise ValueError("unknown driveability observations: " + ", ".join(sorted(unknown)))
    if any(value is not None and type(value) is not bool for value in observations.values()):
        raise ValueError("driveability observations must be true, false, or null")
    provenance = record.get("provenance")
    if provenance not in ("synthetic", "recorded"):
        raise ValueError("driveability provenance must be synthetic or recorded")

    report = dict(symptom="UNDETERMINED", symptom_label=LABELS["UNDETERMINED"], status="NOT_TESTED",
                  issues=[], candidates=[], next_checks=[], input_provenance=provenance,
                  capture_evidence="SIMULATED" if provenance == "synthetic" else "UNVERIFIED",
                  target_applicability="UNVERIFIED", cause_confirmed=False, vehicle_connection_approved=False)
    if record.get("profile") != target_profile():
        report["issues"] = ["TARGET_PROFILE_MISMATCH"]
        return report
    if "lh30_high" in observations:
        report["lh30_shared_node_high"] = observations["lh30_high"]
    report["issues"] = [reason for field, reason in (
        ("history_complete", "CAPTURE_HISTORY_UNVERIFIED"), ("common_timebase", "TIMEBASE_UNVERIFIED"),
        ("observation_window_verified", "OBSERVATION_WINDOW_UNVERIFIED"),
    ) if capture.get(field) is not True]
    if report["issues"]:
        return report

    before, after, start, rotated = (observations.get(name) for name in (
        "engine_running_before", "engine_running_after", "start_attempted", "crankshaft_rotated_during_start",
    ))
    events = record.get("events")
    key_event = isinstance(events, dict) and "key_in_run" in events
    if after is True:
        report.update(status="OUT_OF_SCOPE", issues=["ENGINE_RUNNING_AFTER_EPISODE"])
        return report
    if before is False and start is True and after is False and rotated is not None:
        symptom = "CRANK_NO_START" if rotated else "NO_CRANK"
    elif before is True and start is False and after is False:
        if rotated is not None:
            report["issues"] = ["MIXED_START_AND_RUN_OBSERVATIONS"]
            return report
        if observations.get("key_in_run") is not True and not key_event:
            report["issues"] = ["KEY_RUN_UNVERIFIED_OR_OFF"]
            return report
        symptom = "RUNNING_STALL"
    else:
        report["issues"] = ["EPISODE_STATE_OR_INDEPENDENT_ROTATION_UNVERIFIED"]
        return report

    report.update(symptom=symptom, symptom_label=LABELS[symptom], next_checks=[
        {"check": check, "evidence_ids": list(evidence)} for check, evidence in CHECKS[symptom]
    ])
    if symptom == "RUNNING_STALL":
        fields = SIGNALS | EXTRA_SIGNALS if "events" in record else SIGNALS
        stall_record = {name: record[name] for name in ("events", "cps_capture") if name in record}
        stall_record.update(capture=capture,
                            observations={signal: observations[signal] for signal in fields & observations.keys()})
        report.update(analyze_stall(stall_record))
        if report["status"] == "KEY_OFF":
            report.update(symptom="KEY_OFF", symptom_label="키 OFF 관측", next_checks=[])
        elif key_event:
            chronology = report["chronology"]
            leads = chronology["lead_events"]
            if not leads or "key_in_run" in leads or chronology["context"]["key_in_run"] is not True:
                report.update(symptom="UNDETERMINED", symptom_label=LABELS["UNDETERMINED"],
                              issues=[*report["issues"], "KEY_RUN_AT_LOSS_UNVERIFIED"],
                              candidates=[], next_checks=[])
        return report

    if symptom == "NO_CRANK":
        candidates, issues = _starter_candidates(observations)
    else:
        rules = (BATTERY_RULE,) if observations.get("battery_supply_ok") is False else CRANKING_RULES
        candidates, issues = match_circuit_observations(observations, rules), []
    report.update(candidates=candidates, issues=issues, status="SUSPECTED" if candidates else "INCONCLUSIVE")
    return report
