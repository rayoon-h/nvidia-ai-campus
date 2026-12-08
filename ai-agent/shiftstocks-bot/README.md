# ShiftStocks 모의 주식 투자 봇

모의 주식 대회 사이트 [shiftStocks](https://aishift-stock-market.vercel.app)에서 분기마다 기사 8건의 본문까지 읽고, 가장 크게 오를 종목 하나를 골라 화면 버튼으로 사고파는 파이썬 봇입니다. Claude, Claude Code와 하루(2026-12-04) 동안 만들었습니다.

**[▶ 개발 기록 보기](https://rayoon-h.github.io/nvidia-ai-campus/ai-agent/shiftstocks-bot/record/)**: 프롬프트 흐름, 오전 대회 두 번의 주문 0건과 원인, 최종 전략, 대회 결과

## 결과

| 대회 | 분기 제한시간 | 수익률 | 순위 |
|---|---|---|---|
| 중간점검 (8분기) | 60초 | 0.00% (주문 0건) | 31명 중 13위 |
| 30초 점검 (4분기) | 30초 | 0.00% (주문 0건) | 32명 중 16위 |
| 투자대회 1 (8분기) | 60초 | +599.79% | 58명 중 10위 |
| **투자대회 2 (8분기)** | **30초** | **+8,248.73%** | **55명 중 1위** |
| 10초 대회 (8분기) | 10초 | +2,349.0% | 53명 중 12위 |

시작 자본은 매번 1,000만 원이고, 다섯 번 모두 시간 초과 페널티는 없었습니다.

## 전략

기사를 본문 결론까지 읽고, 회사 기사와 섹터 기사의 효과를 더해, 가장 크게 오를 한 종목에 전액을 넣고, 매 분기 다시 고릅니다.

- **반전형 기사 판정**: 본문 네 번째 문단이 "그러나 / 다만"으로 시작하면 제목을 버리고 그 뒤 결론으로 방향을 정합니다.
- **종목 점수**: 제목에 회사 이름이 있으면 그 종목에, 없으면 섹터 3종목에 기사 효과를 더합니다.
- **기록 재사용**: 대회끼리 같은 기사가 회사 이름만 바뀌어 다시 나와서, 지난 대회에서 본 기사는 그때의 실제 등락을 씁니다.
- **역할 나눔**: 기사 읽기, 판단, 매도와 매수는 봇이 1~5초 안에 끝내고, 분기 마감은 사람이 누릅니다. 시간이 거의 다 되면 봇이 대신 마감합니다.

대회 중에는 Claude와 LLM API를 쓸 수 없어서, 판단은 파이썬 표준 라이브러리로 만든 규칙과 단어 모델로만 합니다.

## 파일

### 봇 실행에 필요한 것

| 파일 | 내용 |
|---|---|
| `bot.py` | 봇 본체. 참가, 기사 읽기, 판단, 주문, 안전장치 마감, 기록 |
| `judge.py` | 처음 보는 기사용 분류기 (표준 라이브러리만) |
| `judge_model.json` | `judge.py`가 쓰는 학습한 단어 모델 (연습 149틀 + 1부 대회 64건) |
| `rules.json` | 기사 틀별 실제 등락 기록표. 본 적 있는 기사는 이 값을 쓴다 |
| `start.bat` | 실행 (`python bot.py`와 같음) |

### 개발 과정에서 만든 것

| 파일 | 내용 |
|---|---|
| `PRD.md` | 요구사항 문서와 변경 이력 |
| `record/index.html` | [개발 기록 페이지](https://rayoon-h.github.io/nvidia-ai-campus/ai-agent/shiftstocks-bot/record/) |
| `docs/site-analysis.md` | 사이트 구조 분석: 데이터 출처, 저장소 구조, 화면 셀렉터 |
| `docs/rule-analysis.md` | 연습 33판 분석: 기사 틀 규칙표, 뒤집힘 예측 가능성, 백테스트 |
| `docs/judge-report.md` | 판단 엔진 재작성 결과: 대회 기사 오답 원인, 상위 5명 매수 추정 |
| `model.json` | 초기 판단 모델 (`analysis/text_model.py`가 만든 것, 지금 봇은 쓰지 않음) |
| `rehearsal/judge_model_practice.json` | 연습 기사로만 학습한 모델. 처음 보는 기사 리허설과 판단기 비교에 씀 |
| `history/bot_v2.py` | 12시대 2부 대회에 급히 쓴 버전. 기록용으로 남김 |

### 분석 스크립트 (`analysis/`)

저장소 폴더 기준으로 실행합니다 (`python analysis/rehearsal.py new 30`).

| 스크립트 | 하는 일 |
|---|---|
| `collect_practice.py` | 연습 게임을 화면 조작으로 여러 판 진행하며 기사와 분기 결과 수집 |
| `analyze_practice.py`, `rule_analysis.py`, `common.py` | 기사 풀·반복·등락 일관성 요약, 기사 틀 규칙표, 판 분리 백테스트 |
| `backtest2.py`, `backtest_log.py`, `backtest_tables.py` | 전략별 추가 백테스트, 봇과 같은 형식의 백테스트 로그 |
| `flip_bias.py` | 뒤집힌 기사가 기자·게재일·기사 종류·크기·틀에 치우치는지 검정 |
| `contest_sim.py` | 참가자 10명·30명 모의 대회에서 방식별 1등 확률 |
| `text_model.py`, `validate.py`, `eval_reader.py` | 처음 보는 기사용 판단 모델 학습, 연습만 학습해 대회 기사로 검증, 판단기 비교 |
| `pivot_probe.py` | 본문 네 번째 문단의 반전 신호를 연습 기사로 확인 |
| `test_judge.py` | 처음 보는 기사 8건만 넣어도 판단과 매수가 나오는지 확인 |
| `rehearsal.py` | 실제 사이트 화면에 가짜 대회 서버 응답을 붙여 리허설 (`new 30`, `new 10` 등) |
| `keytest.py` | 새 콘솔에 `q` 키를 넣어 비상 정지 시험 |
| `save_contest.py`, `save_contest2.py`, `add_contest2_rules.py` | 대회 로그를 정리하고 처음 본 기사 결과를 `rules.json`에 추가 |
| `others_strategy.py`, `top5.py` | 순위표의 분기 수익률을 종목 등락과 대조해 참가자 보유 종목 역산 |

### 올리지 않은 것

수집 데이터(`data/`), 대회·백테스트·리허설 로그(`logs/` 등), 대화 기록은 올리지 않았습니다. 대회 로그와 순위표에 다른 참가자의 이름과 순위가 들어 있기 때문입니다. 그래서 데이터를 읽는 분석 스크립트는 이 저장소만으로는 돌아가지 않습니다. `docs/judge-report.md`의 참가자 이름은 "1위 참가자" 같은 순위로 바꿨습니다.

`history/bot_v2.py`는 같은 폴더의 `rules.json`을 찾으므로, 돌려 보려면 상위 폴더로 옮겨야 합니다.

## 실행

Windows, Python 3.11, Playwright 기준입니다.

```powershell
cd ai-agent/shiftstocks-bot
pip install playwright
playwright install chromium
python bot.py 대회코드      # 대회
python bot.py --practice    # 연습
```

주문이 끝나면 브라우저에서 「이번 분기 마감」→「마감하기」를 직접 누릅니다. 비상 정지는 봇 창에서 `q`입니다.
