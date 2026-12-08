# ShiftStocks 사이트 분석 (2026-12-04)

표기: [실행] Playwright headed 모드의 연습에서 확인 / [코드] 번들(`/assets/index-D83e3goz.js`) 정적 분석, 실행 미확인

표본: 연습 8판 전체 + 1판의 3분기 (35분기, 기사 노출 280건). 원자료 `data/practice.jsonl`, 화면 `data/screens/`, 스크립트 `analysis/`.

## 0. 다음 분기 등락의 사전 노출 가능성 [코드, 미검증]
- 등락은 `contest.outcome`(대회), `practice.advance`(연습) 응답으로 받는다.
- `practice.start` 응답은 `token`, `quarters`, `news`뿐이다. 화면에 오는 데이터에서 미래 등락은 보지 못했다 [실행]. 토큰 내부는 해석하지 않았다.
- 마감 전에 위 요청을 직접 호출하면 서버가 거절하는지는 **시험하지 않았다**. 이전 연습 토큰의 재사용 여부도 같다.
- 봇에서 사용하지 않는다.

## 1. 데이터 출처
| 데이터 | 출처 | 근거 |
|---|---|---|
| 종목 15개 초기값 | JS 번들 | [코드] |
| 연습 뉴스·등락 | `POST /api/game` : `practice.start`, `practice.advance` (복구 시 `practice.news`) | start·advance [실행] |
| 대회 뉴스·등락 | `POST /api/game` : `contest.start`, `contest.news`, `contest.outcome` | [코드] |
| 대회 참가·상태·순위 | Supabase RPC : `join_contest`, `get_round_state`(2.5초 폴링), `finish_round`, `submit_score`, `forfeit_contest`, `get_leaderboard` | [코드] |

- 기사 필드: `id, quarter, headline, subheadline, body, author, publishedAt, sector`. 대상 종목 필드는 없다 [실행].
- 등락 응답: `changes`(종목별 %), `flippedArticleId`, 연습은 다음 `news`와 새 `token` [실행].
- 새 가격 = 이전 가격 × (1 + 등락%), 100원 단위 반올림, 최저 100원 [코드].

## 2. 저장소 [코드, 키 일부는 실행]
| 위치 | 키 | 내용 |
|---|---|---|
| localStorage | `shiftstocks-game` | userName, phase, mode, contest, currentYear/Quarter, quarterStartedAt, roundSubmitted, penalties, practiceToken 등 |
| localStorage | `shiftstocks-portfolio` | cash, positions, transactions, prevQuarterPositions |
| localStorage | `shiftstocks-market` | stocks(priceHistory 포함), currentNews, selectedStockId, lastFlipped, lastFlippedArticle |
| localStorage | `shiftstocks-device-token` | 대회 참가 기기 식별 |
| localStorage | `shiftstocks-pending-forfeit` | 전송 대기 중인 포기 요청 |
| sessionStorage | `shiftstocks-session` | 새 세션 표시 |

**복구 주의 [코드]:** 새 브라우저 세션에서는 `game`, `portfolio`, `market`을 지운다. 예외는 대회 모드의 lobby·playing·advancing 상태다. 대회 중에는 같은 브라우저 프로필을 유지해야 한다.

## 3. 규칙
- 시작 자본 10,000,000원, 4분기 [실행].
- 수수료 없음: 매수·매도 금액이 단가×수량과 일치 [실행].
- 이번 분기 매수분은 "매도 가능 0주", 다음 분기부터 매도 가능 [실행].
- 공매도 없음: 보유 수량까지만 매도 [코드]. 매수는 현금 한도까지 [실행: `최대 N주`].
- 대회 기본값: 분기당 300초, 페널티 25%. 관리자가 변경할 수 있으므로 참가 응답의 `roundSeconds`, `penaltyRate`를 읽는다 [코드].
- 모든 참가자가 마감하면 제한시간 전에도 넘어간다 [코드].
- 연습은 제한시간이 없다 [실행]. 타이머는 연습으로 시험할 수 없다.

