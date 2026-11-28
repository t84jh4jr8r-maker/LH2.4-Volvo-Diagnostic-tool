# Volvo 940 LH2.4 진단기

1994 Volvo 940 GL의 Virtual VST와 Digital Breakout Box 통합을 위한 개발 저장소다. 대상 ECU와 범위는 [AGENTS.md](AGENTS.md), 도구 확인 결과는 [ENVIRONMENT_REPORT.md](ENVIRONMENT_REPORT.md)에 기록한다.

| 경로 | 용도 |
| --- | --- |
| `checkpoint.py` | 진행 상태 및 변경 이력 관리 |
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
