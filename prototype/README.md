# Volvo 940 오프라인 진단 프로토타입

저장된 JSON에서 점멸 코드와 파형을 해석하고 크랭크 타이밍, 분사 폭, 차속 펄스, 정비 관측을 정리한다. 저장소 루트에서 실행한다. Python 3.10 이상과 표준 라이브러리가 필요하다.

```sh
python3 prototype/offline_extensions.py prototype/example.json
python3 -m unittest discover -s prototype -p 'test_*.py'
```

예제는 합성 기록이다. 점멸 해독 결과는 `111`이고, 분사 펄스 2개의 폭은 각각 2,000 μs다. 차속과 연료량은 해당 보정값을 제공한 경우에만 산출한다.

| 입력 | 사용 조건 |
| --- | --- |
| `manual_edge_decodes`, `manual_voltage_decodes` | 단일 응답의 시작·끝을 구분한 기록과 계측기의 타이밍 범위를 입력한다. 논리 에지는 활성 상태를 1로 정규화한다. 전압 샘플에는 극성, 히스테리시스 기준과 최대 간격을 지정한다. |
| `edges`, `meta`, `tick_us`, `ppr`, `pattern_verified` | 크랭크 간격 모델은 한 종류의 누락 치형 간격을 가정한다. 회전수 추정에는 패턴 확인과 완전한 무손실 상태 이력이 필요하다. |
| `trip_capture` | 마이크로초 시각, 분사 신호의 활성 로우 에지와 VSS 상승 에지를 입력한다. 유량과 거리 보정은 별도의 확인 플래그가 필요하다. |
| `manual_codes`, `manual_workflows`, `manual_branches` | TP31361/1의 240 B230F 진단 절과 도구의 관측 해석을 오프라인으로 조회한다. `manual_codes`의 `mode`는 기본값 1이며, `mode: 2`로 입력한 항목은 `input_confirmations`에 표시된다. |
| `manual_dtc_scans` | 각 DTM1 조회에서 판독한 코드 문자열을 한 배열에 넣는다. 예를 들어 `[["213", "121", "213"]]`은 첫 코드가 다시 나온 한 회차를 뜻한다. |

