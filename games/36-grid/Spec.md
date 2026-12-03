# 36-Grid — Spec (기술 명세)

최종 수정: 2026-12-03 · 구현 기준 문서. 요구사항의 배경은 `PRD.md`, 작업 현황은 `task.md` 참고.

## 1. 구성

```
36-grid/
├─ server.js           게임 서버(HTTP + WebSocket + 게임 로직). 외부 패키지 없음
├─ public/index.html   클라이언트 전체(마크업, 스타일, 스크립트 한 파일)
├─ tools/gen_characters.py  캐릭터 SVG 생성(12종 × 색 3가지)
├─ package.json      호스팅 서비스용 시작 설정
├─ test/bots.js        봇 부하·규칙 테스트(Node.js 22 이상)
├─ 튜토리얼.png         한 장짜리 게임 방법 이미지
├─ PRD.md      무엇을 만드는가(개요, 목표, 타겟, 프로젝트 명세)
├─ Spec.md     어떻게 구현했는가(이 문서)
├─ task.md     작업 현황
├─ CLAUDE.md   이 저장소에서 작업하는 Claude를 위한 안내
├─ README.md   실행 방법과 규칙 요약
```

- 런타임: Node.js 18 이상(서버), 최신 Chrome·Edge·Safari·Firefox(클라이언트).
- 실행: `node server.js`. 환경 변수 `PORT`(기본 3000), `SPEED`(모든 시간을 N배 빠르게, 테스트용).
- 방은 서버 프로세스당 하나. 상태는 모두 메모리에 있고 서버를 끄면 사라진다.

## 2. 아키텍처

- **서버 권위:** 클라이언트는 의도(방향, 채팅 등)만 보내고, 좌표·충돌·탈락·점수는 서버가 계산한다.
- **전송:** WebSocket(`/ws`) 텍스트 프레임에 JSON. RFC 6455 핸드셰이크와 프레임 파싱을 `server.js`에 직접 구현했다(마스킹, 조각 프레임, ping/pong, close 처리. 64KB 초과 프레임과 비마스킹 프레임은 연결 종료).
- **상태 동기화:** 변경이 있을 때만 50ms 간격으로 전체 스냅샷을 모든 연결에 보낸다(36명 기준 약 1.1KB).
- **시간:** 스냅샷의 `now`로 클라이언트가 서버 시각 차이를 추정한다(관측값 중 최댓값 사용). 카운트다운은 `endsAt` 기준으로 클라이언트가 그린다.
- **보호 장치:** 연결당 초당 60건 초과 메시지 무시, 20초마다 ping.

### HTTP 엔드포인트

| 경로 | 응답 |
| --- | --- |
| `/`, `/index.html` | 클라이언트 페이지 |
| `/health` | `{phase, players, connections}` |
| `/ws` | WebSocket 업그레이드 |

## 3. 좌표와 상태

- 칸 번호 `c = y * 8 + x` (0~63), `x`·`y`는 0~7.
- `ringOf(c) = max(|x-3.5|, |y-3.5|)`: 값이 클수록 바깥 줄.

### 게임 상태 `G`

| 필드 | 설명 |
| --- | --- |
| `phase` | `lobby` \| `warn`(예고) \| `settle`(정산) \| `ended` |
| `round`, `gameNo` | 현재 라운드, 몇 번째 판 |
| `tiles` | 남아 있는 칸의 집합 |
| `fall` | 이번 폭발과 함께 사라질 칸 |
| `bombs`, `bombCount` | 현재 공개된 불구덩이, 이번 라운드 총 개수 |
| `special`, `hideAt`, `wildPending` | 특수 라운드 종류, 암전 숨김 시각, 들불로 번질 남은 칸 수 |
| `items` | 칸 → `shield` \| `teleport` \| `freeze` \| `swap` \| `flame` |
| `carrier`, `flameBy` | 폭탄 돌리기 라운드의 폭탄 보유자 id, 화염으로 생긴 불구덩이 칸 → 사용자 id |
| `votes`, `ghost` | 탈락자 id → 투표한 칸, 투표로 정해진 칸 |
| `pushDeaths` | 이번 라운드에 밀려 떨어져 탈락한 사람 수(무탈락 라운드 판정용) |
| `endsAt`, `hostId`, `lastDead`, `rematch`, `ranking` | 단계 종료 시각, 진행자, 직전 탈락자, 재대결 여부, 결과 |

### 플레이어

