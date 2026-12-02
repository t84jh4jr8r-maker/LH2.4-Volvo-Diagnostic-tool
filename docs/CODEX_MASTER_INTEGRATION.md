# 통합 연구 명세 반영 기록

`Volvo940_Codex.txt`의 270행을 현재 코드·규격 카탈로그·정비 자료와 대조했다. 원본 SHA-256은 `64cc53da42dc22b5948827ce2ea29485893e6e597ae3cad297661e0626add943`다. 대조 기준 커밋은 `ef61070`이다. 사양 적용 대상은 1994 Volvo 940 GL B230FB/AW와 Bosch LH 0280000935, EZK 0227400175다.

## 구현 대조

| 명세 항목 | 기존 구조 | 반영 결과 |
| --- | --- | --- |
| 출처 레지스트리와 적용성 | 16개 분야의 카탈로그와 근거·대상 검증 상태 | 원문 대조로 확인한 도구·카세트·정적 관찰과 DTM2 코드를 기존 카탈로그에 추가했다. 53건의 기존 센서 조회와 이전 VST 보고서 출력을 유지했다. |
| 935·175 기능 지원 | VST 문헌 보고서의 계열 지원과 미확인 상태 | `--capabilities`에서 두 ECU의 소켓·단자, 문헌 근거 ID, 대상 지원 상태와 현재 소프트웨어의 실행 상태를 확인한다. 실차 연결·GPIO 직결·능동 명령·DTC 삭제는 차단 상태다. |
| 원신호·파생값·기록 재생 | 기존 호스트 무결성 검사와 합성 RSR 파형 재생 | 기존 파일에서 기준 시각 전후를 선택하는 오프라인 재생기를 추가했다. 원시 샘플의 순서와 값을 보존하며 필터 버전·지연과 품질은 별도로 표시한다. |
| 점멸 해독 | 기존 그룹·에지·전압 해독기와 역사적 후보 표 | 기존 경로에 DTM 문맥과 읽기 주기 검증을 보강했다. 입력 조건은 기록과 호출자가 제공하며 240 문헌 시간을 대상 임계값으로 쓰지 않는다. |
| 시동 꺼짐 | 동시 관측 규칙, 개별 CPS 파형 분석, 합성 RSR 사건 순서 | 사건의 시각 불확실성을 명시해 전원·접지·CPS·공급 경로의 선행 후보를 표시한다. 관찰 이력이 부족하거나 시각 범위가 겹치면 보류하며 정상 키 OFF는 독립 증거가 필요하다. |
| 채널 요구사항과 FMEA | 전압·부하·대역폭·절연의 공통 요구사항과 RSR 시뮬레이션 | `--channel-safety`에 회로도 기준 채널 후보 31개와 검증 미완료 필드를 제공한다. FMEA 위험 후보 13개는 전기 안전 카탈로그에서 조회한다. |
| VST 화면과 연결 | 문헌 채널 조회, Nano 독립 모니터, 오프라인 도구 | 재생 및 지원 상태는 JSON으로 제공한다. 통합 VST 화면, 보드의 연속 수집과 프리트리거 저장, 차량과의 A2·A6 통신은 별도 개발·검증이 남아 있다. |

## 오프라인 명령

```sh
python3 sensor_reference.py --capabilities
python3 sensor_reference.py --channel-safety
python3 sensor_reference.py --spec vst
python3 capture_replay.py recording.json --trigger-us 100 --pre-us 10 --post-us 10
python3 stall_trace.py stall.json
```

재생 입력에는 출처 표시 `provenance`(`synthetic` 또는 `measured`), `common_timebase`, `history_complete`, `raw.samples`를 넣는다. 각 샘플은 `seq`, `timestamp_us`, 채널별 `values`를 가진다. 필요하면 각 스트림에 `expected_channels`와 `max_gap_us`를 지정한다. 누락·포화·리셋·순번 역행 등의 품질 문제를 표시한다. `derived`의 이름별 스트림은 `processing_version`과 `processing_delay_us`를 요구하며, 원신호와 독립적으로 보존한다. `measured` 표시는 제출자가 붙인 출처이며 대상 검증에 해당하지 않는다.

