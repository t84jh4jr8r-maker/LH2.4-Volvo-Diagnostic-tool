# 볼보 LH 2.4 기술 발굴 연구보고서 01 대조 기록

2026년 11월 30일 · 대상 차량 1994 Volvo 940 GL B230FB/AW · LH 0280000935 · EZ116K 0227400175

1990년 Volvo 200용 자료는 ECU에 연결한 VST가 엔진 상태를 수치로 표시하고 간헐 고장을 기록했다고 명시한다. 900 시리즈의 Scan Tool 자료는 엔진룸 진단 소켓에서 LH와 EZK의 점멸 코드를 읽고 입력 변화를 확인하는 경로를 명시한다. 대상 935/175에서 이 소켓으로 열 가지 Monitor 항목을 연속 수신한 기록은 확보하지 못했다. [SM 23-211, 1–2쪽](https://www.240.se/litteratur/sm23-211.pdf#page=1) · [Scan Tool 인쇄 117–120쪽 대조](DIAGNOSTIC_SOURCE_REVIEW.md#volvo-scan-tool-st-dlc-경로)

## ECU 어댑터에서 확인된 기능

| 인쇄 쪽 | 원문 대조와 개발 적용 |
| --- | --- |
| SM 23-211, 1 | Monitor의 수치 7개는 RPM, 냉각수 온도(°C), 산소센서 전압(mV), 분사 시간(ms), 배터리 전압(V), MAF 부하 신호(V), CIS 공회전 밸브 표시 개도(%)다. 상태 3개는 TPS 공회전·전부하 접점, A/C 컴프레서 작동 표시, EGR 작동 표시다. 초안 명세에 빠졌던 EGR에는 장착 조건을 붙였다. |
| SM 23-211, 2 | Running Test는 LH 단자 18곳의 이상을 감시한다. 여러 이상이 생기면 ECU 전원, 접지, 엔진 기본 작동에 필요한 센서, 나머지 신호 순으로 우선순위를 둔다. 최초로 관찰한 신호와 원인 후보의 순위를 별도로 기록할 근거다. |
| SM 23-211, 3–4 | LH 18의 펄스가 보여도 인젝터 공통 전원 상실로 시동이 걸리지 않을 수 있다. LH 20의 펌프 릴레이 명령이 정상이어도 펌프 접지 불량은 가능하다. 같은 단자 관측으로 이 두 고장을 확정할 수 없다. 시거잭을 테스터 전원으로 쓰면 온도가 높고 부하가 낮게 표시될 수 있다고 적는다. 표의 기준 조건은 서모스탯 개방 약 5분 후의 온간 공회전·중립·A/C 꺼짐·분기함 사용이다. B230FB 행은 없다. |
| TP32134/1, 233–235 | MAF 부하 표시는 LH 7과 접지 사이 전압이다. LH 25는 EZK로 보내는 부하 신호다. 배터리 전압 표시는 LH 35에서 읽는다. EZK 단독 연결 시 전압은 EZK 6, 회전수도 EZK에서 가져오며, 둘 다 연결하면 LH 값을 표시한다. 람다는 이 문서에서 V로 표기한다. |
| TP32134/1, 233·235 | IAC의 %는 테스터의 표시값이다. LH 33의 듀티에서 이 값을 만드는 변환식과 실제 밸브 위치는 미확인이다. A/C 장착차의 압력 스위치 상태, 전기식 EGR의 제어 활성 여부를 표시한다. 실제 컴프레서 체결과 밸브 움직임에는 별도 관측이 필요하다. |

고장 후보는 1994년 자연흡기 배선에서 실제로 공유하는 공급 경로에 맞춘다. 현물 없이도 공급선 상실과 동일한 파형을 보일 수 있는 다른 원인을 비교할 수 있다. [SM 23-211 전체](https://www.240.se/litteratur/sm23-211.pdf) · [TP32134/1, Monitor 절](https://www.240.se/litteratur/tp32134.pdf#page=235) · [1994년식 릴레이 관측 한계 연구](RSR_RESEARCH.md)

### 740/940 Monitor Test의 공회전 표시

TP32053/1 예비판 인쇄 17쪽 EA1은 가속페달을 밟지 않고 시동한 뒤 Monitor Test 화면의 `IDLING` 표시를 확인한다. 같은 쪽 상단의 **740/940 도면은 `23 00085A`**이고 하단의 200 도면은 `23 00096A`다. 740/940 도면의 주황색 공회전 접점 신호는 LH 2와 EZK 7로 갈라진다. 이 도면의 적용 범위는 매뉴얼 인쇄 15쪽의 MY92 주석을 따른다. **1.2 V는 EA의 Running Test 진입 비교 조건**이다. Monitor 화면의 `IDLING` 판정 전압, 필터, 갱신 주기는 명시되지 않는다. [TP32053/1 예비판 보존본](https://ozvolvo.org/archive/?book=d229ebbd15)

Volvo 1993 940 B230FD의 QA1은 **ECU 하네스의 MFI·DI·파워스테이지 어댑터 → 연장 하네스 → 분기함 → Volvo ST** 연결을 설명한다. TA1은 그 진단 흐름에서 `IDLING`을 확인한다. V 절은 테스터가 신호를 계측하며 **DI만 연결해도 공회전 접점이 표시**된다고 명시한다. 같은 절은 MAF를 MFI 7 대 접지, 배터리를 MFI 35 또는 DI만 연결 시 DI 6에서 측정한다고 설명한다. 두 ECU를 모두 연결했을 때 MFI를 우선한다는 설명은 RPM과 배터리 전압에 해당한다. [1993 940 QA1 연결](https://lemon-manuals.org.ua/Volvo/1993/940%20L4-2320cc%202.3L%20SOHC%20VIN%2083%20B230FD/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Scan%20Tool%20Testing%20and%20Procedures/Q.%20Volvo%20Scan%20Tool%20%28ST%29/QA.%20Connecting%20The%20Volvo%20Scan%20Tool%20%28ST%29/) · [1993 940 V 표시 항목](https://lemon-manuals.org.ua/Volvo/1993/940%20L4-2320cc%202.3L%20SOHC%20VIN%2083%20B230FD/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Scan%20Tool%20Testing%20and%20Procedures/V.%20Monitor%20Test%20Volvo%20ST/)

940 계열에서 확인한 역사적 Monitor Test는 인라인 계측 경로를 사용한다. 1994년판 SB 28-914의 적용표에서도 LH/EZK 계측 행의 **카세트 9510022-8, LH 어댑터 9510019-4, EZK 어댑터 9813055-2**와 별도 DLC 진단 행의 **OBD 카세트 9511425-2, 리드 9511340-3**을 구분한다. 어댑터 내부의 공회전 신호 결선과 처리 위치, 두 ECU 연결 시 `IDLING` 신호 선택, 대상 B230FB의 DLC 데이터 전송은 별도 검증이 필요하다. 이 근거를 `python3 sensor_reference.py --spec vst`에서 EA1과 940 인라인 계측 항목으로 조회할 수 있다. [SB 28-914 1994년 적용표](https://charm.li/images/IMP68Q313/euro650/627692823/)

## 진단 소켓에서 확인된 기능

| 기록 경로 | 문헌 근거 | 대상 모듈에서 미확인인 것 |
| --- | --- | --- |
| 연료 LH 12 → A2 | 1994년식 배선도 22쪽. 900 시리즈 ST 117–118쪽에 1세대 방식의 코드 조회·삭제, MOD 2 입력 확인, MOD 3 순차 출력 시험이 나온다. | 935의 전체 응답 목록과 장착 사양별 시험 항목 |
| 점화 EZK 1 → A6 | 1994년식 배선도 34쪽. ST 119–120쪽에서 MOD 2는 RPM·TPS 공회전 입력을, MOD 3은 EGR 제어기를 다룬다. | 175의 실제 응답 및 대상 차량의 전기식 EGR 장착 여부 |
| 고속 모드·DTM 4–6 | 1991년 도입된 Volvo Diagnostics I 2세대는 모듈에 따라 속도 변경·개별 구동·입출력값 조회·데이터 입력을 지원한다. | 935와 175 각각의 지원 여부, 명령·응답, 선로의 전압·극성·시간 허용오차 |

볼보 회고 자료는 1세대 도입을 **1988년**, Scan Tool 설명은 **1989 모델연도**로 표기한다. 1991–92년 M1.8 등 공급사별 직렬 방식, 1996년 일부 시스템의 공통 7번 선로, 1999년 CAN 도입은 각각 해당 시스템의 연혁이다. 1994년이라는 연식만으로 기능을 선택할 수 없다. [Volvo 진단 세대 설명](<https://charm.li/Volvo/2001/S60%202.4%20L5-2.4L%20VIN%2061%20B5244S/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Initial%20Inspection%20and%20Diagnostic%20Overview/Diagnosis/Diagnostic%20Versions%20and%20Communication%20Methods/>)

**1993년 2월 북미 SB 28-111에서 추가 확인한 사항.** OBD 고장코드용 카세트는 영어판 9511337-9, 프랑스어판 9511338-7이다. 진단기 프로그램이 지원 모듈에서 통상 속도의 10배를 선택하며 전환에 약 25초가 걸린다고 설명한다. 연결 절의 별도 리드는 9511340-3이다. 개요가 명시하는 엔진에는 B230F·FT·B234F·B6304F가 있으며 B230FB 및 935/175 개별 번호는 없다. 이 수치는 대상의 통신 속도 설정값으로 사용할 수 없다. [SB 28-111 개요](<https://charm.li/Volvo/1991/240%20L4-2.3L%20SOHC%20VIN%2088%20B230F/Repair%20and%20Diagnosis/Technical%20Service%20Bulletins/All%20Technical%20Service%20Bulletins/Scan%20Tool%20-%20Usage%20During%20Trouble%20Code%20Diagnostics/Overview/>) · [OBD 리드 연결 절](<https://charm.li/Volvo/1991/240%20L4-2.3L%20SOHC%20VIN%2088%20B230F/Repair%20and%20Diagnosis/Technical%20Service%20Bulletins/All%20Technical%20Service%20Bulletins/Scan%20Tool%20-%20Usage%20During%20Trouble%20Code%20Diagnostics/Connection%20of%20Vst/>)

## 점멸과 측정 박스

TP31361/1 인쇄 24·26·29·31쪽의 240 연료계 절차에서 버튼을 한 번, 두 번, 세 번 눌러 DTM 1·2·3을 선택한다. 한 번 누르는 시간은 1–3초, 세 자리 코드의 숫자 묶음 사이는 3초다. 28쪽 코드 삭제 설명은 각각 5초 초과 두 번이며, 첫 입력을 놓고 3초 뒤 켜지는 LED가 두 번째 입력의 기준이다. TP32134/1 41–42쪽은 코드 조회를 약 1초, 삭제 각 입력을 약 5초로 표기한다. 이 차이를 판본별로 기록했다. 점멸 하나의 폭, 선로 극성·임계전압, 대상 수신기의 허용오차는 빈 값으로 둔다. [TP31361/1 고정본](https://github.com/redblockpowered/lh-jetronic/blob/18cd59919784a22df038236d8d6df50f1b328944/oddities/LH2.4%20Fault%20Tracing.pdf) · [TP32134/1 수동 조회](https://www.240.se/litteratur/tp32134.pdf#page=43)

1994 940 B230FT의 OBD 본문은 **1~9 범위의 세 자리와 자리 사이 3초**, 소켓 **2 연료분사**, **6 점화**, 기능 **1 저장 코드 조회·2 입력 확인·3 출력 시험**을 설명한다. 1993 B230FD CB1–CB6는 소켓과 기능을 교차 확인한다. 같은 제조사 문헌의 비교이며, 대상 B230FB의 실제 시간 허용오차와 지원 기능은 미확인이다. 디코더는 기록에서 검증한 타이밍을 입력받는다. [1994 B230FT OBD](https://lemon-manuals.la/Volvo/1994/940%20L4-2320cc%202.3L%20SOHC%20Turbo%20VIN%2086%20B230FT/Repair%20and%20Diagnosis/Powertrain%20Management/Description%20and%20Operation/On%20Board%20Diagnostic%20System/) · [1993 B230FD CB1–CB6](https://charm.li/Volvo/1993/940%20L4-2320cc%202.3L%20SOHC%20VIN%2083%20B230FD/Repair%20and%20Diagnosis/Powertrain%20Management/Computers%20and%20Control%20Systems/Testing%20and%20Inspection/Reading%20and%20Clearing%20Diagnostic%20Trouble%20Codes/CB.%20Manual%20Initiation/)

TP32134/1 26쪽의 흐름은 연료·점화 고장코드 기록에서 시작해 증상이 남으면 증상표로, 그래도 남으면 측정 박스로 이어진다. **168쪽은 VST와 측정 박스를 동시에 연결하면 측정값이 틀릴 수 있다고 명시한다.** 182쪽은 ECU 어댑터가 물린 상태에서 테스터 전원이 빠지면 제어계에 영향을 줄 수 있다고 설명한다. 소프트웨어에서는 두 출처의 기록을 함께 검토할 수 있다. 입력 회로를 설계할 때에는 연결 상태와 전원 OFF 상태의 부하를 각각 검증해야 한다. 차량 측 추가 배선은 설계에서 제외한다. [정비 흐름도](https://www.240.se/litteratur/tp32134.pdf#page=28) · [측정 박스 주의](https://www.240.se/litteratur/tp32134.pdf#page=170) · [VST 어댑터 조건](https://www.240.se/litteratur/tp32134.pdf#page=184)

## 남은 자료와 적용 상태

1. **LH 9510019-4 및 EZK 9813055-2의 내부 결선과 신호 처리**가 우선이다. 700/900 적용표와 200용 SM 28-209에서 어댑터 번호가 일치한다. 두 매뉴얼은 VST 어댑터의 핀 재배열과 필터링을 설명한다. 팬 표시 등 어댑터 판본 차이도 있다. B230FB에 해당하는 정확한 핀 대응, 필터 특성과 무전원 부하는 계속 미확인이다. [Volvo SM 28-209](https://www.240.se/litteratur/sm28-209.pdf) · [700/900 적용표](https://charm.li/images/IMP68Q313/euro650/627557155/)
2. **LH/EZ 계측 카세트 No. 5의 해당 판본과 IAC·온도 환산 근거**가 필요하다. 적용표의 후보는 9510022-8·9510023-6이다. 기존 M1.8 ROM의 대상은 Motronic이며, SB 28-111의 카세트는 OBD 코드용이다. 스웨덴어 자료 색인에는 88725가 VST 설명서로 실려 있다. 해당 본문과 판매 기록의 영문 2판 간 판본 관계는 미확인이다. 700/900 정비 문서 TP32043/1도 추적 대상이다. [설명서 색인](https://www.240.se/litteratur/service200.htm) · [기존 부품·카세트 대조](DIAGNOSTIC_SOURCE_REVIEW.md)
3. **대상 935/175에서 취득한 기존 원시 파형**에는 소켓·모듈 번호·시간축·전압 기준·운전 조건이 필요하다. 확보하면 오프라인에서 점멸 구간과 전기적 타이밍을 검토할 수 있다. 두 모듈의 고속/DTM 4–6 지원은 미확인이다. 실차 연결과 능동 명령은 비활성이다.

기존 보고서의 4/12는 당시 선정한 문헌 조사 항목의 집계다. 이 대조로 추가한 것은 문헌상 표시 출처·모드 범위·검증 공백이다. 벤치·차량 측정 결과는 없다. 개발용 참조는 `python3 sensor_reference.py --vst-report`로 조회한다. 원본·OCR은 로컬에 두고 공개 가능한 명세에는 출처·쪽·검증 범위를 기록했다. [개발용 명세](../research/vst/report01.json)

## 이관 자료 후속 대조

SM 2-28-201의 정정된 2쪽에서 **240 B230F EZ116K 소켓 6**의 LED 점등 약 0.5초, 같은 숫자 안의 소등 약 0.5초, 숫자 사이 2.5–3초를 확인했다. 조회 명세의 `ignition_led_reference`에 추가했다. 935·175 선로의 전압 파형과 허용오차는 미확인이다. [원본 2쪽](https://www.240.se/litteratur/sm28-201.pdf#page=2) · [코어 ZIP과 점화 이관본의 검증 결과](CORE_POWER_STAGE_AUDIT.md)