`manual_edge_decodes`와 `manual_voltage_decodes`는 모드별 코드 뜻과 출처를 제공한다. 선언한 모드에서 대응표가 없는 코드의 상태는 `DECODED_UNMAPPED`다. 전압 디코더는 최대 샘플 간격만큼의 시간 오차를 적용한 결과가 입력 타이밍 범위 안에 들어와야 코드를 반환한다. `124`는 A2 DTM2의 자동변속기 공회전 보상 입력 확인에 해당한다. 940의 935·175에서 같은 응답을 받는지와 신호의 전기적 한계는 미확인이다. [Volvo TP31361/1 인쇄 26–31쪽](https://github.com/redblockpowered/lh-jetronic/blob/18cd59919784a22df038236d8d6df50f1b328944/oddities/LH2.4%20Fault%20Tracing.pdf)

`virtual_elm.py`는 직접 입력한 값에 응답하는 읽기 전용 ELM 형식 파서다. 통신 포트와 실차 장치 연결은 구현 범위 밖이다. [전기 검토와 시동 꺼짐 분석](../docs/DIAGNOSTIC_SOURCE_REVIEW.md#시동이-꺼지기-직전의-회로-판정)

## A6 점멸 기록과 점화 OFF 활동

```sh
python3 prototype/offline_extensions.py capture.json
```

최상위 `diagnostic_capture`에 `socket: "A6"`, `trigger_us`, `pre_us`, `post_us`와 [공통 캡처 재생 형식](../docs/CODEX_MASTER_INTEGRATION.md#오프라인-명령)의 `capture`를 넣는다. `capture.raw.max_gap_us`는 기록 장치의 샘플 간격 상한이다. 각 `raw.samples` 행은 순번과 마이크로초 시각, 불리언 `values.dlc_active` 및 `values.ignition_on`을 가진다. 점화 상태는 DLC 신호와 독립적으로 확인하고 `ignition_state_verified`와 `signal_verified`로 각각의 검증 상태를 표시한다.

분석 결과는 원시 샘플 행과 점화 상태 시간축을 제공한다. 점화 ON→OFF를 관측하면 두 샘플 사이의 전환 시각 범위와 OFF 중 LED 활성 샘플을 요약한다. 연속성과 두 신호가 확인되고 전체 구간에서 점화 ON이 유지되면 점멸 프레임도 검토할 수 있다. 이를 요청하려면 `mode: 1`, `response_window_verified: true`, `timing`을 함께 지정한다. `timing`에는 계측 조건에서 정한 양의 마이크로초 정수 `pulse_min_us`·`pulse_max_us`, `intra_min_us`·`intra_max_us`, `group_min_us`·`group_max_us`가 필요하다. 점화 OFF가 포함되거나 품질 조건이 부족한 구간은 코드 후보를 반환하지 않는다. `FRAME_CANDIDATE`는 펄스를 세 자리로 묶을 수 있다는 결과이며 대상 EZK의 DTC 의미는 미검증이다. DTM2 진입 때의 빠른 점멸도 문헌에 나오므로 DTM1 응답 문맥을 따로 확인한다. [Volvo 240 진단 매뉴얼 CB4–CB5](https://charm.li/Volvo/1990/240%20L4-2.3L%20SOHC%20VIN%2088%20B230F/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Reading%20and%20Clearing%20Diagnostic%20Trouble%20Codes/Without%20Scan%20Tool/)

1990년 12월 미국·캐나다용 240·245 회보는 점화를 끈 후 관성 회전 중 발생할 수 있는 소켓 6의 연속 점멸을 발전기 계자 권선 간섭으로 설명한다. 저장 자료의 OFF 활동만으로는 같은 현상이나 발전기 원인을 확정할 수 없다. 1994 940 적용성은 미검증이다. [Volvo SB 200-28-202 인쇄 1쪽](https://github.com/redblockpowered/lh-jetronic/blob/18cd59919784a22df038236d8d6df50f1b328944/oddities/ezk%20diagnostic%20led%20failure%20fix.pdf#page=1)

## 시동 증상 분류와 TPS 검토

```sh
python3 prototype/offline_extensions.py examples/driveability_synthetic.json
```

`driveability`는 대상 B230FB/AW 프로파일과 한 사건의 저장된 관측을 받아 증상, 점검 순서, 회로 후보와 보류 사유를 반환한다. 전체 구간을 기록한 공통 시계와 관측값 검토가 필요하다. 관측이 없으면 `null` 또는 생략을 사용한다. 합성 예제에서는 키 START 중 P/N으로 확인했지만 3/40 입력에 있는 전압이 출력에서 사라져 스위치 주변 경로를 후보로 표시한다. [합성 예제](../examples/driveability_synthetic.json)

| 증상 | 분류에 필요한 관측 |
| --- | --- |
| 크랭크축이 돌지 않음 | 엔진 정지 상태에서 시동을 시도했고, 그 구간의 크랭크축 회전 부재를 독립적으로 관측했다. |
| 크랭킹은 되지만 시동 불발 | 엔진 정지 상태에서 크랭크축이 도는 것을 관측했고, 시동 시도 끝에 자체 운전으로 이어지지 않았다. |
| 운전 중 시동 꺼짐 | 운전하던 엔진이 독립적으로 확인한 키 RUN 상태에서 꺼졌다. 기존 시동 꺼짐 분석에 `events`와 회전·시각 정보를 넘겨 신호 소실 순서를 확인한다. |

`start_attempted`는 키 조작을 별도로 관측한 값이다. `crankshaft_rotated_during_start`는 스타터 제어선이나 ECU RPM 에지와 독립적인 관측으로 입력한다. LH 30의 관측값은 공유 노드의 상태로 보고한다. `key50_source_ok`, `selector_p_or_n`, `inhibitor_input_ok`, `inhibitor_output_ok`, `starter_terminal50_ok`에는 각각 확인한 항목만 넣는다. `observations.key_in_run`은 증상 시점의 RUN 관측이고, `events.key_in_run`은 별도로 관측한 RUN에서 OFF로의 전환이다. 전환이 첫 사건이면 키 OFF로 표시하고, 다른 신호 소실과 시각이 겹치면 분류를 보류한다. 릴레이 출력과 후속 신호의 순서 대조에는 `events`가 필요하다. [시동과 P/N 근거](../docs/DIAGNOSTIC_SOURCE_REVIEW.md#시동이-꺼지기-직전의-회로-판정)

같은 JSON의 `component_research.tps`는 저장된 LH 2·EZK 7 공회전 스위치 전압을 각각 LH 5·EZK 20 기준으로 검토한다. 기존 `channels` 입력의 EB 비교는 전원과 기록 무결성, 두 기준점, 교정, 불확실성 및 동시 기록을 확인한다. 한 전압 구간이 1.2 V보다 높고 다른 구간이 낮으면 불일치를 표시한다. 어느 구간이든 경계를 포함하면 보류한다. 불일치 후보는 조사 방향에 참고하며 시동 원인 판정을 바꾸지 않는다. LH 3 전부하는 원시 전압 관측으로 제한된다. [TPS 문헌·정적 연구](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/blob/a69ae0dad9a9d52d9d3674f62a3a2cdc12cbdcd2/docs/TPS_RESEARCH.md)

EA는 `component_research.tps.running_test_entry`로 요청한다. `tps`에서 전원과 기록 무결성을 확인한 뒤, 진입 기록에 `entry_verified`, `alignment_verified`, `timestamp_us`와 `lh` 측정을 넣는다. `lh`는 같은 마이크로초 시각과 기준점 `LH 5`, `reference_verified`, `calibration_verified`, `voltage_v`, `uncertainty_v`가 필요하다. EA만 평가할 경우 `channels`를 생략할 수 있다.

`running_test_entry` 결과는 진입 시 LH 2 전압의 불확실성 범위 전체가 1.2 V보다 높으면 `CONDITION_MET`, 전체가 낮으면 `CONDITION_NOT_MET`다. 범위가 경계에 닿거나 시각 정렬을 확인하지 못하면 `NOT_EVALUABLE`이다. 합성 예제에서 EA는 진입 순간의 1.45 ± 0.03 V로 `CONDITION_MET`를, EB는 별도 동시 기록의 약 0.1 V 두 채널로 `AGREE`를 반환한다. 두 결과는 역사 문헌에 따른 저장 자료의 비교다. 실제 VST 메시지 저장과 대상 ECU의 임계값은 미검증이다. [합성 입력](../examples/driveability_synthetic.json) · [TP32053/1 EA·EB, 인쇄 17–18쪽](https://ozvolvo.org/archive/?book=d229ebbd15) · [240 비교 자료 TA·TB](https://www.240.se/litteratur/tp32134.pdf#page=195)

`eb3_service_reference`에는 키 ON 상태에서 EZ116K를 측정 박스에 연결해 EZK 7–20 사이를 측정한 문헌 지시값이 있다. 공회전 접점 닫힘은 약 0 V, 열림은 약 12 V다. 이 근사값의 대상 차량 적용성은 미확인이다. [TP32053/1 EB3, 인쇄 19쪽](https://ozvolvo.org/archive/?book=d229ebbd15)

## ECT 전압 기록 검토

```sh
python3 prototype/component_research.py examples/component_research_synthetic.json
python3 sensor_reference.py --spec ect
```

`component_research.ect_capture`에 센서가 연결된 상태에서 저장된 전압을 넘긴다. 기존 [캡처 재생 형식](../docs/CODEX_MASTER_INTEGRATION.md#오프라인-명령)의 `capture`와 `trigger_us`, `pre_us`, `post_us`를 사용한다. `sensor_connected`를 명시하고 `channels`에는 관측한 `lh`, `ezk` 또는 둘 다를 지정한다. LH 13은 `ect_lh_v`와 기준점 `LH 5`, EZK 2는 `ect_ezk_v`와 기준점 `EZK 20`을 사용한다. 각 채널에 계측자가 확인한 `reference_verified`, `calibration_verified`, `uncertainty_v`가 필요하다. [합성 입력 예제](../examples/component_research_synthetic.json)

충분한 공통 시계 기록과 계측자가 지정한 `raw.max_gap_us`가 있으면 채널마다 시작·끝·최소·최대 전압과 불확실성을 표시한다. 리셋, 시각 단절, 샘플 손실, 포화가 있으면 요약을 보류한다. 한 채널의 기준점 또는 전압값만 빠졌으면 다른 채널의 검토 결과는 유지한다. 샘플 간격 한계는 기록 품질 조건이다.

ECT R12의 역사적 A2 `1-2-3`·A6 `2-2-4`, 별도 계기판 센서 후보, LH935·EZK175 정적 자료의 범위를 기술규격 DB에 반영했다. 입력 전압의 온도 환산과 두 ECU의 전압 비교 판정에는 대상 전달 특성이 필요하다. 분리 센서의 저항은 기존 `component_research.ect`에서 소자별로 대조한다. [R12 근거](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/blob/0dbe0caa6c7da22b27aaf288e17d71cb52d66eec/docs/ECT_EVIDENCE.md) · [R12 미검증 항목](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/blob/0dbe0caa6c7da22b27aaf288e17d71cb52d66eec/research/ect/UNRESOLVED.md)

## 선택 입력

`--specs /경로/기준.json`을 지정하면 측정값을 별도 기준과 대조한다. 파일은 `profile` 객체와 `specs` 배열로 구성한다. 각 행에 `id`, `part`, `unit`, `conditions`를 두고 `minimum`·`maximum` 중 하나 이상 또는 `nominal`을 지정한다. 기록의 `inspections` 배열에는 `spec_id`, `value`, `unit`, `conditions`, `profile`, `part`, `uncertainty`를 넣는다. 기준의 출처와 차량 적용성 확인은 자료 제공자의 몫이다.

```sh
python3 prototype/rom_reference.py /경로/이미지.bin /경로/비교.bin --offsets /경로/오프셋.json
python3 prototype/offline_extensions.py prototype/example.json --rom /경로/이미지.bin --rom-offsets /경로/오프셋.json
```

오프셋 파일은 이름을 0부터 세는 바이트 위치에 연결하는 JSON 객체다. 첫 번째 명령은 32 KiB 이미지의 해시와 바이트 차이를 조회한다. 두 번째 명령은 제공한 테이블 위치에서 후보 수식을 적용한다. 지원 테이블 이름은 코드의 `TABLE_LENGTHS`에 있으며 `rom935_adc_index`는 선택 입력이다. 파일 형식 검사를 통과해도 ECU 식별, 체크섬, 온도축 및 물리 단위는 미확인이다. 프로젝트에 바이너리나 차량 계측 원본을 넣을 필요 없이 파일 경로로 분석할 수 있다. [후보 수식](rom935_data.py)
