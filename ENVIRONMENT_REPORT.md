# 1단계 개발 환경 검사

검사일은 2026-11-28 UTC이며 환경은 Codex Cloud Linux x86_64다.

| 항목 | 검사 결과 | 미검증 항목과 해결 방법 |
| --- | --- | --- |
| GitHub 읽기 | GitHub API 조회와 `git ls-remote` 성공. 검사 당시 원격은 커밋과 브랜치가 없는 초기 상태 | 기본 샌드박스에서 프록시 연결이 실패할 경우 명령에 네트워크 권한을 추가해 재시도 |
| GitHub 쓰기 | GitHub API는 연결 계정에 `push: true`, `admin: true`를 반환. 터미널에서 `git push --dry-run origin HEAD:refs/heads/main` 실행 시 GitHub가 `t84jh4jr8r-maker`에 HTTP 403 반환 | Cloud 권한 재조회에서도 푸시 권한을 검증하지 못했다. GitHub 앱 설치의 저장소 접근 범위와 터미널 인증 계정의 쓰기 권한을 확인하고 dry-run을 다시 실행. 원격 브랜치 변경 없음 |
| Git | `git --version` → 2.56.1. 복제와 무결성 검사 통과 | — |
| Python | `python3 --version` → 3.12.14. `venv` 생성 및 CLI 실행 성공 | — |
| Java | `java -version` → OpenJDK 21.0.13. `javac` 실행 파일 미발견 | JDK가 필요한 경우 JDK 21을 설치하고 `JAVA_HOME`, `PATH`, `javac -version` 확인 |
| Ghidra | `ghidra`, `ghidraRun`, `analyzeHeadless`가 PATH에 없고 `/opt` 및 `/usr/local`에서 이름으로 찾지 못함. 실행 미검증 | 공식 릴리스의 Java 요구사항을 확인해 호환 JDK와 Ghidra를 설치하고 `support/analyzeHeadless`로 임시 프로젝트 초기화 확인 |
| SQLite | Python `sqlite3`에서 SQLite 3.53.1 SQL 실행 및 파일 DB 저장 성공. 독립 `sqlite3` 명령은 미발견 | 셸 도구가 필요하면 `sqlite3` 패키지를 설치하고 `sqlite3 --version` 확인. 체크포인트는 Python 내장 모듈로 동작 |
| pytest | 기본 Python에는 미설치. 프로젝트 `.venv`에 9.2.0 설치 후 `.venv/bin/python -m pytest -q` → 2개 통과 | 새 환경에서는 README의 설치 명령 사용 |

## 참고 저장소 복제

`git clone --no-single-branch https://github.com/redblockpowered/lh-jetronic.git <별도 경로>`로 작업 저장소 외부의 임시 디렉터리에 복제했다. 깊이 제한 및 객체 필터를 사용하지 않았다. `--is-shallow-repository`는 `false`, `git rev-list --all --count`는 62, `git fsck --full`은 종료 코드 0이었다. 검증한 HEAD는 `18cd59919784a22df038236d8d6df50f1b328944`다. 참고 저장소 파일, ROM, 로컬 DB와 가상환경은 프로젝트 커밋에 포함하지 않는다.

## 체크포인트 검증

서로 다른 CLI 프로세스에서 상태 저장, 작업별 최신 상태, 작업 이력, 한글 메모, 다음 작업을 확인했다. 잘못된 상태와 빈 작업 이름을 거부하고 이력에 추가하지 않는 것도 확인했다.

## 1단계 재개 검증

| 항목 | 재검증 결과 |
| --- | --- |
| JDK | Temurin 25.0.5.1을 `.local/tools/jdk25`에 설치했다. 공개 SHA-256과 일치하며, `javac`으로 자체 제작 클래스 컴파일 후 실행에 성공했다. |
| Ghidra | 12.2를 `.local/tools/ghidra_12.2_PUBLIC`에 설치하고 릴리스 SHA-256을 확인했다. JDK 21은 시작 시 거부됐으며, 릴리스 설정의 최소 버전인 JDK 25로 전환했다. |
| Ghidra headless | 자체 제작 Java 클래스 가져오기, 자동 분석, 프로젝트 저장이 모두 성공했다. Ghidra의 프로젝트 경로에는 점으로 시작하는 디렉터리 이름을 넣을 수 없어 검증 프로젝트는 `/tmp` 아래에 생성했다. 실행 로그는 `.local/tools/ghidra-phase1-smoke.log`에 보관했다. |
| SQLite CLI | `.local/tools/sqlite/sqlite3` 3.53.1로 메모리 SQL 실행 및 체크포인트 DB의 `PRAGMA integrity_check` 통과. |
| 회귀 테스트 | 기존 트립 확장 프로토타입 120개와 체크포인트 테스트 2개를 다시 실행해 모두 통과했다. |
| 참고 저장소 | 기존 전체 복제본의 HEAD 및 non-shallow 상태를 확인하고 `git fsck --full`을 다시 통과했다. |
| GitHub | 원격 읽기 성공. 연결 API의 `push: true`와 별개로 터미널 `git push --dry-run`은 HTTP 403을 반환했다. Cloud 권한 확인 결과로는 원인을 더 좁히지 못했다. |
| 공식 인수인계 | `volvo940_codex_handoff.zip` 수신 대기. 공식 manifest 및 지침 검증은 체크포인트에 대기 상태로 남겼다. |

로컬 설치 경로에서 Ghidra를 실행할 때는 저장소 루트에서 다음과 같이 JDK를 지정한다. 프로젝트 디렉터리는 점으로 시작하는 경로 구성 요소가 없는 쓰기 가능한 위치를 사용한다.

```sh
export JAVA_HOME="$PWD/.local/tools/jdk25"
export PATH="$JAVA_HOME/bin:$PATH"
.local/tools/ghidra_12.2_PUBLIC/support/analyzeHeadless
```

설치 출처는 [Ghidra 12.2 릴리스](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.2_build), [Eclipse Adoptium](https://adoptium.net/), [SQLite](https://www.sqlite.org/download.html)다.

## 공식 인수인계 검증

패키지 manifest의 SHA-256 34개를 검증했다. `prototype/` 파일 30개는 이전 트립 확장판과 바이트 단위로 일치하며, 패키지에서 pytest 120개가 통과했다. 원본 ZIP, 소스, 연구 문서와 재실행 로그는 `.local/`에 보관했다.

Ghidra 12.2에 포함된 `8051:BE:16:default`로 자체 제작 4바이트 샘플을 가져와 분석 및 저장을 확인했다. 실제 ECU의 MCU 파생 모델 식별은 후속 연구 항목이다. 기존 터미널 GitHub 쓰기 검사의 HTTP 403은 대기 상태로 유지한다.
