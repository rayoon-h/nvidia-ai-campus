// 서버를 띄우고 가짜 참가자 2명(방장 + 참가자)으로 짧은 대전을 끝까지 돌려 본다. (개발용 점검)
import { spawn } from 'node:child_process';
const PORT = 3977;
const srv = spawn('node', ['server/index.js'], { env: { ...process.env, PORT: String(PORT) }, stdio: ['ignore', 'pipe', 'inherit'] });
await new Promise((r) => srv.stdout.once('data', r));
const log = [];
function client(name, cid) {
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}`);
  const c = { ws, name, phases: [], snaps: 0, last: null, seat: -1, host: false };
  ws.onopen = () => ws.send(JSON.stringify({ m: 'who', cid }));
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.m === 'welcome') ws.send(JSON.stringify({ m: 'hello', cid, name }));
    else if (m.m === 'hello') { c.seat = m.seat; c.host = m.host; }
    else if (m.m === 'lobby') c.lobby = m;
    else if (m.m === 'phase') { c.phases.push(m.p); c.last = m; log.push(`${name}: ${m.p}`); if (c.host && (m.p === 'story' || m.p === 'result')) setTimeout(() => ws.send(JSON.stringify({ m: 'skip' })), 300); if (c.host && m.p === 'final') { c.final = m; } }
    else if (m.m === 's') { c.snaps++; c.snap = m; }
  };
  c.send = (o) => ws.send(JSON.stringify(o));
  return c;
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const host = client('방장', 'h1'); await wait(300);
const guest = client('손님', 'g1'); await wait(300);
host.send({ m: 'cfg', players: 2, len: 3 }); await wait(100);
console.log('자리:', JSON.stringify(host.lobby.seats.map((s) => s && s.name)), '방장?', host.host, guest.host, '시작 가능?', host.lobby.canStart);
host.send({ m: 'chat', text: '안녕하세요' }); await wait(100);
host.send({ m: 'start' }); // 출근 도장 없이도 바로 시작된다
// 둘 다 가만히 있으면 20초 뒤 봇이 대신 맡고, 공을 놓쳐서 라운드가 끝난다.
const t0 = Date.now();
while (!host.final && Date.now() - t0 < 240000) await wait(500);
console.log('단계:', host.phases.join(' → '));
console.log('상태 수신 횟수:', host.snaps, guest.snaps, '걸린 시간(초):', ((Date.now() - t0) / 1000).toFixed(0));
console.log('최종:', host.final ? JSON.stringify({ order: host.final.order, vp: host.final.vp, tot: host.final.tot, loser: host.final.loser }) : '끝나지 않음');
if (host.final) { host.send({ m: 'spin' }); await wait(200); console.log('룰렛:', host.last.p, host.last.idx); host.send({ m: 'rematch' }); await wait(300); console.log('다시 하기 →', host.last.p); host.send({ m: 'tolobby' }); await wait(200); console.log('대기실로 →', host.last.p); }
srv.kill(); process.exit(host.final ? 0 : 1);
