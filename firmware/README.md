# Volvo 940 수집 펌웨어와 호스트 도구

대상은 1994 Volvo 940 GL B230FB/AW의 LH 2.4 Bosch 0280000935와 EZ116K Bosch 0227400175다. 이 소스는 호스트 재생과 분리된 벤치 검증을 위한 개발본이다. 보드 검증과 실차 연결 승인은 대기 상태이며, D0 원시 VR 입력은 미실장 상태로 관리한다. [전기 설계 검토](../docs/BREAKOUT_ELECTRICAL_REVIEW.md)

| 소스 | 확보 범위와 검증 |
| --- | --- |
| [D0 v0.4](d0/) | 타임스탬프 처리, ISR 수집 큐, RPM 변환과 호스트 셀프테스트. 원본 v0.4 ZIP과 파일 바이트가 일치한다. |
| [STM32G4 스타터](stm32_starter/) | `main.c`의 HAL 호출 자리와 `protocol.h`, CSV 로거·합성 신호 발생기. 호스트에서 합성 CSV 8행의 헤더·수치·시간 순서를 확인했다. |
| [Arduino Nano v2](nano/) | 스케치와 Python 모니터. 합성 USB 시리얼 행으로 프로토콜 헤더, 순번 랩과 누락, RPM 상태 플래그, CSV 기록을 확인했다. Nano 빌드와 실제 USB 통신은 검증 대기다. |
| [v0.5 호스트 분석기](host_v05/) | 인수인계 PDF의 프로젝트 소스 리스팅에서 추출한 Python 도구와 합성 입력 시험. 원본 소스와의 바이트 일치, v0.5 전송 모듈과 기존 174개 테스트는 확인에 필요한 자료가 남아 있다. |

STM32에서 사용할 타이머 입력 캡처와 오버플로 확장, ADC·DMA와 USB CDC 초기화, 버퍼 손실 보고에는 보드별 HAL 구현이 필요하다. D0의 원자 연산은 대상 도구체인에서 다시 확인한다. Nano v2의 펄스 수와 입력 보정 상수는 임시값 상태다. 초기 STM32 스타터 CSV, Nano ASCII v2, v0.5 채널별 CSV는 형식이 다르다. 변환할 때 시간 단위, 순번과 데이터 유실 정보를 보존해야 한다.

## 호스트 재현

저장소 루트에서 Python 3.10 이상과 C++11을 지원하는 GNU 컴파일러로 실행한다.

```sh
python3 -I -B firmware/host_v05/smoke_v05.py
python3 -I -B firmware/stm32_starter/host/logger.py \
  --input mock --duration 0.4 --outdir "$(mktemp -d)"

build_dir=$(mktemp -d)
for probe in d0_crank_capture_selftest d0_overflow_probe; do
  g++ -std=c++11 -Wall -Wextra -Werror -Wpedantic -Wconversion -Wshadow \
    -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie \
    "firmware/d0/$probe.cpp" -o "$build_dir/$probe" || exit 1
  ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
    "$build_dir/$probe" || exit 1
done
```

두 D0 실행 파일은 AddressSanitizer와 UndefinedBehaviorSanitizer로 통과했다. 샌드박스의 LeakSanitizer 제약으로 누수 검사는 비활성화했다. 오버플로 시험은 엣지 한 건이 빠졌을 때 유실 카운터가 증가하고 유실을 가로지른 2,000 µs 간격도 `interval_valid=true`로 반환되는 v0.4의 동작을 재현한다. 이력에 유실이 있으면 해당 구간의 간격과 RPM을 무효로 처리해야 한다.

v0.5 검증에서는 크랭크 패턴 미확인 상태에서 RPM이 비활성화되고, 잘못된 CSV 행은 엄격 모드에서 거부되며, 관대한 모드에서는 일부 데이터 유실로 표시됐다. 추출한 Python 파일의 SHA-256은 `ef4e6e6654cf4657a277f2a61b8e7591f5ca32667b2cdec0b9a24b1b7b9e2aaf`다. [인수인계 검증 기록](../docs/HANDOFF_STATUS.md#codex-core-패키지-검증)
