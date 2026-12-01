# LH 2.4 커넥터 첨부 도면 검토

사용자 첨부 도면은 Volvo 940 **B230F/FT**로 표기되어 있으며, 커넥터 그림은 배선 하네스 정면 기준이다. 왼쪽 열은 19–35, 오른쪽은 1–18이다. 제작자와 판본은 미확인이다. 원본 이미지와 35개 핀 관찰 기록은 로컬에 보관했다. 모든 핀의 1994 B230FB/AW Bosch 0280000935 적용 상태는 `UNVERIFIED`다.

| 검토 항목 | 개발에서 사용할 근거 |
| --- | --- |
| LH 1, LH 25 | ipdown과 각각 RPM 입력 및 EZK 방향 부하 출력 기능이 일치한다. Digital Breakout Box 오프라인 채널 후보로 기록했다. |
| LH 18, LH 34 | 인젝터 펄스 및 VSS의 오프라인 트립 분석 입력 후보로 기록했다. 전기적 입력 조건과 펄스 보정값은 별도 검증한다. |
| LH 12, LH 16 | LH 12의 DLC 역할은 두 자료가 일치한다. LH 16은 첨부가 일부 모델 진단용, ipdown이 미사용 L-line으로 표기하므로 VST 핀 매핑은 보류한다. |
| LH 19, LH 30 | LH 19는 접지 위치 서술이 다르다. LH 30의 START 요청 경로는 아래 Mitchell 배선도에서 대조했다. 대상 AW의 레버 위치별 전압은 미확인이다. |

ipdown LH 2.4 PDF 1–4쪽 및 EZ116K PDF 7–8쪽과 대조했다. 현재 오프라인 검토에 활용하며, 실차 핀 매핑과 연결 판단에는 정확한 연식·엔진·변속기 배선도가 필요하다.

```sh
.local/tools/sqlite/sqlite3 -header -column .local/evidence.sqlite3 \
  "SELECT pin, source_function, review_note, target_status FROM connector_pin_observations WHERE source_id='owner-lh24-940-b230f-ft-pin-functions' ORDER BY pin;"
```

## 오프라인 센서 참고 조회

원본 이미지에서 대조한 측정 조건 17건을 연구 DB에 입력했다. 출력에는 모듈, 핀, 운전 상태, 측정 기준점, 출처 SHA-256, 적용 상태와 주의 사항이 포함된다.

```sh
python3 sensor_reference.py
python3 sensor_reference.py --signal rpm
python3 sensor_reference.py --signal ect
```

조회 결과는 채널 설계와 오프라인 비교에 사용한다. 대상 935/175의 고장 판정 임계값과 하드웨어 입력 한계는 별도 검증이 필요하다.

## 1994년식으로 제공된 LH 배선도 22쪽

첨부 페이지 제목은 LH-jetronic 2.4 MFI이며 B230FB와 AUTO 분기가 명시되어 있다. 원본과 SHA-256을 보존했다. 표지와 판본 정보, 적용 시장, 대상 차량 커넥터 실물 방향은 미확인이다.

| LH 4/23 핀 | 22쪽에서 추적한 경로 |
| --- | --- |
| 1 | EZK 4/10:17에서 오는 Y-GR RPM 신호. |
| 12 | GN-W 진단선이 17/11 소켓 A의 단자 2로 이어진다. |
| 13 | 7/16 온도 센서에서 들어오는 GR-W. 센서의 별도 경로는 EZK 4/10:2로 이어진다. |
| 18 | 인젝터 8/6–8/9의 공통 GR 제어선. GN 공급선과 구분된다. |
| 25 | EZK 4/10:8로 가는 Y 부하 신호. |
| 30 | P-W 선이 C3:5를 거쳐 시동 회로 분기점으로 이어진다. Mitchell PDF 14·15·56쪽의 START 요청 및 인터록과 대조했다. |

RPM과 부하 경로는 앞서 기록한 B230F/FT 참고표와 일치한다. 이 페이지는 회로 경로의 근거이며, 보호 한계나 VST 프로토콜의 근거는 별도로 확보한다. LH 35핀 하네스 정면도는 위 첨부 자료에서 확보했다. 대상 차량 실물의 키잉과 단자 각인, Volvo 도면의 판본 표지가 다음 확인 대상이다. EZ116K와 자동변속기 시동 인터록은 아래 자료와 대조했다.

## 1994년식 배선도 부품표

첨부 3장의 원본과 SHA-256, OCR TXT/TSV를 로컬에 보존했다. 연구 DB의 `wiring_component_index`에는 22쪽 해독과 진단기 개발에 관련된 식별자 44개를 이미지와 대조해 등록했다. 두 번째와 세 번째의 171/173, 172/173 표기는 PDF 뷰어 위치다.

`4/23:12`의 `4/23`은 LH ECU의 부품 코드이며 `12`는 단자다. `17/11`은 OBD 진단 커넥터, `17/1`은 시동 모터 작동용 서비스 커넥터다. `3/40`은 자동변속기 시동 금지 스위치다. START 요청과 시동 금지 스위치가 놓인 구간은 아래 Mitchell 배선도에서 대조했다. OCR에 남은 전체 행과 판본·시장 적용성은 추가 확인이 필요하다.

