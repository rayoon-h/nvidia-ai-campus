const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const src = html.split('<script>')[1].split('</script>')[0];
const m = { exports: {} };
new Function('module', src)(m);
const E = m.exports;
const N = 4000; let fairWin = 0, richWin = 0, noHeir = 0, gwSum = 0, crit = {}, heirs = {};
for (let g = 0; g < N; g++) {
  const list = [0, 1, 2, 3, 4].map(i => ({ nick: 'P' + i, ch: E.CH[Math.floor(Math.random() * E.CH.length)].id }));
  E.newGame(list); const G = E.G; G.players[0].bot = true;
  let r = 0;
  while (G.act === 1) { G.players.filter(p => !p.mourner).forEach(E.botPick); E.stepRound(); if (++r > 5) throw new Error('act1 loop'); }
  if (r !== 3) throw new Error('rounds ' + r);
  E.startFinal(); G.players.filter(p => !p.mourner).forEach(E.botPick);
  const before = G.players.map(p => p.hp);
  E.stepRound();
  if (!G.over || !G.verdict) throw new Error('not over');
  for (const p of G.players) if (!(p.hp >= 0) || !Number.isFinite(p.hp)) throw new Error('hp ' + p.hp);
  const V = G.verdict; crit[G.crit.id] = (crit[G.crit.id] || 0) + 1;
  if (V.heir < 0) { noHeir++; continue; }
  const ps = G.players.filter(p => !p.mourner && p.hp > 0);
  const mn = Math.min(...ps.map(p => p.gw));
  if (G.players[V.heir].gw === mn) fairWin++;
  const richest = V.lines.filter(l => !l.out).sort((a, b) => b.before - a.before)[0];
  if (richest && richest.idx === V.heir) richWin++;
  gwSum += ps.reduce((a, p) => a + p.gw, 0) / ps.length;
  heirs[G.players[V.heir].ch.name] = (heirs[G.players[V.heir].ch.name] || 0) + 1;
}
console.log('fair-play 1위가 상속 %', (fairWin / N * 100).toFixed(1), '| 판결 전 지분 1위가 상속 %', (richWin / N * 100).toFixed(1), '| 상속자 없음', noHeir, '| 평균 괘씸', (gwSum / N).toFixed(2));
console.log(crit, heirs);