`id, token, name, look, x, y, alive, connected, lastMove, moves, outRound, cause, items[], kills, hitBy, noHotUntil, frozenUntil, pushReadyAt, score, wins, lastChat, lastEmote, discAt`

- `token`은 재접속용 비밀값(24자리 16진수). 클라이언트는 `sessionStorage`에 보관하므로 탭마다 별개의 플레이어가 된다.

## 4. 라운드 알고리즘 (`nextRound`)

기호: `T` = 남은 칸 수, `A` = 생존자 수.

1. **무너질 칸 수 `K`**
   - `cap = max(2, ceil(T × crumbleMaxRatio))`
   - `K = min(cap, max(0, T − A × tilesPerAlive))`
   - 직전 라운드에 탈락자가 없었으면(폭발 탈락과 밀려 떨어진 탈락 모두 0) `K = max(K, idleCrumble)`
   - 불구덩이도 무너짐도 없는 라운드가 되면 `K = 1`
   - `K = min(K, T − 1)`
   - 남은 칸을 `ringOf` 내림차순(같은 줄 안에서는 무작위)으로 정렬해 앞에서 `K`개를 고른다.
2. **불구덩이 수** (`R = T − K`)
   - `ratio = min(fireRatioMax, fireRatioStart + fireRatioStep × (round − 1))`
   - `fire = min(max(1, floor(R × ratio)), max(0, R − A))`
3. **유령 투표:** 탈락자의 표 중 남은 칸에 대한 것만 집계해 최다 득표 칸을 고른다(동률은 무작위). `fire > 0`이면 그 칸을 불구덩이에 포함하고, `fire = 0`이면 무너질 칸 하나와 맞바꾼다.
4. **특수 라운드:** `round % specialEvery == 0`이면 `fire ≥ 2`일 때 `dark`·`wild`·`confuse`·`hot` 중 무작위, 아니면 `confuse`·`hot` 중 무작위. 생존자가 `hotMinAlive`(4)명 미만이면 `hot`은 후보에서 뺀다.
   - `hot`: 생존자 중 무작위 한 명을 `carrier`로 지정한다. 보유자가 다른 사람이 있는 칸으로 이동을 시도하면(밀치기 여부와 무관) 그 사람이 보유자가 되고, 넘긴 사람은 `hotPassLockMs` 동안 되받지 않는다. 폭발 때 보유자는 탈락(원인 `폭탄`, 방패로 방어 가능).
   - `wild`: 불구덩이의 60%만 먼저 공개하고, 예고 시간의 절반 시점에 나머지를 기존 불과 상하좌우로 맞닿은 칸에서 우선 골라 추가한다(총 개수는 동일).
   - `dark`: `darkShowMs` 이후에는 스냅샷에 `bombs`를 비워 보내고 `hidden: true`로 표시한다.
   - `confuse`: 예고 단계 동안 서버가 이동 방향을 반전한다.
5. **아이템:** `A ≥ itemMinAlive`이면 불구덩이도 무너질 칸도 아닌 빈칸에 `1 + floor(A / itemPerAlive)`개를 놓는다. 종류 비중은 방패 3, 순간이동 2, 얼음 2, 자리 바꾸기 2, 화염 1.
6. **예고 시간:** `max(warnMinMs, warnStartMs − warnStepMs × (round − 1))` 뒤에 `explode`.

### 폭발 (`explode`)

- 갈라진 칸 위의 생존자는 탈락(원인 `무너진 칸`, 방패 무효).
- 불구덩이 위의 생존자는 `items`에 `shield`가 있으면 하나를 잃고 생존, 아니면 탈락(원인 `불구덩이`). 폭탄 보유자도 같은 방식으로 판정한다(원인 `폭탄`).
- 처치 판정: 탈락한 칸이 화염으로 생긴 칸이면 화염 사용자, 아니면 `hitBy`가 이번 라운드의 기록일 때 그 공격자에게 `kills`를 1 올리고 `kill` 메시지를 모두에게 보낸다.
- `fall`을 `tiles`에서 제거하고 아이템을 비운다.
- 생존자 전원이 동시에 탈락하면 아무도 탈락시키지 않고 가운데 판(8명 이하 4×4, 20명 이하 6×6, 그 외 8×8)에 무작위로 다시 배치한다.
- 생존자가 1명 이하면 `endGame`, 아니면 `settleMs` 뒤 다음 라운드.

### 종료와 점수 (`endGame`)

- 순위 = `1 + (나보다 오래 버틴 사람 수)`. 같은 라운드 탈락자는 같은 순위.
- 점수 = `전체 인원 − 순위 + (1위면 winnerBonus) + kills × killBonus`. `score`에 누적한다.