```sh
.local/tools/sqlite/sqlite3 -readonly -header -column .local/evidence.sqlite3 \
  "SELECT designator, description, page_label FROM wiring_component_index WHERE designator IN ('4/23','4/10','17/11','17/1','3/40');"
```

### VSS 후보 반영

같은 인쇄 22쪽의 PDF 확대본에서 LH 34번의 VO-W 선이 C3:25를 거쳐 계기판 교차 참조 5/1E로 이어지는 것을 확인했다. Mitchell PDF 34쪽은 계기판 쪽 출력을 E2로 명시한다. `python3 sensor_reference.py --signal vss`로 두 도면의 경로와 출처를 조회할 수 있다. 대상 실물의 단자 각인, 입력 전기 조건과 거리당 펄스 보정은 별도 검증 항목이다.

## EZ116K 점화 회로 34쪽

첨부 34쪽에 B230FB가 포함되어 있다. 원본을 보존하고 회로 12건을 연구 DB에 등록했다. LH 22쪽과 RPM, 부하, ECT 경로가 일치한다.

| 신호 | 도면에서 확인한 연결 |
| --- | --- |
| RPM·부하 | EZK 17 → LH 1(Y-GR), LH 25 → EZK 8(Y). |
| ECT | 센서 7/16에서 EZK 2(R-SB), LH 13(GR-W)로 각각 연결된다. |
| 크랭크 센서 | 센서 7/25에서 C156을 거쳐 EZK 10(R), 23(BL)로 이어진다. 실드 SB는 EZK 11에 연결된다. |
| 진단 | 34쪽의 EZK 1(Y-R)은 17/11의 소켓 A 단자 6, 22쪽의 LH 12(GN-W)는 A 단자 2에 연결된다. |
| 점화 | EZK 16(GR)은 점화 파워스테이지 4/15로 이어진다. |

이 경로들은 오프라인 모델과 채널 요구사항에 활용한다. 실물 단자, 크랭크 신호 극성, 허용 입력 범위와 VST 통신은 추가 검증이 필요하다.

## Mitchell 1994 Volvo 940 배선 PDF

`02_1994_940_Wiring.pdf`의 60쪽과 SHA-256이 Core 색인의 `volvo_940__1994.pdf`와 일치한다. 제목은 PDF의 내장 텍스트에서 가져왔고, 도면에는 300 dpi OCR을 적용했다. 60쪽의 제목과 본문을 DB에 등록하고 TXT·TSV를 로컬에 보존했다. 아래 경로는 확대 도면으로 대조했다. 번호는 Mitchell PDF의 실제 쪽 순서이며 위 Volvo 인쇄 쪽 번호와 구분한다.

| Mitchell PDF 쪽 | 회로 대조와 적용 |
| --- | --- |
| 7, 14–15 · 엔진 진단선 | LH 12 → A2, EZK 1 → A6이 Volvo 도면과 일치한다. LH 12 선색은 7쪽 GRN/GRY와 14–15쪽 GRN/WHT가 다르다. 식별에는 모듈 단자와 DLC 위치를 사용하고 실물 연속성을 확인한다. |
| 14–15 · LH/EZK | RPM은 EZK 17 → LH 1, 부하는 LH 25 → EZK 8, ECT는 센서 1 → LH 13과 센서 2 → EZK 2로 각각 이어진다. LH 18은 인젝터 공통 제어선이다. |
| 14–15 · 크랭크 센서 | 센서 1(RED) → EZK 10, 센서 2(BLU) → EZK 23, 센서 3(BLK) → EZK 11 실드 경로를 확인했다. 15쪽의 G115 접지 분기는 TPS 접지에 연결돼 있다. D0 v0.3에 적힌 크랭크 실드와 G115의 관계는 이 도면으로 뒷받침되지 않는다. |
| 14–15, 34 · 차속 | VSS 센서는 계기판 D 커넥터 1·2번에 들어간다. 계기판 E2의 VIO/WHT 출력은 LH 34로 이어지며 오버드라이브 릴레이 6번으로 분기한다. LH 34는 계기판에서 나온 차속 신호를 관측하는 후보이며 거리당 펄스는 별도 보정한다. |
| 14–15, 54, 56 · START와 P/N | LH 30의 PNK/WHT 경로가 시동 스위치 50번 요청 분기에 이어지는 것을 확인했다. 56쪽은 스타터 쪽에 시동 금지 스위치를 그리고, 54쪽은 브레이크와 P 위치 해제용 변속 레버 잠금 회로를 별도로 보여 준다. LH 30의 상태만으로 스타터 작동이나 레버 위치를 판정할 근거는 부족하다. |

Mitchell의 LH-Jetronic 엔진 페이지를 사용해 Volvo B230FB 인쇄 22·34쪽을 대조했다. PDF에는 Regina와 Turbo 회로도 포함된다. 대상 차량의 하네스 키잉, P/N 위치별 전압, 차속 보정값, A2·A6 신호 레벨은 미검증이다.

```sh
python3 sensor_reference.py --signal vss
python3 sensor_reference.py --signal start-pnp
python3 sensor_reference.py --signal crank
.local/tools/sqlite/sqlite3 -readonly .local/evidence.sqlite3 \
  "SELECT pdf_page, ocr_text FROM manual_reference_pages WHERE source_id='owner-mitchell-1994-940-wiring-pdf' AND pdf_page=34;"
```
