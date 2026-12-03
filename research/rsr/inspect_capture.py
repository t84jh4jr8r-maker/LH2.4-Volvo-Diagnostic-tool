"""Display connector observations from one synthetic capture in Korean."""
import argparse
import gzip
import json
from pathlib import Path

from .waveform import POSSIBLE_SUPPLY_DROP, SUPPLY_DROP, analyze

MESSAGES = {
    SUPPLY_DROP: "분사와 동기인 전원 경로 전압 강하. 접점·소켓·직렬 배선 후보",
    POSSIBLE_SUPPLY_DROP: "분사와 함께 반복되는 전압 강하. 전원 경로 추가 확인 후보",
    "lh9_low_with_lh21_low": "LH 21 저전압 중 LH 9 공급 저하. 해당 프로파일의 공급·제어·접지 경로 후보",
    "pump_control_voltage_high": "LH 20 제어 단자 전압 상승. 펌프 전류와 압력은 미관측",
    "ignition_low_or_key_off": "LH 35 저전압. 키 OFF 또는 점화 스위치 공급 저하",
    "system_request_released": "LH 21 제어 단자 전압 상승",
    "reference_shift": "LH 5와 LH 17 사이 전위 변화",
}

REASONS = {
    "profile_or_calibration": "프로파일 또는 교정 불일치",
    "incomplete_window": "관측 창 누락",
    "sequence_or_clock": "순번 또는 시각 불연속",
    "reset_validity_saturation_or_crc": "리셋·유효성·포화·CRC 확인 필요",
    "adc_code": "ADC 코드 범위 오류",
    "changing_operating_or_reference_state": "운전 상태 또는 기준 접지 변화",
    "unqualified_supply": "공급 전압 조건 부족",
    "rotation_signal_unqualified": "D1 회전 신호 부족",
    "turbo_rsr_inference_locked": "터보 RSR 추론 잠금",
    "insufficient_qualified_pulses": "비교 가능한 LH 18 펄스 부족",
}


def render(raw):
    result = analyze(raw)
    head = raw.get("header") if isinstance(raw,dict) else None
    profile = head.get("profile") if isinstance(head,dict) else None
    lines = ["합성 파형 연구 · 실차 적용 잠금", f"시험 프로파일 {profile or '미확인'}"]
    if result["status"]=="INSUFFICIENT_DATA":
        reason = REASONS.get(result["reason"],"입력 확인 필요")
        lines.append(f"판정 자료 부족 · {reason}")
    else:
        lines.append(f"관측 창 평가 · 비교 가능 펄스 {len(result['pulses'])}개")
    for event in result["findings"]:
        a,b = event["interval_us"]
        lo,hi = event["buffer_seq"]
        lines.append(f"{a}–{b} µs (±{event['uncertainty_us']} µs), "
                     f"샘플 {lo}–{hi} · {MESSAGES[event['kind']]}")
    return "\n".join(lines)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture",type=Path)
    args = parser.parse_args()
    data = args.capture.read_bytes()
    if args.capture.suffix==".gz":
        data = gzip.decompress(data)
    print(render(json.loads(data)))
