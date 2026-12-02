# Volvo 940 기술규격

대상은 1994 Volvo 940 GL B230FB/AW, LH 2.4 Bosch 0280000935, EZ116K Bosch 0227400175다. 차량·ECU·센서·액추에이터·VST·배선·입력 안전의 16개 파일을 같은 형식으로 관리한다.

```sh
python3 sensor_reference.py --list-specs
python3 sensor_reference.py --spec cps
python3 sensor_reference.py --spec electrical_safety
python3 sensor_reference.py --signal crank
```

프로젝트 코드에서는 `from specifications import load_domain` 후 `load_domain("cps")`로 같은 기록을 읽을 수 있다.

## 레코드 형식

| 필드 | 용도 |
| --- | --- |
| `id` | 규격 도메인 접두사가 붙은 고유 식별자 |
| `value`, `unit` | 문헌에서 확인한 수치·범위·회로 경로 등과 단위. 값이 미확인이면 `null` |
| `conditions` | 적용 차종·시스템과 운전·측정 조건. 측정 위치나 계측 방법이 필요하면 함께 기록 |
| `source` | 문서·관측의 이름과 쪽·절. 확보한 경우 링크 및 파일 해시나 판본 포함 |
| `verification.status` | 그 기록의 근거 상태. 원문 확인은 `CONFIRMED`, 계산은 `CALCULATED`, 합성 시험은 `SIMULATED` |
| `verification.target_status` | 대상 차량에서 그 값이 적용되는지의 확인 상태. 대상의 벤치·실차 결과에만 `BENCH_VERIFIED`·`VEHICLE_VERIFIED`를 사용 |

예를 들어 TP32053/1은 크랭킹 때 EZK 10번과 23번 사이를 볼트미터로 확인한다. TP32134/1의 공회전 값은 측정 조건과 기준 단자가 다르다. 각 기록의 조건과 상태를 묶어서 읽어야 하며, 현재 카탈로그는 문헌 값으로 CPS나 MAF의 자동 합격·불합격을 판정하지 않는다.

기존 센서 조회에 나온 문헌·도면 관측 53건은 해당 도메인의 `sensor_lookup` 레코드에 들어 있다. `--signal`은 기존 JSON 출력 구조를 유지한다. 프로젝트의 로컬 조사 SQLite가 있거나 `--db`를 지정하면 그 SQLite를 읽기 전용으로 조회한다. `--vst-report`는 이전 연구보고서에 수록된 시점의 명세를 그대로 제공한다.
