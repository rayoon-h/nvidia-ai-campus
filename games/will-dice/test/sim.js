// 봇끼리 수천 판을 돌려 규칙 엔진에 오류가 없는지, 한 판이 4라운드에 끝나는지 확인한다. 실행: npm run sim
const E = require('../engine.js');
const N = +process.argv[2] || 3000; let fair = 0, rich = 0;
for (let g = 0; g < N; g++) {
  E.newGame([0, 1, 2, 3, 4].map(i => ({ nick: 'P' + i, ch: E.CH[E.R(E.CH.length)].id, bot: true })));
  const G = E.G; let r = 0;
  while (G.act === 1) { G.players.filter(p => !p.mourner).forEach(E.botPick); E.stepRound(); if (++r > 5) throw new Error('1막이 끝나지 않음'); }
  if (r !== 3) throw new Error('1막 라운드 수: ' + r);
  E.startFinal(); G.players.filter(p => !p.mourner).forEach(E.botPick); E.stepRound();
  if (!G.over || !G.verdict) throw new Error('판결이 나오지 않음');
  for (const p of G.players) if (!(p.hp >= 0) || !Number.isFinite(p.hp)) throw new Error('지분 값 이상: ' + p.hp);
  const V = G.verdict; if (V.heir < 0) continue;
  const ps = G.players.filter(p => !p.mourner && p.hp > 0), mn = Math.min(...ps.map(p => p.gw));
  if (G.players[V.heir].gw === mn) fair++;
  const top = V.lines.filter(l => !l.out).sort((a, b) => b.before - a.before)[0];
  if (top && top.idx === V.heir) rich++;
}
console.log(`${N}판 완료, 오류 없음. 페어플레이 1위가 상속 ${(fair / N * 100).toFixed(1)}%, 판결 전 지분 1위가 상속 ${(rich / N * 100).toFixed(1)}%`);