시동 꺼짐의 시각 순서를 검토하려면 기존 입력에 `events`를 추가한다. 후보를 좁히려면 해당 사건이 뒤따르는 관련 손실보다 엄격히 앞서고, 관측 창과 독립 회전 기록이 유효해야 한다. 아래 예에서는 LH 35와 EZK 6의 시각이 겹쳐 두 전원의 세부 순서를 확정할 수 없지만, 같은 RUN 공급 경로 후보는 후속 점화 및 분사 신호 소실보다 앞선다.

```json
{
  "capture": {
    "history_complete": true, "common_timebase": true,
    "observation_end_us": 500, "independent_rotation_through_us": 700,
    "uncertainty_us": 10
  },
  "observations": {
    "battery_supply_ok": true, "key_in_run": true, "injection_expected": true
  },
  "events": {
    "lh35_ok": {"interval_us": [198, 202], "valid": true, "clipped": false, "gap_free": true},
    "ezk6_ok": {"interval_us": [199, 203], "valid": true, "clipped": false, "gap_free": true},
    "ezk16_ok": {"interval_us": [310, 315], "valid": true, "clipped": false, "gap_free": true},
    "lh18_pulses_ok": {"interval_us": [320, 330], "valid": true, "clipped": false, "gap_free": true}
  }
}
```

각 이벤트는 확인한 신호 소실 한 건이다. 닫힌 `interval_us` 대신 `t_us`와 `uncertainty_us`를 입력할 수 있다. 구간 경계에는 샘플 간격, 채널 정렬, 필터 지연의 불확실성을 반영한다. `key_in_run` 사건은 별도로 관측한 키 OFF를 뜻한다. CPS 후보에는 별도로 검토한 `cps_at_ezk_ok`가 필요하다. 재생기는 시간 창을 선택하고 신호 소실 주석은 관측에 근거해 따로 작성한다. 점멸 읽기 주기 예제는 프로토타입 문서에 있다. [점멸 해독](../prototype/README.md)

## 출처 추적

