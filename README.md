# Volvo 940 LH2.4 진단기

1994 Volvo 940 GL의 Virtual VST와 Digital Breakout Box 통합을 위한 개발 저장소다. 대상 ECU와 범위는 [AGENTS.md](AGENTS.md), 도구 확인 결과는 [ENVIRONMENT_REPORT.md](ENVIRONMENT_REPORT.md)에 기록한다.

| 경로 | 용도 |
| --- | --- |
| `checkpoint.py` | 진행 상태 및 변경 이력 관리 |
| `sensor_reference.py --signal crank` | 출처와 측정 조건이 붙은 센서 관측 조회 |
| `sensor_reference.py --vst-report` | [연구보고서 01](docs/VST_REPORT_01.md)의 VST 채널·진단 소켓·점멸 조작 기준을 오프라인 조회 |
| [RSR 회로 연구](docs/RSR_RESEARCH.md) | 1994 순정 회로 대조와 합성 파형 SIL 결과 |
| `stall_trace.py` | 시동 꺼짐 회로 후보 조회 및 기록된 CPS 파형의 차동·공통 모드 전압 분석 |
| [시동 증상 분류와 TPS 검토](prototype/README.md#시동-증상-분류와-tps-검토) | 무크랭크·크랭킹 중 시동 불발·운전 중 꺼짐 구분과 공회전 스위치 비교 |
| `capture_replay.py` | 저장된 원신호·파생 신호의 사건 전후 재생과 품질 확인 |
| [오프라인 호스트 프로토타입](prototype/README.md) | 기록된 점멸코드·타이밍·분사·차속 분석과 Virtual ELM 응답 |
| [R9 부품 연구](docs/COMPONENT_RESEARCH_R9.md) | 부품 번호 및 CPS·ECT·IAC·점화·MAF 기록 분석 |
| [수집 펌웨어 연구](firmware/README.md) | D0 에지 캡처, STM32 스타터, Nano 로거와 v0.5 오프라인 CSV 처리 |
| [Motronic VST 구조 검사](research/vst/m18/README.md) | 별도로 확보한 M18 카트리지의 메뉴·콜백 참조 집계 |
| `archive_manifest_audit.py` | 제공된 분할 ZIP의 파일 목록·크기·SHA-256 대조 |
| `tests/` | 자체 생성 데이터 기반 테스트 |
| `docs/` | 프로젝트 기술 기록 |
| [기술규격 데이터베이스](specifications/README.md) | 16개 분야의 규격과 출처·조건·검증 상태. 기존 센서 관측 53건 포함 |
| `.local/` | 원본 자료, 근거 SQLite, 검증 로그와 체크포인트 DB의 보관 위치 |

Python 3.10 이상과 표준 라이브러리 SQLite로 체크포인트를 사용할 수 있다.

```sh
python3 checkpoint.py save phase-1 in_progress --note "환경 검사" --next-step "도구 버전 확인"
python3 checkpoint.py list
python3 checkpoint.py history phase-1
```

`list`는 작업별 최신 상태, `history`는 해당 작업의 전체 이력을 JSON으로 출력한다. 기본 DB는 `.local/checkpoints.sqlite3`에 저장되어 같은 작업 공간에서 프로세스를 다시 시작해도 유지된다. 다른 작업 공간에서 재개하려면 DB 파일을 별도로 보관하고 `--db /path/to/checkpoints.sqlite3`를 하위 명령 앞에 지정한다.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q tests
python3 -m unittest discover -s prototype -p 'test_*.py'
```

## 오프라인 분석

```sh
python3 sensor_reference.py --signal crank
python3 sensor_reference.py --spec cps
python3 sensor_reference.py --capabilities
python3 sensor_reference.py --channel-safety
python3 sensor_reference.py --vst-report
python3 prototype/offline_extensions.py prototype/example.json
```

규격 분야는 `--list-specs`로 확인한다. `--spec`은 공통 카탈로그를 사용하며, `--signal`은 기본 근거 SQLite가 있을 때 해당 파일을 읽기 전용으로 연다. SQLite가 없으면 카탈로그에서 15개 신호의 출처 있는 관측 53건을 제공한다. 다른 SQLite를 조회할 때는 `--db`로 경로를 지정한다. 53건은 모두 대상 차량 검증 전의 문헌·도면 관측이다. 출처가 충분히 식별되지 않은 표의 17건은 로컬 근거에 보관한다.

시동 꺼짐 직전 관측의 JSON은 `python3 stall_trace.py capture.json`으로 분석한다. 필요한 캡처 조건과 CPS 합성 예제는 [시동 꺼짐 회로 판정](docs/DIAGNOSTIC_SOURCE_REVIEW.md#시동이-꺼지기-직전의-회로-판정)에 있다. RSR 파형을 생성하려면 NumPy와 ngspice 공유 라이브러리가 필요하다. [합성 파형 재현](docs/RSR_RESEARCH.md#재현과-파일)

대상 차량에 연결하기 전의 검증 상태와 입력 회로 범위는 [전기 설계 검토](docs/BREAKOUT_ELECTRICAL_REVIEW.md)에 있다.

통합 연구 명세의 출처별 반영 내역과 시동 꺼짐 사건 순서·캡처 재생 입력은 [통합 연구 명세 반영 기록](docs/CODEX_MASTER_INTEGRATION.md)에 있다.

## 공식 인수인계와 원본 감사

공식 패키지에서 채택한 [개발 지침](AGENTS.md)과 [14단계 로드맵](ROADMAP.md)을 따른다. 원본 ZIP과 파일은 `.local/codex_handoff.zip`, `.local/codex_handoff/`에 보존했다. 연구 원문은 그 안의 `RESEARCH_HANDOFF.md`, 현재 검증 상태와 미해결 항목은 [인수인계 검증 기록](docs/HANDOFF_STATUS.md)에 있다.

```sh
python3 checkpoint.py list
python3 source_audit.py .local/references/lh-jetronic 18cd59919784a22df038236d8d6df50f1b328944
python3 archive_manifest_audit.py /path/to/00_manifest.json /path/to/01_LH24_EZ116K_core.zip
```

Git 원본 감사는 커밋과 경로를 키로 SQLite에 누적한다. 분할 ZIP 감사에는 받은 매니페스트와 검사할 ZIP 경로를 넘긴다. 제시된 파일의 내용과 목록을 대조하고, 제공되지 않은 묶음은 `NOT_SUPPLIED`로 표시한다. 근거 DB와 해시 인벤토리는 `.local/`에 있다.

원본 ROM·매뉴얼·OCR·추출 맵은 재배포 권한을 확인한 경우에만 추가한다. 그런 파일을 입력으로 받는 도구의 사용 문서에는 필요한 파일과 검증 범위를 설명한다. 초기 스냅샷, 이전 실험 로그, 로컬 DB의 원본도 인수인계 기록에서 찾을 수 있다. [인수인계 기록](docs/HANDOFF_STATUS.md)