## 5. 이동·밀치기·아이템 판정

`move` 처리 순서:

1. 생존 중이고 단계가 `lobby`·`warn`·`settle`인지, 얼어붙지 않았는지, 이동 대기(250ms, 허용 오차 20ms)가 지났는지 확인.
2. 혼란 라운드의 예고 단계면 방향을 반전.
3. 목적지가 판 안의 남은 칸이 아니면 무시.
4. 목적지에 사람이 있으면:
   - 내가 폭탄 보유자이고 예고 단계면 먼저 폭탄을 넘긴다(위 `hot` 참고). 밀치기 여부와 무관하다.
   - `push`가 아니거나 밀치기 대기 중이면 여기서 끝.
   - 그 방향으로 연달아 서 있는 사람들을 모두 모은다. 줄 끝 다음 칸이 구덩이나 판 밖이면(로비 제외) 맨 끝 사람은 즉시 탈락한다: 원인 `밀려 떨어짐`, 민 사람의 `kills` +1, `kill` 메시지 전송, `pushDeaths` +1, 생존자가 1명 이하가 되면 바로 `endGame`. 나머지는 한 칸씩 옮기고 `pushReadyAt = now + pushCooldownMs`. 밀린 사람마다 `hitBy`를 기록하고 알림을 보내며, 아이템 칸에 들어갔으면 줍는다.
5. 비어 있으면 이동하고 아이템 칸이면 줍는다.

줍기(`pickup`): `items`가 `maxItems`개 미만이면 끝에 추가하고 칸에서 지운다. 가득 찼으면 칸에 남겨 둔다.

사용(`use` → `useItem`): 생존 중이고, 얼어붙지 않았고, 단계가 `warn`·`settle`일 때만. `items`에서 방패가 아닌 가장 앞의 것을 꺼내 효과를 적용한 뒤 `fx`를 모두에게 보낸다.

- `shield`: `use`로는 쓰지 않는다. `explode`에서 자동으로 막고 하나를 소모하며 `fx`(`kind: shield`)를 보낸다.
- `teleport`: 갈라진 칸과 공개된 불구덩이를 제외한 무작위 빈칸으로 이동(없으면 갈라진 칸만 제외). 도착한 칸에 아이템이 있으면 줍는다.
- `freeze`: 체비쇼프 거리 `freezeRadius` 이내의 다른 생존자에게 `frozenUntil = now + freezeMs`. `hitBy`는 기록하지 않는다(처치 불인정). 연속 사용에 제한은 없다.
- `swap`: 맨해튼 거리가 가장 가까운 생존자(동률은 무작위)와 좌표를 맞바꾸고 `hitBy`를 기록한다.
- `flame`: `warn` 단계에서만. 상하좌우 칸 중 남은 칸이고 갈라진 칸도 불구덩이도 아닌 곳을 `bombs`에 추가하고 `flameBy`에 기록한다. 이 칸들은 "모두가 설 자리 보장" 계산에 포함되지 않는다.

탈락하면 갖고 있던 아이템은 사라진다. 밀치기가 성공해도 `fx`(`kind: push`)를 모두에게 보낸다.

## 6. 프로토콜

### 클라이언트 → 서버

| 메시지 | 필드 | 조건 |
| --- | --- | --- |
| `join` | `name`, `token?` | 토큰이 맞으면 재접속. 아니면 로비이고 정원 미만일 때 새 플레이어, 그 외 관전자. 이미 플레이어가 붙은 연결의 `join`은 무시 |
| `move` | `d`: `U`\|`D`\|`L`\|`R`, `push`: bool | 5장 참고 |
| `chat` | `text` | 80자, 0.7초 간격. 탈락자도 가능 |
| `use` | | 가진 아이템 사용. 생존자만, `warn`·`settle` 단계 |
| `emote` | `k`: 0~5 | 생존자만, 0.8초 간격 |
| `vote` | `c`: 0~63 | 탈락자만, `warn`·`settle` 단계 |
| `start` | | 진행자, 로비, 2명 이상 |
| `lobby` | | 진행자. 게임 중단 또는 결과 화면에서 로비로 |
| `resetScores` | | 진행자, 로비 |

### 서버 → 클라이언트