| 명세 ID | 확인 범위와 코드·데이터 연결 |
| --- | --- |
| S01 | Volvo SM 23-211 전체 4쪽. ECU 어댑터 기반 Monitor와 저장, Running Test 우선순위는 `vst_monitor_historical_acquisition`, `vst_running_test_historical`을 사용한다. [원문 대조](DIAGNOSTIC_SOURCE_REVIEW.md#volvo-서비스-게시판-200-2-23-211) |
| S02 | Volvo SM 28-209 인쇄 3쪽. 200 시리즈 적용표의 어댑터·측정 박스 5개와 family 5 카세트 6종의 품번·언어를 `vst_inline_adapters_and_measurement_box_parts`, `vst_inline_cassette_family_5_languages`에 기록했다. [원문](https://www.240.se/litteratur/sm28-209.pdf#page=3) |
| S03 | Volvo 1993 SB 28-111 Overview·Connection·A1–E1. OBD 카세트·리드와 메뉴 단서를 `vst_obd_dtc_cassette_and_lead`, `vst_obd_dtc_cassette_menu_reference`에 추가했다. PROM 정보 표시와 전원 투입 후 자체 점검은 서로 다른 경로다. 935/175 고속 지원은 미확인이다. [메뉴 절](https://charm.li/Volvo/1991/240%20L4-2.3L%20SOHC%20VIN%2088%20B230F/Repair%20and%20Diagnosis/Technical%20Service%20Bulletins/All%20Technical%20Service%20Bulletins/Scan%20Tool%20-%20Usage%20During%20Trouble%20Code%20Diagnostics/Scan%20Tool%20Display%20Information/) |
| S04 | Volvo의 진단 통신 발전사를 `vst_historical_diagnostic_generations`에 기록했다. 1988년 도입 설명과 Scan Tool의 MY1989 표현에는 각 문헌의 문맥을 붙였다. [발전사와 출처](../specifications/vst.json) |
| S05 | TP31361/1 인쇄 24–31쪽의 조작·점멸 참고는 기존 항목을 유지했다. 인쇄 39–40쪽 E4의 정적 전압 및 연속성 관찰을 `vst_lh_flash_historical_static_voltage`, `vst_lh_flash_historical_static_continuity`로 추가했다. 대상 풀업, 싱크 전류, 수신 임계와 과도 한계는 미확인이다. [TP31361/1](https://github.com/redblockpowered/lh-jetronic/blob/18cd59919784a22df038236d8d6df50f1b328944/oddities/LH2.4%20Fault%20Tracing.pdf) |
| S06 | TP32134/1 인쇄 26쪽의 DTC·증상·단자 검사를 `vst_tp32134_historical_fault_tracing_flow`에 추가했다. [원문](https://www.240.se/litteratur/tp32134.pdf#page=28) |
| S07 | 2차 자료의 DTM2 단서를 TP31361/1 29–31쪽 A9–A13과 TP32134/1 23쪽에서 대조했다. A2의 AW 보상·A/C·RPM·TPS 여섯 응답은 `aw_transmission_historical_a2_dtm2_inputs`에 기록했다. DTM1 고장코드는 별도 문맥이다. [AW 규격](../specifications/aw_transmission.json) |
| S08 | 700/900 SB 28-914 1995년판이 1994년판을 대체한다. VST 입력의 필터·핀 재배열과 측정 박스의 핀 순서 보존은 기존 항목에 출처를 추가했다. 이번 기록에서 내부 회로·전달함수는 미확인이다. [기존 원문 대조](DIAGNOSTIC_SOURCE_REVIEW.md#volvo-서비스-게시판-sb-28-914) |
| S09 | 1993 940 B230FD의 RA. General을 대조해 `vst_running_test_b230fd_low_speed_limits`에 우선순위와 저속 기록 제외 조건을 남겼다. 정확한 RPM 하한은 미확인이다. 도구의 과거 동시 공급 소실 가정은 새 시동 꺼짐 판정에 쓰지 않는다. [RA. General](https://lemon-manuals.org.ua/Volvo/1993/940%20L4-2320cc%202.3L%20SOHC%20VIN%2083%20B230FD/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Scan%20Tool%20Testing%20and%20Procedures/R.%20Running%20Test/RA.%20General/) |
| S10 | Bosch 적용표 D154의 1991–1995 B230F ECU·MAF 비교는 기존 MAF 검토에 있다. 나머지 품목은 원문 재확인이 남아 있으며 `vehicle_b230fb_master_bosch_d154_lead`에 추적 상태를 기록했다. B230FB 장착품과 유량·저항·전기 허용 한계는 별도 근거가 필요하다. [Bosch 카탈로그](https://vaglinks.com/Docs/Catalogues/Bosch.com_Vehicle_Component_Applications.pdf) |
| S11 | Samstag Sales의 실물·구성 목록에서 본체 표기와 가이드의 존재를 대조했다. `vst_historical_vst_kit_identifiers`, `vst_historical_vst_kit_guide_materials` 참조. 판매 설명의 계열 번호에는 판본 확정에 필요한 접미사가 빠져 있다. [목록](https://www.samstagsales.com/Volvo_System_Tester.htm) |
| S12 | SP 031412는 SB 28-914의 참고 문서로 확인했다. 본문은 미확보이고 `vst_breakout_box_reference_guide`에서 그 상태를 조회할 수 있다. [SB 28-914 대조](DIAGNOSTIC_SOURCE_REVIEW.md#volvo-서비스-게시판-sb-28-914) |
| S13 | 1993 940 B230FD의 Volvo 서비스 절 CA1–CA5를 `vst_diagnostic_key_service_section`에 연결했다. 별도 Diagnostic Key 사용자 매뉴얼 본문은 미확보다. [CA. Volvo Diagnostic Key Scan Tool](https://lemon-manuals.org.ua/Volvo/1993/940%20L4-2320cc%202.3L%20SOHC%20VIN%2083%20B230FD/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Reading%20and%20Clearing%20Diagnostic%20Trouble%20Codes/CA.%20Volvo%20Diagnostic%20Key%20Scan%20Tool/) |
| S14 | 고정 복제본 커밋 `18cd599`의 파일 200개와 매니페스트의 크기·SHA-256을 대조했다. 193개 고유 해시이며 935의 3개 파일명은 2개의 이미지다. 175 보드 사진과 공용 XDF는 있으며 정확한 175 ROM은 미확보다. [고정 복제본](https://github.com/redblockpowered/lh-jetronic/tree/18cd59919784a22df038236d8d6df50f1b328944) |

문헌의 과거 조사 항목 비율은 진단기 개발 단계의 기준으로 사용하지 않는다. P0–P2의 VST 내부 결선·필터, family 5 ROM과 정상값, 935·175 대상 물리 계층과 확장 통신, 센서·입력 회로의 벤치 검증은 계속 추적한다. [VST 연구 백로그](VST_REPORT_01.md#남은-자료와-적용-상태) · [전기 설계 검토](BREAKOUT_ELECTRICAL_REVIEW.md)
