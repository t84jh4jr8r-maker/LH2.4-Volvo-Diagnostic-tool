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
