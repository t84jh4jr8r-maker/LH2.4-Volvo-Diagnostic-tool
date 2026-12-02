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