| 메시지 | 필드 |
| --- | --- |
| `hello` | `id`(관전자는 null), `token`, `max`, `cooldown`, `chat`(최근 30줄), `pushReadyAt` |
| `s` | 스냅샷(아래) |
| `chat` | `id`, `name`, `text`, `out`(게임 중 탈락자 여부) |
| `emote` | `id`, `k` |
| `kill` | `killer`, `kid`, `victim`, `vid`, `cause` — 처치 알림 |
| `fx` | `kind`(`shield`\|`teleport`\|`freeze`\|`swap`\|`flame`\|`push`\|`hot`), `id`, `name`, `x`, `y`, 종류에 따라 `tx`·`ty`(도착 칸), `hit`·`r`(얼음), `target`(상대), `count`(연쇄로 밀린 인원), `ids`(밀린 사람들의 id), `fell`(떨어져 탈락한 사람 id), `cells`(화염 칸) — 스킬 사용을 모두에게 알림 |
| `note` | `text` — 본인에게만 가는 알림(밀림, 아이템 획득, 방패) |
| `push` | `readyAt` — 본인의 밀치기 재사용 시각(서버 시각) |

### 스냅샷 `s`

`now, phase, round, gameNo, tiles[], fall[], bombs[], bombCount, hidden, special, ghost, rematch, endsAt, hostId, lastDead[], ranking, items[[c, type]], votes[[c, n]], carrier, players[[id, name, x, y, alive, connected, shield, frozen, score, items[], kills, look]]`

- `bombs`와 `ghost`는 암전으로 숨긴 동안 비어 있다. `fall`과 `items`는 예고 단계에만 채워진다.
- `ranking`(종료 시): `[{id, name, rank, round, cause, moves, kills, pts, total}]`.

## 7. 접속과 세션

- 새 연결은 `join` 전까지 관전 상태다.
- 연결이 끊기면 캐릭터는 제자리에 남는다. 로비에서는 10초 뒤 삭제하고, 게임 중에는 남겨 둔다.
- 진행자가 10초 이상 끊기면 접속 중인 다른 플레이어에게 넘어간다.
- 게임 시작 시 끊긴 플레이어는 제외하고, 전원을 시작 판 위 무작위 칸에 다시 배치한다.

## 8. 설정값 (`CONFIG`)

| 키 | 기본값 | 의미 |
| --- | --- | --- |
| `maxPlayers` / `minPlayersToStart` | 36 / 2 | 정원 / 시작 최소 인원 |
| `moveCooldownMs` | 250 | 이동 대기 |
| `warnStartMs` / `warnMinMs` / `warnStepMs` | 7000 / 3000 / 150 | 예고 시간 |
| `settleMs` | 3000 | 정산 시간 |
| `fireRatioStart` / `Step` / `Max` | 0.22 / 0.01 / 0.35 | 불구덩이 비율 |
| `tilesPerAlive` | 2 | 남은 칸 목표 = 생존자 × 이 값 |
| `crumbleMaxRatio` | 0.12 | 한 라운드에 사라지는 칸 상한 |
| `idleCrumble` | 1 | 무탈락 라운드 다음에 추가로 사라지는 칸 |
| `startSizes` | 8명 이하 4, 20명 이하 6 | 시작 판 크기 |
| `pushCooldownMs` | 5000 | 밀치기 대기 |
| `itemMinAlive` / `itemPerAlive` / `maxItems` | 2 / 8 / 5 | 아이템 등장 조건, 개수, 보유 한도 |
| `killBonus` | 3 | 처치 1회당 점수 |
| `hotPassLockMs` | 1000 | 폭탄을 넘긴 사람이 되받지 않는 시간 |
| `hotMinAlive` | 4 | 폭탄 돌리기가 나오는 최소 생존자 수 |
| `freezeMs` / `freezeRadius` | 1500 / 2 | 얼음 |
| `specialEvery` | 2 | 특수 라운드 주기 |
| `darkShowMs` | 2000 | 암전에서 불구덩이가 보이는 시간 |
| `chatMaxLen` / `chatCooldownMs` / `chatHistory` | 80 / 700 / 30 | 채팅 |
| `emoteCooldownMs` | 800 | 감정 표현 간격 |
| `winnerBonus` | 5 | 우승 보너스 |
| `tickMs` / `dropAfterMs` | 50 / 10000 | 전송 주기 / 끊긴 사람 정리 |

시간 값은 모두 `SPEED`로 나뉜다(채팅·감정 표현 간격과 `dropAfterMs` 제외).

### 알려진 세부 동작

