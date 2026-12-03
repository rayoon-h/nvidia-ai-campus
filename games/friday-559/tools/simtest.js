// 봇끼리 모든 인원수 × 모든 아레나를 돌려 보고, 라운드가 3분 안에 끝나는지 확인한다.
import { createRound, step, snapshot } from '../shared/sim.js';
import { botThink } from '../shared/bot.js';
import { PLAYER_COUNTS, TIME } from '../shared/config.js';

let seed = 12345;
const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
const levels = ['easy', 'normal', 'hard'];
let bad = 0;
for (const n of PLAYER_COUNTS) {
  for (let arena = 1; arena <= 5; arena++) {
    const S = createRound({ n, arena, aceSeat: 0, rookieSeat: n - 1, rnd });
    const ev = {};
    let steps = 0, maxBalls = 0;
    while (!S.over && steps < 120 * 200) {
      for (const p of S.players) if (p.alive) botThink(S, p, levels[p.seat % 3]);
      step(S, 1 / 120); steps++;
      maxBalls = Math.max(maxBalls, S.balls.length);
      for (const e of S.events) ev[e.e] = (ev[e.e] || 0) + 1;
      S.events.length = 0;
      for (const b of S.balls) if (!Number.isFinite(b.x + b.y + b.dx + b.dy) || Math.hypot(b.x, b.y) > 300) { console.log('BAD BALL', n, arena, b); bad++; S.over = true; }
    }
    JSON.stringify(snapshot(S));
    const ok = S.over && S.t <= TIME.ROUND + 0.1 && S.ranking && S.ranking.length === n;
    if (!ok) bad++;
    console.log(`${ok ? 'ok ' : 'BAD'} ${n}P 아레나${arena} ${S.t.toFixed(0)}초 ${S.reason} 최대공${maxBalls} 남은블록${S.blocks.filter((b) => !b.dead).length}/${S.blocks.length} 실점${ev.goal || 0} 스매시${ev.smash || 0} 아이템${ev.item || 0} 함정${ev.trap || 0} 호출${ev.called || 0} 커피${ev.coffee || 0} 순위${S.ranking}`);
  }
}
console.log(bad ? `문제 ${bad}건` : '모두 통과');
process.exit(bad ? 1 : 0);
