'use strict';
// 봇 부하·규칙 테스트:  node test/bots.js [봇 수=36] [서버 주소=ws://localhost:3000/ws]
// Node.js 22 이상 필요(내장 WebSocket 사용). 서버를 SPEED=20 으로 띄우면 빨리 끝납니다.

const N = Number(process.argv[2]) || 36;
const URL = process.argv[3] || 'ws://localhost:3000/ws';
const DIRS = { U: [0, -1], D: [0, 1], L: [-1, 0], R: [1, 0] };

let joined = 0, started = false, done = false, sent = 0, received = 0, bytes = 0, violations = 0, snapshots = 0;
const t0 = Date.now();
let gameStart = 0;

function check(s) {
  // 불변 조건: 살아 있는 두 사람이 같은 칸에 있으면 안 되고, 격자 범위를 벗어나면 안 됩니다.
  const seen = new Set();
  for (const p of s.players) {
    if (!p[4]) continue;
    const k = p[3] * 8 + p[2];
    if (seen.has(k)) { violations++; console.error('위반: 같은 칸에 2명', k, 'round', s.round); }
    seen.add(k);
    if (s.tiles.indexOf(k) < 0) {
      violations++; console.error('위반: 사라진 칸 위의 생존자', p, s.phase, s.round);
    }
  }
}

function bot(i) {
  const ws = new WebSocket(URL);
  let me = null, cooldown = 250, last = 0;
  const skill = 0.55 + Math.random() * 0.45; // 봇마다 반응 확률이 다릅니다
  ws.onopen = () => ws.send(JSON.stringify({ t: 'join', name: '봇' + (i + 1) }));
  ws.onmessage = (ev) => {
    received++; bytes += ev.data.length;
    const m = JSON.parse(ev.data);
    if (m.t === 'hello') {
      me = m.id; cooldown = m.cooldown; joined++;
      return;
    }
    if (m.t !== 's') return;
    // 진행자가 된 봇이 시작합니다(접속 순서에 따라 0번이 아닐 수 있음)
    if (!started && m.phase === 'lobby' && m.players.length === N && m.hostId === me) {
      started = true; gameStart = Date.now(); ws.send(JSON.stringify({ t: 'start' }));
    }
    if (i === 0) {
      snapshots++; check(m);
      if (m.phase === 'ended' && !done) { done = true; report(m); }
    }
    const mine = m.players.find((p) => p[0] === me);
    if (!mine) return;
    if (!mine[4]) {
      // 탈락한 봇은 유령 투표를 합니다
      if ((m.phase === 'warn' || m.phase === 'settle') && Math.random() < 0.05) ws.send(JSON.stringify({ t: 'vote', c: Math.floor(Math.random() * 64) }));
      return;
    }
    if (m.phase !== 'warn') return;
    if (Math.random() < 0.01) ws.send(JSON.stringify({ t: 'emote', k: Math.floor(Math.random() * 6) }));
    if (Math.random() < 0.03) { ws.send(JSON.stringify({ t: 'move', d: Object.keys(DIRS)[Math.floor(Math.random() * 4)], push: true })); return; }
    const now = Date.now();
    if (now - last < cooldown) return;
    const bombs = new Set(m.bombs);
    const occ = new Set(m.players.filter((p) => p[4]).map((p) => p[3] * 8 + p[2]));
    const tiles = new Set(m.tiles), fall = new Set(m.fall);
    const danger = (x, y) => bombs.has(y * 8 + x) || fall.has(y * 8 + x);
    if (m.carrier === me && Math.random() < 0.6) { ws.send(JSON.stringify({ t: 'move', d: Object.keys(DIRS)[Math.floor(Math.random() * 4)] })); return; } // 폭탄을 들면 주변에 부딪혀 넘김
    if (mine[9].length && Math.random() < 0.08) ws.send(JSON.stringify({ t: 'use' })); // 가진 아이템을 가끔 사용
    if (!danger(mine[2], mine[3])) return;
    if (Math.random() > skill) return;
    // 가장 가까운 안전한 빈칸으로 가는 첫 걸음(BFS)
    const q = [[mine[2], mine[3], null]], seen = new Set([mine[3] * 8 + mine[2]]);
    let step = null;
    while (q.length) {
      const [x, y, first] = q.shift();
      if (first && !danger(x, y)) { step = first; break; }
      for (const d of Object.keys(DIRS)) {
        const nx = x + DIRS[d][0], ny = y + DIRS[d][1], k = ny * 8 + nx;
        if (nx < 0 || nx > 7 || ny < 0 || ny > 7 || !tiles.has(k) || seen.has(k) || occ.has(k)) continue;
        seen.add(k); q.push([nx, ny, first || d]);
      }
    }
    if (!step) step = Object.keys(DIRS)[Math.floor(Math.random() * 4)];
    last = now; sent++;
    ws.send(JSON.stringify({ t: 'move', d: step }));
  };
  ws.onerror = () => {};
}

function report(m) {
  const winners = m.ranking.filter((r) => r.rank === 1);
  const sec = (Date.now() - gameStart) / 1000;
  console.log(JSON.stringify({
    bots: N, rounds: m.round, gameSeconds: +sec.toFixed(1), winners: winners.map((w) => w.name),
    ranked: m.ranking.length, violations, topPts: m.ranking[0].pts, movesSent: sent, messagesReceived: received,
    receivedPerSecPerClient: +(received / N / ((Date.now() - t0) / 1000)).toFixed(1),
    avgSnapshotBytes: Math.round(bytes / received),
  }));
  process.exit(violations || winners.length !== 1 ? 1 : 0);
}

for (let i = 0; i < N; i++) bot(i);
setTimeout(() => { console.error('시간 초과: 게임이 끝나지 않았습니다', { joined, started, snapshots }); process.exit(2); }, 120000);