- 처치는 `warn` 단계의 공격만 인정된다. 정산 단계의 공격은 직전 라운드 번호로 기록되어 다음 폭발의 처치로 이어지지 않는다.
- 같은 라운드에 탈락한 사람끼리는 같은 순위이며, 점수는 `전체 인원 − 순위`로 계산한다.
- 들불은 불구덩이가 3칸 이상일 때만 나눠서 공개한다. 2칸이면 처음부터 모두 공개된다.
- 들불 라운드에 화염을 쓰면 `bombCount`가 실제 총 개수보다 작게 표시될 수 있다.
- 순간이동은 안전한 빈칸이 없으면 불구덩이 칸으로도 이동한다.

## 9. 클라이언트 구조

- 한 페이지 안에 입장, 로비·게임(같은 레이아웃), 결과 세 구역이 있고 `phase`에 따라 표시를 바꾼다.
- 로비·게임 구역은 위쪽 상태 줄(`#hud`: 카운트다운과 안내 `#alert`, 내 아이템 `#itemRow`, 밀치기 `#pushBox`, 수치 `#statsBox`), 왼쪽 판(`#strip` + `#board`), 오른쪽 패널(로비 정보와 `#chatBox`)로 이루어진다. 판 크기는 창 높이에 맞춰 줄어든다.
- 튜토리얼(`#tut`)은 첫 입장 시 자동으로 뜨고 「게임 방법」 버튼으로 다시 연다. 피하기·밀기·아이템 3단계와 보조 설명 4칸, 조작 키 요약으로 구성한다.
- 격자 64칸은 한 번만 만들고, 스냅샷마다 칸의 상태 클래스(`out`, `fall`, `bomb`, `boom`)와 내용(아이템, 투표 표시)을 바뀐 칸만 갱신한다.
- 캐릭터는 칸 안이 아니라 판 위의 별도 층(`#actors`)에 플레이어당 요소 하나로 두고, 위치를 `transform`으로 옮겨 0.13초 동안 미끄러지게 한다. 두 칸 이상 떨어진 이동(순간이동 등)은 즉시 옮긴다. 탈락하면 줄어들며 사라진다.
- 겉모습 `look`(0~35)은 `종류 × 3 + 색`이다. 서버가 입장 시 아직 쓰이지 않은 모습, 그중 덜 쓰인 종류부터 배정한다. 그림은 `CH[look]`, 손 색은 `CHC[look]`, 종류 이름은 `CHN`에 있다.
- `fx`의 `push`를 받으면 민 사람에게 `pushing`(몸이 쏠리고 손이 미는 방향으로 나옴), `ids`에 든 밀린 사람들에게 `hit`(흔들림과 「!」) 동작을 한 번 재생한다.
- 다른 사람이 쓴 문자열(닉네임, 채팅)은 모두 `textContent`로만 넣는다.
- 키 입력: 방향키·WASD 이동(Shift 동시 입력 시 밀치기), Space 아이템 사용, 1~6 감정 표현, Enter 채팅, Esc 닫기.
- `fx`를 받으면 쓴 사람 위에 말풍선(1.8초), 영향 칸에 효과(1.3초), 채팅창에 시스템 한 줄을 표시한다. `kill`은 채팅창에 강조된 한 줄로, 당사자에게는 화면 위 알림으로도 표시한다.
- 내 밀치기가 준비되면 내 캐릭터 위에 「밀기 OK」 표시를, 폭탄 보유자 위에는 「폭탄」 표시와 붉은 테두리를 그린다. 입력창에 포커스가 있으면 이동하지 않는다.
- 튜토리얼 표시 여부는 `sessionStorage`의 `g36tut`로 기억한다.
- 움직임 줄이기 설정(`prefers-reduced-motion`)에서는 애니메이션을 끈다.

## 10. 테스트

- `test/bots.js [봇 수] [주소]`: 봇들이 입장해 한 판을 끝까지 진행한다. 위험한 칸에서 가장 가까운 안전한 빈칸으로 이동하고, 가끔 밀치기·감정 표현·유령 투표를 한다.
- 검사하는 불변 조건: 한 칸에 생존자 2명이 없을 것, 사라진 칸 위에 생존자가 없을 것, 우승자가 정확히 1명일 것.
- 지금까지의 확인: 2·3·8·20·36봇 경기 정상 종료(20배속), 브라우저 자동 조작으로 3명·32명 경기의 화면 확인(실제 속도), 밀치기 단위 확인.
- 확인하지 못한 것: 실제 사람 다수의 동시 플레이, 서로 다른 네트워크에서의 지연, 브라우저별 차이.