## 4. 마지막 분기 후 가격 반영 [실행]
**반영된다.** 최종 `priceHistory`에 `Y1Q4` 가격이 추가되고 값이 변한다.

## 5. 기사 풀과 등락
- 280건 중 고유 제목 156개. 같은 제목의 본문은 항상 같다. id는 같은 제목에서도 달라지는 경우가 있어 **식별자로 쓸 수 없다**.
- 판마다 처음 보는 기사 (32건 중): 24→23(2판) … 14, 18, 11, 10, 12. 새 기사 비율이 줄고 있어 풀은 유한해 보이지만, **전체 크기는 아직 모른다.**
- 35분기 중 27분기에 `flippedArticleId`가 있었다. 기사 하나의 결과가 뒤집히는 장치다.
- 같은 기사라도 **등락 크기는 매번 다르다.** 예: 화물 총파업 63~71% / 78~81%.
- 방향은 대체로 반복되지만 예외가 있다. 뒤집힘 표시가 있는 분기에는 반대로 나온 사례가 있고, 표시가 없어도 방향이 갈린 사례가 있다(기준금리 인하 → 기술). 원인(다른 섹터 기사 영향, 무작위성)은 미확인.
- 등락 절댓값: 중앙값 33%, 상위 10% 경계 78%, 최대 90%.

### 500% 목표 참고
분기마다 가장 많이 오른 종목에 전액 투자했다고 가정한 **사후 상한**(8판): 45M, 64M, 80M, 85M, 88M, 89M, 115M, 122M. 결과를 미리 알아야 가능한 값이며 기대 성과가 아니다.

## 6. 셀렉터
| 동작 | 셀렉터 | 상태 |
|---|---|---|
| 이름 | `get_by_placeholder("홍길동")` | [실행] |
| 모드 | `get_by_role("combobox", name="참가 방식")` : `연습`/`대회` | [실행] |
| 연습 시작 | button `주식 거래 시작하기` | [실행] |
| 대회 코드 / 참가 | `get_by_placeholder("코드를 입력하세요")` / button `대회 참가하기` | [실행: 화면만, 참가 안 함] |
| 화면 이동 | link `홈` / `거래` / `뉴스` (주소 직접 이동 대신 링크 사용) | [실행] |
| 기사 | `/news`의 `main` 안 button 8개. 본문은 `practice.advance`/`start` 응답과 `currentNews`에도 있음 | [실행: 목록] |
| 종목 선택 | button, 이름에 종목명 포함 (`초콜릿`) | [실행] |
| 매수/매도 탭 | `get_by_role("tab", name="매수"|"매도")` | [실행] |
| 수량 | `get_by_role("textbox", name="수량")`, button `최대 N주` | 입력 [실행] |
| 주문 | button `매수`/`매도` (`exact=True`) | [실행] |
| 확인창 | heading `매수 주문 확인`/`매도 주문 확인` → button `매수 실행`/`매도 실행`, `취소` | [실행] |
| 분기 마감 | 연습: button `다음 분기로`, 마지막은 `마지막 분기 마감`. 대회: `이번 분기 마감` | 연습 [실행], 대회 [코드] |
| 마감 확인창 | 연습: `진행하기`, 마지막·대회: `마감하기` | 연습 [실행], 대회 [코드] |
| 결과 팝업 | heading `YEAR 1 · Qn 시작`, button `… 거래 시작 →` | [실행] |
| 최종 결과 | `get_by_role("dialog", name="최종 결과")`, `최종 총 자산` | [실행] |
| 대회 대기실, 순위 발표, `다른 참가자 기다리는 중` | | [코드] 또는 미확인 |

## 7. 요청 제한
- 2026-12-04 첫 시도에서 `practice.start`가 429였고, 사용자가 해결한 뒤 정상 동작했다. 이후 9판을 20초 간격으로 진행하는 동안 429는 없었다.
- 한도 수치는 모른다.
