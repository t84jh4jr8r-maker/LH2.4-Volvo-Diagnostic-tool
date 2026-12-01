# Volvo 940 LH2.4 진단기

1994 Volvo 940 GL의 Virtual VST와 Digital Breakout Box 통합을 위한 개발 저장소다. 대상 ECU와 범위는 [AGENTS.md](AGENTS.md), 도구 확인 결과는 [ENVIRONMENT_REPORT.md](ENVIRONMENT_REPORT.md)에 기록한다.

| 경로 | 용도 |
| --- | --- |
| `checkpoint.py` | 진행 상태 및 변경 이력 관리 |
| `sensor_reference.py --vst-report` | [연구보고서 01](docs/VST_REPORT_01.md)의 VST 채널·진단 소켓·점멸 조작 기준을 오프라인 조회 |
| `stall_trace.py` | 시동 꺼짐 회로 후보 조회 및 기록된 CPS 파형의 차동·공통 모드 전압 분석 |
| `tests/` | 자체 생성 데이터 기반 테스트 |
| `docs/` | 프로젝트 기술 기록 |
| `data/` | Git에서 제외되는 로컬 자료 |
| `.local/` | Git에서 제외되는 로컬 체크포인트 DB |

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
.venv/bin/python -m pytest -q
```

## 기존 오프라인 진단 프로토타입

`volvo940_trip_extension.zip`을 `.local/volvo940_trip_extension/`에 풀어 사용한다. 현재 작업 공간에는 원본 ZIP과 30개 파일이 보존되어 있다. 매뉴얼 참조와 ROM 추출 데이터가 포함되어 있어 이 디렉터리와 ZIP은 Git 추적에서 제외된다. 새 작업 공간에서는 같은 경로에 ZIP을 풀면 된다.

```sh
(cd .local/volvo940_trip_extension && python3 -m unittest discover -q)
(cd .local/volvo940_trip_extension && python3 offline_extensions.py example.json)
python3 checkpoint.py history trip-extension-import
```

기존 프로토타입 테스트 120개와 체크포인트 테스트 2개를 통과했다. 예제 입력으로 오프라인 진단 JSON 출력도 확인했다.

## 공식 인수인계와 원본 감사

공식 패키지에서 채택한 [개발 지침](AGENTS.md)과 [14단계 로드맵](ROADMAP.md)을 따른다. 원본 ZIP과 파일은 `.local/codex_handoff.zip`, `.local/codex_handoff/`에 보존했다. 연구 원문은 그 안의 `RESEARCH_HANDOFF.md`, 현재 검증 상태와 미해결 항목은 [인수인계 검증 기록](docs/HANDOFF_STATUS.md)에 있다.

```sh
(cd .local/codex_handoff/prototype && PYTHONDONTWRITEBYTECODE=1 ../../../.venv/bin/python -m pytest -q -p no:cacheprovider)
python3 checkpoint.py list
python3 source_audit.py .local/references/lh-jetronic 18cd59919784a22df038236d8d6df50f1b328944
```

원본 감사는 커밋과 경로를 키로 SQLite에 누적한다. 같은 커밋으로 명령을 다시 실행하면 이전에 기록한 경로를 건너뛴다. 근거 DB와 SHA-256 인벤토리는 `.local/evidence.sqlite3`, `.local/lh-jetronic-manifest.json`에 있다.

시동 꺼짐 직전 관측의 JSON은 `python3 stall_trace.py capture.json`으로 분석할 수 있다. 필요한 캡처 조건과 합성 예제는 [시동 꺼짐 회로 판정](docs/DIAGNOSTIC_SOURCE_REVIEW.md#시동이-꺼지기-직전의-회로-판정)에 있다.
