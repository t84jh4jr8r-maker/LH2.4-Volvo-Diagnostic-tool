# Volvo 940 Digital Diagnostics Project

**1994년식 볼보 940을 위한 통합 디지털 진단·정비 플랫폼**

`Bosch LH 2.4` `EZ116K` `Reverse Engineering` `Virtual VST` `Digital Breakout Box` `Wiring Database`

**Development Status: Active Research & Development**

[한국어](#한국어) | [English](#english)

---

# 한국어

## 1. 프로젝트 소개

1990년대 자동차는 현대 자동차처럼 표준화된 OBD-II 진단 환경을 제공하지 않는다.

고장코드를 확인하려면 진단 소켓의 LED 점멸 횟수를 세어야 하고, 간헐적인 시동 꺼짐이나 전기 계통의 이상은 발생 당시의 상태를 기록하기 어렵다. 복잡한 전장 문제를 해결하려면 수많은 배선도와 정비지침서를 직접 대조해야 한다.

본 프로젝트는 이러한 한계를 극복하기 위해 시작되었다.

볼보의 순정 정비자료, 전장 회로도, Bosch ECU 펌웨어 분석, 센서 특성 연구 및 전기 신호 계측 기술을 하나의 진단 시스템으로 통합하는 것을 목표로 한다.

단순한 고장코드 판독기를 넘어, 자동차 내부에서 일어나는 현상을 관찰하고 기록하며 그 원인을 추적할 수 있는 플랫폼을 개발한다.

## 2. 개발 대상 차량

| 항목 | 사양 |
|---|---|
| 제조사 | Volvo |
| 모델 | 940 GL |
| 모델 연식 | 1994 |
| 엔진 | B230FB |
| 연료 분사 시스템 | Bosch LH-Jetronic 2.4 |
| 연료 ECU | Bosch 0 280 000 935 |
| 점화 시스템 | Bosch EZ116K |
| 점화 ECU | Bosch 0 227 400 175 |
| Volvo 점화 ECU 부품번호 | 3531648 |
| 변속기 | AW Automatic |
| 주요 배선도 | Volvo TP3904202 |

B230FT, B230FK 및 다른 LH2.4 ECU는 비교 연구 대상으로 활용할 수 있으나, 대상 차량과의 호환성이 검증되기 전까지 공식 지원 범위에 포함하지 않는다.

## 3. 주요 개발 영역

### Interactive Wiring Database

순정 배선도를 기계가 읽고 검색할 수 있는 구조화된 데이터로 변환한다.

- 부품 및 커넥터 검색
- ECU 단자별 연결 정보
- 퓨즈와 릴레이의 연결 관계 추적
- 배선 색상 및 접지점 검색
- 전원 공급 경로 분석
- 페이지 간 회로 연결 추적
- 특정 부품과 연결된 회로 하이라이트
- 공통 전원 및 접지에 의한 복합 고장 후보 분석

최종적으로 기존 종이 배선도를 인터랙티브 전장 회로 탐색 시스템으로 발전시킨다.

현재 TP3904202 구조화 및 교차 검증 작업이 진행되고 있으며, 전체 회로의 토폴로지 승인은 완료되지 않았다.

### Digital Breakout Box

ECU와 센서 사이에서 발생하는 전기 신호를 비침습적으로 관측하기 위한 하드웨어 및 소프트웨어 시스템이다.

연구 대상 신호:

- 엔진 회전수
- 크랭크 포지션 센서
- 흡입공기량 센서
- 냉각수 온도 센서
- 산소센서
- 스로틀 포지션 스위치
- 공회전 제어 밸브
- 인젝터 분사 신호
- 점화 관련 신호
- 연료펌프 릴레이
- 인젝터 전원 릴레이
- 배터리 및 충전 전압
- 차량 속도 신호
- 자동변속기 관련 입력
- 에어컨 요청 및 공회전 보상 입력

각 신호의 전압, 파형, 주기, 변화량 및 발생 순서를 분석한다.

대상 차량에 영향을 주지 않는 읽기 전용 계측을 원칙으로 한다.

### Virtual VST

과거 Volvo System Tester의 진단 기능을 현대적인 소프트웨어 환경에서 재현하기 위한 연구다.

- 순정 진단 소켓 분석
- LED 점멸 코드 자동 해독
- 진단 모드별 응답 분석
- 진단 코드 및 정비 절차 데이터베이스
- VST 통신규격 및 메시지 구조 연구
- 읽기 전용 진단 프로토콜 구현
- 오프라인 진단 에뮬레이션
- 현대적인 진단 인터페이스 개발

순정 VST의 모든 기능이 확보된 것은 아니며, 대상 ECU의 실제 통신규격 및 응답은 별도 검증이 필요하다.

### ECU Reverse Engineering

Bosch LH2.4 및 EZ116K의 내부 작동 원리를 이해하기 위한 정적·동적 분석 연구다.

주요 연구 대상:

- MCU 및 PCB 하드웨어 구조
- ROM 명령어와 메모리 구조
- 제어 흐름 및 함수 호출 관계
- 레지스터 및 내부 변수
- ADC와 센서 입력 처리
- 연료 분사 제어 로직
- 점화 제어 로직
- 냉간 시동 및 난기 보정
- 공회전 제어
- 노킹 감지 및 점화 보정
- 고장 감지 및 비상 운전 로직
- 진단 통신 처리
- ROM 데이터와 XDF 정의의 교차 검증

역설계 결과는 진단 알고리즘과 ECU 동작 해석의 정확도를 높이기 위한 자료로 사용한다.

비교 ECU에서 확인된 구조는 대상 935 ECU에 대한 직접적인 증거로 간주하지 않는다.

본 프로젝트는 ECU 튜닝, 맵 수정, 출력 향상 또는 ROM 변조를 목적으로 하지 않는다.

### Automotive Flight Recorder

자동차의 전기적 상태를 시간 순서대로 기록하는 블랙박스 시스템이다.

간헐적인 시동 꺼짐이나 주행 중 이상 증상이 발생했을 때, 사건 전후의 신호를 비교하여 고장 원인 후보를 좁힌다.

다음과 같은 상황을 구분하는 것을 목표로 한다.

- 스타터가 작동하지 않는 경우
- 크랭킹은 되지만 시동이 걸리지 않는 경우
- 운전 중 크랭크 신호가 소실되는 경우
- 인젝터 전원 공급이 중단되는 경우
- 릴레이 출력이 불안정한 경우
- 센서 신호가 순간적으로 끊기는 경우
- 차량 전원 또는 접지에 이상이 발생하는 경우

단순히 어떤 신호가 사라졌는지가 아니라, 어떤 신호가 먼저 사라졌는지를 분석한다.

### Digital Service Manual

순정 정비자료와 분석 결과를 통합한 검색형 기술 데이터베이스다.

- 센서별 측정 기준
- 부품번호
- ECU 핀 정보
- 측정 조건 및 기준 접지
- 진단 코드
- 정비 절차
- 배선도 참조 페이지
- 고장 원인 후보
- 자료의 출처 및 검증 상태

확인되지 않은 수치나 다른 차종의 정비 기준을 대상 차량에 임의 적용하지 않는다.

## 4. 목표 시스템 구조

```text
                 VOLVO 940
                     |
        +------------+------------+
        |                         |
  Digital Breakout Box        Virtual VST
        |                         |
        +------------+------------+
                     |
             Diagnostic Engine
                     |
     +---------------+---------------+
     |               |               |
 Wiring DB      ECU Analysis      Service DB
     |               |               |
     +---------------+---------------+
                     |
             User Interface
                     |
     +---------------+---------------+
     |               |               |
 Live Dashboard   Fault Trace    Data Replay
 Wiring Explorer  Service Guide  Trip Analysis
```

## 5. 최종 구현 목표

| 기능 | 설명 |
|---|---|
| Live Dashboard | 차량 상태 실시간 모니터링 |
| Virtual VST | 순정 진단기 기능의 읽기 전용 재현 |
| Wiring Explorer | 인터랙티브 배선도 |
| Flight Recorder | 고장 발생 전후 데이터 기록 |
| Fault Trace | 신호 변화에 따른 고장 원인 후보 추적 |
| Signal Analyzer | 전압 및 파형 분석 |
| ECU Logic Reference | 펌웨어 분석 기반 제어 로직 조회 |
| Sensor Reference | 센서 특성과 측정 기준 조회 |
| Virtual ELM | 현대식 진단 인터페이스와의 연동 연구 |
| Trip Computer | 보정된 차속·거리·연료 소비 분석 |
| Service Assistant | 정비 절차 및 점검 항목 조회 |
| Diagnostic Report | 측정 결과 및 진단 기록 보고서 |
| Data Replay | 저장된 주행 데이터 재생 및 비교 |

위 목록은 최종 개발 목표이며, 모든 기능이 현재 실차에서 작동한다는 의미는 아니다.

## 6. 현재 개발 현황

2026년 12월 5일 기준.

| 개발 분야 | 상태 |
|---|---|
| 순정 정비자료 수집 및 구조화 | 진행 중 |
| TP3904202 배선도 데이터베이스 | 구조화 및 교차 검증 진행 |
| 기술규격 데이터베이스 | 초기 구현 |
| 고장코드 오프라인 해독 | 프로토타입 확보 |
| 크랭크 신호 분석 | 프로토타입 확보 |
| 인젝터 펄스 분석 | 프로토타입 확보 |
| 주행 데이터 재생 | 프로토타입 확보 |
| 시동 꺼짐 사건 분석 | 프로토타입 확보 |
| 릴레이 이상 분석 | 합성 파형 연구 |
| 센서별 진단 알고리즘 | 연구 및 부분 구현 |
| LH2.4·EZ116K 역설계 | 연구 진행 |
| ECU PCB 구조 분석 | 비교 하드웨어 연구 |
| Virtual ELM | 오프라인 파서 확보 |
| VST 통신규격 | 연구 진행 |
| STM32 수집 펌웨어 | 초기 개발 |
| Arduino 수집 펌웨어 | 초기 개발 |
| 통합 진단 인터페이스 | 개발 예정 |
| 하드웨어 안전 검증 | 미완료 |
| 실차 연결 및 검증 | 미승인 |

일부 연구 및 구현 결과는 독립 개발 브랜치에 존재하며, 통합 브랜치에서의 검토와 회귀시험이 필요하다.

## 7. Repository Structure

| 경로 | 역할 |
|---|---|
| `docs/` | 기술문서 및 연구보고서 |
| `specifications/` | 구조화된 기술규격 |
| `prototype/` | 오프라인 진단 프로토타입 |
| `firmware/` | 신호 수집 펌웨어 연구 |
| `research/` | 독립 기술 연구 |
| `tests/` | 자동화 테스트 |
| `examples/` | 예제 및 합성 데이터 |
| `data/` | 분석용 데이터 |
| `checkpoint.py` | 개발 상태 및 이력 관리 |
| `sensor_reference.py` | 센서 및 기술규격 조회 |
| `stall_trace.py` | 시동 꺼짐 분석 |
| `capture_replay.py` | 데이터 재생 |
| `cps_voltage_audit.py` | 크랭크센서 전압 분석 |
| `source_audit.py` | 원본 자료 감사 |
| `archive_manifest_audit.py` | 파일 무결성 검사 |
| `AGENTS.md` | 개발 및 안전 지침 |
| `ROADMAP.md` | 14단계 개발 로드맵 |

비공개 원본 자료와 근거 데이터베이스는 공개 소스코드와 분리하여 관리한다.

## 8. 주요 연구 브랜치

- [TP3904202 Wiring Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/tp3904202-page-audit)
- [Driveability Diagnostics](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/driveability-offline)
- [VST Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/vst-r04-r09-review-20261204)
- [ECT Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/ect-b230fb)
- [TPS Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/tps-b230fb)
- [Knock & CPS Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/knock-cps-integration)
- [LH2.4 928 PCB Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/928-pcb-offline-semantics-20261205)
- [Research Consolidation](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/integration/research-consolidation-20261205)

## 9. Quick Start

Requirements:

- Python 3.10+
- Git
- SQLite
- pytest

기본 개발 브랜치의 저장소 루트에서 실행한다.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

기술규격 및 센서 정보 조회:

```bash
python3 sensor_reference.py --list-specs
python3 sensor_reference.py --spec cps
python3 sensor_reference.py --signal crank
python3 sensor_reference.py --capabilities
python3 sensor_reference.py --channel-safety
python3 sensor_reference.py --vst-report
```

오프라인 진단 예제:

```bash
python3 prototype/offline_extensions.py prototype/example.json
```

저장된 시동 꺼짐 기록 분석:

```bash
python3 stall_trace.py capture.json
```

자동화 테스트:

```bash
.venv/bin/python -m pytest -q tests
python3 -m unittest discover -s prototype -p 'test_*.py'
```

개발 체크포인트 조회:

```bash
python3 checkpoint.py list
python3 checkpoint.py history phase-1
```

RSR 합성 파형 연구 등 일부 기능에는 NumPy 및 ngspice가 추가로 필요하다.

세부 사용 방법:

- [오프라인 진단 프로토타입](prototype/README.md)
- [기술규격 데이터베이스](specifications/README.md)
- [수집 펌웨어](firmware/README.md)
- [전기 설계 검토](docs/BREAKOUT_ELECTRICAL_REVIEW.md)
- [인수인계 및 원본 감사](docs/HANDOFF_STATUS.md)

## 10. Evidence & Verification

모든 기술적 정보는 출처와 적용 조건, 검증 상태를 함께 관리한다.

| 상태 | 의미 |
|---|---|
| CONFIRMED | 명시된 범위에서 근거 확인 |
| CALCULATED | 계산을 통해 도출 |
| SIMULATED | 시뮬레이션으로 확인 |
| BENCH_VERIFIED | 벤치 환경에서 검증 |
| VEHICLE_VERIFIED | 대상 차량에서 검증 |
| UNVERIFIED | 근거 또는 검증 부족 |

문헌 확인, 소프트웨어 시험, 회로 시뮬레이션 및 실제 차량 검증은 서로 다른 검증 단계다.

합성 데이터 시험에 성공하더라도 실제 차량에서의 정상 작동을 보장하지 않는다.

검증되지 않은 입력은 확정적인 진단 결과를 생성하는 근거로 사용하지 않는다.

## 11. Electrical Safety

**현재 개발본은 실차 연결 승인을 받지 않았다.**

차량 연결 이전에 다음 항목을 검증한다.

- 대상 차량의 정확한 배선 및 단자 구성
- 입력 전압 및 과도전압 범위
- 최소 입력 임피던스
- 최대 입력 누설전류
- 입력 커패시턴스
- 측정 정확도 및 대역폭
- 무전원 상태의 동작
- 단락 및 고장 시 동작
- 접지와 실드 구성
- USB 절연
- FMEA
- 벤치 시험 및 회귀시험

원시 크랭크 VR 신호 입력은 검증 완료 전까지 미실장 상태로 관리한다.

ECU 데이터 쓰기, 액추에이터 강제 구동, ROM 수정 및 검증되지 않은 통신 명령 전송은 개발 범위에서 제외한다.

## 12. Development Roadmap

1. 개발 환경 구축
2. 원본 자료 확보 및 무결성 검증
3. 기술자료 추출 및 구조화
4. ECU 하드웨어 분석
5. 디스어셈블러 및 제어 흐름 분석
6. LH935 펌웨어 연구
7. XDF 정의 검증
8. LH2.4 제어 모델 구축
9. EZ116K 제어 모델 구축
10. Virtual VST 개발
11. Digital Breakout Box 개발
12. 진단 엔진 통합
13. 사용자 인터페이스 개발
14. 통합 검증 및 대상 차량 검증

자세한 개발 기준은 [ROADMAP.md](ROADMAP.md)와 [AGENTS.md](AGENTS.md)를 참조한다.

## 13. Copyright & Data Policy

제3자의 ROM 이미지, 순정 정비 매뉴얼 및 독점 기술자료는 재배포 권한이 확인되지 않는 한 공개 저장소에 포함하지 않는다.

원본 자료는 변경하지 않으며, 해시 및 출처 정보를 통해 분석 결과의 추적성과 재현성을 유지한다.

---

# English

**An integrated digital diagnostics and service platform for the 1994 Volvo 940.**

## 1. Project Overview

Vehicles from the early 1990s predate the standardized OBD-II diagnostic environment commonly available in modern automobiles.

Diagnostic trouble codes must often be retrieved by counting LED flashes at the factory diagnostic socket. Intermittent engine stalls and electrical faults are difficult to investigate because the operating conditions immediately preceding a failure are rarely recorded. Troubleshooting complex electrical problems requires extensive cross-referencing of wiring diagrams and service manuals.

This project was initiated to address these limitations.

Its objective is to integrate factory Volvo service documentation, electrical wiring diagrams, Bosch ECU firmware analysis, sensor characterization, and electrical signal acquisition into a unified diagnostic platform.

Rather than functioning solely as a fault-code reader, the platform is intended to observe, record, and analyze vehicle behavior and help identify potential causes of faults.

## 2. Target Vehicle

| Item | Specification |
|---|---|
| Manufacturer | Volvo |
| Model | 940 GL |
| Model Year | 1994 |
| Engine | B230FB |
| Fuel Injection System | Bosch LH-Jetronic 2.4 |
| Fuel ECU | Bosch 0 280 000 935 |
| Ignition System | Bosch EZ116K |
| Ignition ECU | Bosch 0 227 400 175 |
| Volvo Ignition ECU Part Number | 3531648 |
| Transmission | AW Automatic |
| Primary Wiring Reference | Volvo TP3904202 |

The B230FT, B230FK, and other LH2.4 ECU variants may be used for comparative research. They are not considered officially supported until their applicability and compatibility have been independently verified.

## 3. Core Development Areas

### Interactive Wiring Database

Converts factory wiring diagrams into structured, machine-readable, searchable data.

Planned capabilities include:

- Component and connector lookup
- ECU pin-level connection mapping
- Fuse and relay circuit tracing
- Wire color and ground-point lookup
- Power supply path analysis
- Cross-page circuit tracing
- Interactive highlighting of connected circuits
- Identification of potential shared power and ground faults

The objective is to transform conventional paper wiring diagrams into an interactive electrical circuit exploration system.

Structural extraction and cross-verification of TP3904202 are currently in progress. Complete circuit topology approval has not yet been achieved.

### Digital Breakout Box

A hardware and software system designed for non-invasive observation of electrical signals between the vehicle's ECUs, sensors, and related circuits.

Research targets include:

- Engine speed
- Crankshaft position sensor
- Air mass meter
- Engine coolant temperature sensor
- Oxygen sensor
- Throttle position switch
- Idle air control valve
- Fuel injector signals
- Ignition-related signals
- Fuel pump relay
- Injector supply relay
- Battery and charging voltage
- Vehicle speed signal
- Automatic transmission-related inputs
- A/C request and idle compensation inputs

The system is intended to analyze voltage levels, waveforms, timing, signal variation, and event sequences.

Read-only, non-invasive measurement is a fundamental design requirement.

### Virtual VST

Research into reproducing the diagnostic capabilities of the original Volvo System Tester within a modern software environment.

Development areas include:

- Factory diagnostic socket analysis
- Automatic LED blink-code decoding
- Diagnostic mode response analysis
- Diagnostic code and service procedure database
- VST communication protocol and message structure research
- Read-only diagnostic protocol implementation
- Offline diagnostic emulation
- Modern diagnostic user interface development

The complete functionality of the original VST has not yet been recovered. Actual communication parameters and responses from the target ECUs require independent verification.

### ECU Reverse Engineering

Static and dynamic analysis research intended to improve understanding of the internal operation of Bosch LH2.4 and EZ116K engine management systems.

Primary research areas include:

- MCU and PCB hardware architecture
- ROM instructions and memory organization
- Control flow and function call relationships
- Registers and internal variables
- ADC and sensor input processing
- Fuel injection control logic
- Ignition control logic
- Cold-start and warm-up compensation
- Idle speed control
- Knock detection and ignition correction
- Fault detection and fallback strategies
- Diagnostic communication processing
- Cross-verification of ROM data and XDF definitions

Reverse engineering results are intended to improve the accuracy of diagnostic algorithms and ECU behavior interpretation.

Observations from comparative ECU variants are not treated as direct evidence of the target 935 ECU architecture.

This project does not pursue ECU tuning, calibration modification, performance enhancement, or ROM modification.

### Automotive Flight Recorder

A vehicle data recording system designed to preserve electrical operating conditions in chronological order.

When an intermittent stall or driveability problem occurs, signals recorded before and after the event can be compared to narrow down potential fault causes.

The system aims to distinguish conditions such as:

- No-crank conditions
- Crank-no-start conditions
- Loss of crankshaft position signals while running
- Loss of injector power supply
- Unstable relay output
- Intermittent sensor signal interruption
- Vehicle power supply or ground faults

The analysis focuses not only on which signals disappear, but also on the chronological order in which they disappear.

### Digital Service Manual

A searchable technical database integrating factory service documentation and research findings.

The database includes or is intended to include:

- Sensor measurement specifications
- Component part numbers
- ECU pin references
- Measurement conditions and reference grounds
- Diagnostic trouble codes
- Service procedures
- Wiring diagram page references
- Potential fault causes
- Source provenance and verification status

Unverified values and specifications from other vehicle variants must not be applied to the target vehicle without appropriate evidence.

## 4. Target System Architecture

```text
                 VOLVO 940
                     |
        +------------+------------+
        |                         |
  Digital Breakout Box        Virtual VST
        |                         |
        +------------+------------+
                     |
             Diagnostic Engine
                     |
     +---------------+---------------+
     |               |               |
 Wiring DB      ECU Analysis      Service DB
     |               |               |
     +---------------+---------------+
                     |
             User Interface
                     |
     +---------------+---------------+
     |               |               |
 Live Dashboard   Fault Trace    Data Replay
 Wiring Explorer  Service Guide  Trip Analysis
```

## 5. Planned Features

| Feature | Description |
|---|---|
| Live Dashboard | Real-time vehicle condition monitoring |
| Virtual VST | Read-only reproduction of factory diagnostic capabilities |
| Wiring Explorer | Interactive electrical wiring diagrams |
| Flight Recorder | Pre-event and post-event data recording |
| Fault Trace | Fault candidate tracing based on signal transitions |
| Signal Analyzer | Voltage and waveform analysis |
| ECU Logic Reference | Firmware-derived control logic reference |
| Sensor Reference | Sensor characteristics and measurement specifications |
| Virtual ELM | Research into compatibility with modern diagnostic interfaces |
| Trip Computer | Calibrated speed, distance, and fuel consumption analysis |
| Service Assistant | Service procedures and inspection guidance |
| Diagnostic Report | Measurement and diagnostic session reports |
| Data Replay | Recorded driving data playback and comparison |

These features represent development objectives and do not imply that all capabilities are currently implemented or operational on the target vehicle.

## 6. Current Development Status

As of December 5, 2026.

| Development Area | Status |
|---|---|
| Factory service documentation acquisition and structuring | In progress |
| TP3904202 wiring database | Structural extraction and cross-verification |
| Technical specification database | Initial implementation |
| Offline diagnostic code decoding | Prototype available |
| Crankshaft signal analysis | Prototype available |
| Injector pulse analysis | Prototype available |
| Driving data replay | Prototype available |
| Engine stall event analysis | Prototype available |
| Relay fault analysis | Synthetic waveform research |
| Sensor-specific diagnostic algorithms | Research and partial implementation |
| LH2.4 and EZ116K reverse engineering | Research in progress |
| ECU PCB architecture analysis | Comparative hardware research |
| Virtual ELM | Offline parser available |
| VST communication protocol | Research in progress |
| STM32 acquisition firmware | Early development |
| Arduino acquisition firmware | Early development |
| Integrated diagnostic interface | Planned |
| Hardware safety validation | Incomplete |
| Vehicle connection and validation | Not approved |

Some research findings and implementations reside in independent development branches. Consolidation, review, and regression testing remain necessary before they can be considered integrated functionality.

## 7. Repository Structure

| Path | Purpose |
|---|---|
| `docs/` | Technical documentation and research reports |
| `specifications/` | Structured technical specifications |
| `prototype/` | Offline diagnostic prototypes |
| `firmware/` | Signal acquisition firmware research |
| `research/` | Independent technical research |
| `tests/` | Automated tests |
| `examples/` | Examples and synthetic datasets |
| `data/` | Analysis data |
| `checkpoint.py` | Development status and checkpoint management |
| `sensor_reference.py` | Sensor and technical specification lookup |
| `stall_trace.py` | Engine stall event analysis |
| `capture_replay.py` | Recorded data replay |
| `cps_voltage_audit.py` | Crankshaft sensor voltage analysis |
| `source_audit.py` | Original source material auditing |
| `archive_manifest_audit.py` | Archive integrity verification |
| `AGENTS.md` | Development and electrical safety requirements |
| `ROADMAP.md` | Fourteen-stage development roadmap |

Private source materials and evidence databases are maintained separately from the public source code.

## 8. Research Branches

- [TP3904202 Wiring Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/tp3904202-page-audit)
- [Driveability Diagnostics](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/driveability-offline)
- [VST Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/vst-r04-r09-review-20261204)
- [ECT Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/ect-b230fb)
- [TPS Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/tps-b230fb)
- [Knock & CPS Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/knock-cps-integration)
- [LH2.4 928 PCB Research](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/research/928-pcb-offline-semantics-20261205)
- [Research Consolidation](https://github.com/t84jh4jr8r-maker/LH2.4-Volvo-Diagnostic-tool/tree/integration/research-consolidation-20261205)

## 9. Quick Start

Requirements:

- Python 3.10+
- Git
- SQLite
- pytest

Run the following commands from the repository root on the default development branch.

Environment setup:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

Technical specification and sensor reference lookup:

```bash
python3 sensor_reference.py --list-specs
python3 sensor_reference.py --spec cps
python3 sensor_reference.py --signal crank
python3 sensor_reference.py --capabilities
python3 sensor_reference.py --channel-safety
python3 sensor_reference.py --vst-report
```

Offline diagnostic example:

```bash
python3 prototype/offline_extensions.py prototype/example.json
```

Recorded engine stall analysis:

```bash
python3 stall_trace.py capture.json
```

Automated tests:

```bash
.venv/bin/python -m pytest -q tests
python3 -m unittest discover -s prototype -p 'test_*.py'
```

Development checkpoint lookup:

```bash
python3 checkpoint.py list
python3 checkpoint.py history phase-1
```

Additional dependencies, including NumPy and ngspice, are required for certain research functions such as RSR synthetic waveform simulation.

Further documentation:

- [Offline Diagnostic Prototype](prototype/README.md)
- [Technical Specification Database](specifications/README.md)
- [Acquisition Firmware](firmware/README.md)
- [Electrical Design Review](docs/BREAKOUT_ELECTRICAL_REVIEW.md)
- [Handoff and Source Audit](docs/HANDOFF_STATUS.md)

## 10. Evidence & Verification

All technical information is managed together with its source, applicability, measurement conditions, and verification status.

| Status | Definition |
|---|---|
| CONFIRMED | Evidence confirmed within the stated scope |
| CALCULATED | Derived through calculation |
| SIMULATED | Evaluated through simulation |
| BENCH_VERIFIED | Verified under bench test conditions |
| VEHICLE_VERIFIED | Verified on the target vehicle |
| UNVERIFIED | Insufficient evidence or verification |

Documentary evidence, software testing, electrical simulation, and physical vehicle validation are distinct verification stages.

Successful synthetic-data testing does not establish correct operation on a physical vehicle.

Unverified inputs must not be used to produce definitive diagnostic conclusions.

## 11. Electrical Safety

**The current development hardware and software are not approved for vehicle connection.**

The following requirements must be verified before connecting any measurement hardware to the target vehicle:

- Exact target vehicle wiring and terminal configuration
- Input voltage and transient voltage limits
- Minimum input impedance
- Maximum input leakage current
- Input capacitance
- Measurement accuracy and bandwidth
- Unpowered behavior
- Short-circuit and fault behavior
- Grounding and shielding topology
- USB isolation
- Failure Mode and Effects Analysis (FMEA)
- Bench testing and regression testing

The raw crankshaft variable-reluctance (VR) input remains designated as do-not-populate (DNP) until its requirements and safety have been verified.

ECU writes, forced actuator operation, ROM modification, and transmission of unverified diagnostic commands are outside the scope of this project.

## 12. Development Roadmap

1. Development environment setup
2. Source acquisition and integrity verification
3. Technical document extraction and structuring
4. ECU hardware analysis
5. Disassembler and control flow analysis
6. LH935 firmware research
7. XDF definition verification
8. LH2.4 control model development
9. EZ116K control model development
10. Virtual VST development
11. Digital Breakout Box development
12. Diagnostic engine integration
13. User interface development
14. Integrated system and target vehicle validation

Refer to [ROADMAP.md](ROADMAP.md) and [AGENTS.md](AGENTS.md) for detailed development requirements and verification criteria.

## 13. Copyright & Data Policy

Third-party ROM images, factory service manuals, and proprietary technical materials are excluded from the public repository unless redistribution rights have been established.

Original source materials are preserved without modification. Cryptographic hashes and source provenance are maintained to support traceability and reproducibility of research findings.
