# R9 부품 연구 반영

`Volvo940_Component_Research_R9.zip`의 SHA-256은 `3f5963e2ab1ecab4bc909dfc66b7c3e75f909a3603518d1cbb780cdac82d22a0`이다. 파일 11개를 검토했고 CRC와 매니페스트가 명시한 파일 10개의 SHA-256이 일치했다. ZIP은 이전 GitHub 커밋 `fb2e586`을 기준으로 작성됐다. 이번 작업은 기술규격 DB 커밋 `ef61070`과 이어서 반영한 통합 명세를 포함한다. [통합 명세 대조](CODEX_MASTER_INTEGRATION.md)

R9 설치기는 기준 커밋을 강제하지 않고 ZIP 매니페스트도 검증하지 않는다. 제안된 `data/`의 독립 카탈로그는 기존 기술규격 구조와 겹치고 현재 Git 제외 규칙의 대상이다. 원본 ZIP과 원래 시험 결과는 로컬에 보존하고, 실행 코드와 검토한 근거를 현재 저장소에 적용했다. [기술규격 DB](../specifications/README.md)

R9 주장 ID 51개를 16개 분야의 기존 기술규격 DB에 연결했다. 해당 근거가 이미 있을 때는 기존 레코드에 R9 ID를 붙였다. 대상 적용성은 계속 `UNVERIFIED`이며, 53개 기존 센서 조회는 이전 출력과 동일하다.

## 구현과 검증 범위

| 연구 | 저장소에서 실행하는 분석 | 검증 범위 |
| --- | --- | --- |
| 부품 번호 | 13개 부품군의 Bosch·Volvo 번호 및 호환 후보 조회 | 번호 검색 결과에는 출처와 대상 적용성 상태를 붙인다. 타차종·터보·비순정 품번은 대조용이다. |
| CPS | EZK 10·23의 두 차동 부호 정의와 히스테리시스 교차 시각의 구간 표시 | 샘플 사이의 정확한 교차, 물리 극성, 90°·87°의 절대 위상은 미확인이다. 기존 CPS RMS 계산을 계속 사용한다. |
| ECT | 분리된 센서의 두 핀에서 하우징까지의 저항을 문헌의 지정 온도에서 각각 대조 | Volvo 240과 Saab 9000 표는 독립 비교다. 핀 간 저항, 하네스 접속 상태와 B 모델 추정값에는 합격·불합격 기준을 적용하지 않는다. |
| IAC | LH 33 샘플의 활성 로우 듀티·주파수, 전원·지령·전류·운동 반응의 후보, 팬 구간 상관, 가정한 R/L 계산 | 듀티에서 개도나 유량을 추정하지 않는다. 주파수·전류 통계·인덕턴스·클램프·무전원 위치의 대상 한계는 미확인이다. |
| LH 935 타이머 | 명시한 클록·분주·정지 시간을 사용해 주기와 주파수를 계산한다. 선택한 로컬 ROM의 전체 SHA-256과 Timer0 벡터를 확인한다. | 알려진 연구 이미지 두 개는 935 장착품의 검증을 대신할 수 없다. 12 MHz·12분주·정지 7사이클 가정의 97.65625 Hz는 후보 계산이다. |
| 파워스테이지 | Bosch 124의 저장된 트리거에서 하강 에지 구간과 완결된 높은 구간을 요약 | Bosch 145는 별도 취급한다. 코일 전류·실제 dwell·점화·고전압 정격은 미확인이다. |
| MAF | Bosch 016/021 시험표의 60 kg/h 지점과 적용 서비스 범위를 선택한 경우에만 전압을 대조 | 독립 유량과 부품·시험 조건이 필요하다. 유량 환산이나 935 입력 캘리브레이션에는 별도 근거가 필요하다. |
| 릴레이·TPS·O₂·인젝터 | 기존 시동 꺼짐 분석, 오프라인 정비 절차, RSR 연구와 부품 근거 조회를 사용 | 인젝터 185·214 cm³/min의 출처 및 적용 충돌, 터보·비순정 대비와 보정 공백을 별도 확인한다. |

## 충돌이 있는 IAC 근거

Volvo TP32134/1 인쇄 216쪽 TR과 TP32053/1 인쇄 37쪽 EP의 과거 Running Test 설명은 전압이 2.5 V 미만인 상태가 300 ms 지속되는 조건을 기록한다. R9 설명은 그 조건을 낮은 펄스의 부재로 바꾸어 적었다. 새 분석에는 조건 충돌을 표시하며 2.5 V 미만인 샘플 수를 관측으로 제공한다. 샘플 수는 연속 지속이나 순정 테스터 동등성을 입증하지 못한다. [TP32134/1 인쇄 216쪽](https://www.240.se/litteratur/tp32134.pdf#page=218) · [1993 B230FD Running Test](https://lemon-manuals.org.ua/Volvo/1993/940%20L4-2320cc%202.3L%20SOHC%20VIN%2083%20B230FD/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Scan%20Tool%20Testing%20and%20Procedures/T.%20Fault%20Messages%20Via%20the%20Volvo%20ST%2C%20MFI%20LH%202.4/TP.%20MFI%20%2333%20%20No%20Idle%20Air%20Control%20%28IAC%29%20Valve%20Signal/)

7–10 V는 과거의 공회전 볼트미터 지시값이고 0.12 A는 회로 단선의 문헌 조건이다. 순간 PWM 진폭·전류 측정 통계·관측 시간은 각각 별도로 검증해야 한다. Bosch 510의 유량 데이터는 516에 적용되지 않는다. 516의 외부 관찰에 사용된 듀티 정의가 불명확할 때는 보고된 기준점만 표시한다. 937 하이브리드와 935는 비교 범위를 유지한다. [IAC 규격·근거](../specifications/iac.json)

## 실행 방법

```sh
python3 prototype/component_research.py --part 0280140516
python3 prototype/component_research.py --catalog
python3 prototype/component_research.py examples/component_research_synthetic.json
python3 -m unittest discover -s prototype -p 'test_component*.py'
```

기존 `prototype/offline_extensions.py` 입력의 `component_research`에 위 예제의 객체를 넣을 수 있다. R9의 독립 `--rom` 옵션은 보유한 32 KiB 파일을 읽기 전용으로 연다. 기존 통합 CLI의 ROM 테이블 오프셋 요구는 그대로 적용된다. [기존 통합 CLI](../prototype/README.md)

합성 입력·패키지 시험은 PC 검증이다. 대상 ECU·보드의 물리 계층, 실차 연결과 능동 명령은 계속 잠금 상태다. 원본 ROM과 ISR 바이트, 제조사 표 원문은 저장소에 포함하지 않는다. R9에 열거된 외부 벤치마킹 저장소 전체의 코드·문서·라이선스 대조는 별도 연구 항목으로 남는다.

비교용 B230FT standalone 저장소는 커밋 `ffa790e`에서 README 1개, PDF 13개, PNG 5개의 목록을 확인했다. 라이선스 파일은 확인되지 않았다. TP0302057·TP3904202는 README의 참조이며, 해당 저장소의 본문 파일 목록에는 없다. R9에서 가져온 수치와 부품 후보는 각각 출처와 적용성을 기록한다. [고정 커밋의 파일 목록](https://api.github.com/repos/paperweightfactory/Volvo_B230FT_sensors_and_actuators_for_use_with_a_stand-alone_ECU/git/trees/ffa790e1606cf7b2cd0e0b41353270f30e396f94?recursive=1)
