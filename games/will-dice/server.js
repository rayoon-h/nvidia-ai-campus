'use strict';
/* 회장님의 유언장 - 실시간 멀티플레이 서버
   외부 패키지 없이 Node 기본 모듈만 사용한다. 실행: node server.js
   실시간 전송은 SSE(서버 → 브라우저)와 POST(브라우저 → 서버)로 한다. */
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const E = require('./engine.js');

const PORT = process.env.PORT || 3000;
const MAX_PLAYERS = 6, MIN_PLAYERS = 4;
const T_SELECT = +process.env.T_SELECT || 16, T_FINAL = +process.env.T_FINAL || 26;
const EVENT_MS = +process.env.EVENT_MS || 550, RECAP_MS = +process.env.RECAP_MS || 3200;
const BOT_NAMES = ['감자', '왕만두', '순대', '팥빙수', '떡볶이', '쫄면', '호떡', '어묵'];
const BOT_LINES = {
  hurt: ['누가 날 때렸어', '이 집안 진짜 무섭다', '두고 봐', '변호사님 이거 불법 아니에요?'],
  idle: ['다들 살살 합시다', '금고는 제 겁니다', '저는 누구 편도 아닙니다', '가족끼리 왜 이래'],
  boss: ['아버지 살아 계셨어요??', '저는 한 대도 안 때렸어요', '아빠 그게 아니고요', '이제부터 착하게 살게요']
};
const ROLES = E.CH.map(c => ({ id: c.id, name: c.name, ini: c.ini, hp: c.hp, dice: c.dice, rule: c.rule }));
const rooms = new Map();

/* ---------- 방 ---------- */
function newCode() { let c; do { c = Array.from({ length: 4 }, () => 'ABCDEFGHJKLMNPQRSTUVWXYZ'[E.R(24)]).join(''); } while (rooms.has(c)); return c; }
function createRoom() {
  const room = { code: newCode(), phase: 'lobby', step: null, members: [], game: null, deadline: 0, timer: null, rid: 0, events: [], chat: [], touched: Date.now() };
  rooms.set(room.code, room); return room;
}
function addMember(room) {
  if (room.phase !== 'lobby') return { error: '이미 게임이 진행 중인 방입니다.' };
  if (room.members.filter(m => !m.bot).length >= MAX_PLAYERS) return { error: '방이 가득 찼습니다.' };
  const used = room.members.map(m => m.seat); let seat = 0; while (used.includes(seat)) seat++;
  const m = { seat, token: crypto.randomBytes(12).toString('hex'), nick: '', ch: null, ready: false, bot: false, res: null, pick: null, thrown: false };
  room.members.push(m); return m;
}
const host = room => room.members.find(m => !m.bot);
const human = m => !m.bot;
const online = m => !m.bot && m.res;

/* ---------- 전송 ---------- */
function send(m, event, data) { if (m.res) m.res.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`); }
function snapshot(room, me) {
  const G = room.game, h = host(room);
  const s = { code: room.code, phase: room.phase, step: room.step, you: me.seat, host: h ? h.seat : -1, rid: room.rid,
    left: Math.max(0, room.deadline - Date.now()), roles: ROLES, cap: E.CAP, rounds: E.ACT1_ROUNDS,
    members: room.members.map(m => ({ seat: m.seat, nick: m.nick, ch: m.ch, ready: m.ready, bot: m.bot, online: m.bot || !!m.res })) };
  if (!G) return s;
  const open = room.phase === 'twist' || room.phase === 'final' || room.phase === 'verdict'; /* 회장님 등장 뒤에만 공개 */
  E.useGame(G);
  const mine = G.players.find(p => p.seat === me.seat);
  Object.assign(s, { round: G.round, vault: G.vault, gold: G.gold, events: room.step === 'reveal' || room.phase === 'verdict' ? room.events : [],
    nem: mine ? (G.players[E.nemesis(mine)] || {}).seat : null,
    players: G.players.map(p => {
      const m = room.members.find(x => x.seat === p.seat), self = p.seat === me.seat;
      const o = { seat: p.seat, nick: p.n, ch: p.ch.id, hp: p.hp, revealed: !!p.revealed, secret: self || p.revealed ? p.secret : null, comeback: !!p.comeback, mourner: !!p.mourner,
        dice: Math.max(1, p.ch.dice + p.bonusDice - p.diceLost), last: p.last ? Object.assign({}, p.last, { target: p.last.target != null ? G.players[p.last.target].seat : null }) : null,
        bot: m.bot, online: m.bot || !!m.res, picked: !!m.pick, thrown: !!m.thrown };
      if (self) { o.items = p.items; o.expUsed = !!p.expUsed; o.pick = m.pick; }
      if (open) { o.gw = p.gw; o.gwLog = p.gwLog; }
      return o;
    }) });
  if (open) s.crit = G.crit;
  if (room.phase === 'verdict' && G.verdict) s.verdict = { heir: G.verdict.heir >= 0 ? G.players[G.verdict.heir].seat : -1, lines: G.verdict.lines.map(l => Object.assign({}, l, { seat: G.players[l.idx].seat })) };
  return s;
}
function push(room) { room.touched = Date.now(); room.members.forEach(m => { if (m.res) send(m, 'state', snapshot(room, m)); }); }
function chat(room, seat, nick, text, kind) {
  const c = { seat, nick, text, kind: kind || '' }; room.chat.push(c); if (room.chat.length > 60) room.chat.shift();
  room.members.forEach(m => send(m, 'chat', c));
}
function botSay(room, kind) {
  const bots = room.members.filter(m => m.bot); if (!bots.length) return;
  const b = bots[E.R(bots.length)], l = BOT_LINES[kind]; chat(room, b.seat, b.nick, l[E.R(l.length)]);
}

/* ---------- 게임 진행 ---------- */
function startGame(room) {
  const names = BOT_NAMES.filter(n => !room.members.some(m => m.nick === n)).sort(() => Math.random() - 0.5);
  while (room.members.length < MIN_PLAYERS) {
    const used = room.members.map(m => m.seat); let seat = 0; while (used.includes(seat)) seat++;
    room.members.push({ seat, token: null, nick: names.pop(), ch: E.CH[E.R(E.CH.length)].id, ready: true, bot: true, res: null, pick: null, thrown: false });
  }
  room.members.sort((a, b) => a.seat - b.seat);
  room.game = E.newGame(room.members.map(m => ({ nick: m.nick, ch: m.ch, bot: m.bot })));
  room.game.players.forEach((p, i) => { p.seat = room.members[i].seat; });
  room.phase = 'act1'; room.rid = 0; room.events = [];
  chat(room, -1, '', '변호사: "그럼, 유언대로 주사위를 굴리시지요."', 'big');
  beginSelect(room);
}
function beginSelect(room) {
  room.step = 'select';
  room.members.forEach(m => { m.pick = null; m.thrown = false; });
  const sec = room.phase === 'final' ? T_FINAL : T_SELECT;
  room.deadline = Date.now() + sec * 1000;
  clearTimeout(room.timer); room.timer = setTimeout(() => resolve(room), sec * 1000);
  push(room);
}
function mustAct(room, m) { const p = room.game.players.find(x => x.seat === m.seat); return online(m) && p && !p.mourner && p.hp > 0; }
function resolve(room) {
  if (room.step !== 'select') return;
  clearTimeout(room.timer);
  const G = room.game; E.useGame(G);
  const seatToIdx = seat => G.players.findIndex(p => p.seat === seat);
  G.players.forEach(p => {
    const m = room.members.find(x => x.seat === p.seat);
    if (p.mourner) { p.pick = {}; return; }
    if (m.bot || !m.res || !m.pick) { E.botPick(p); return; }
    const k = m.pick; let t = seatToIdx(k.target);
    const ok = t >= 0 && t !== p.idx && !G.players[t].mourner && G.players[t].hp > 0;
    if (!ok) { const o = E.alive().filter(x => x !== p); t = o.length ? o[E.R(o.length)].idx : null; }
    let action = ['atk', 'lob', 'exp'].includes(k.action) ? k.action : 'atk';
    if (t == null && action !== 'lob') action = 'lob';
    p.pick = { action, target: t, item: p.items.includes(k.item) ? k.item : null };
  });
  const picks = G.players.map(p => Object.assign({}, p.pick)), was = G.players.map(p => !p.mourner && p.hp > 0);
  const evs = E.stepRound(); E.summarize(picks, was);
  room.rid++; room.events = evs; room.step = 'reveal'; room.deadline = 0;
  push(room);
  evs.forEach(e => room.chat.push({ seat: -1, nick: '', text: e.t, kind: e.k || 'log' }));
  while (room.chat.length > 60) room.chat.shift();
  const wait = Math.min(evs.length, 16) * EVENT_MS + RECAP_MS;
  room.timer = setTimeout(() => {
    E.useGame(G);
    if (Math.random() < 0.6) botSay(room, G.act === 2 ? 'boss' : (E.R(2) ? 'hurt' : 'idle'));
    if (G.over) { room.phase = 'verdict'; room.step = null; push(room); }
    else if (G.act === 1.5) {
      room.phase = 'twist'; room.step = null;
      chat(room, -1, '', '회장님이 입장하셨습니다.', 'big');
      chat(room, -1, '', `이번 판 회장님의 기준: "${G.crit.title}". 괘씸: ${G.crit.bad}. 기특: ${G.crit.good}.`, 'big');
      botSay(room, 'boss'); push(room);
      room.timer = setTimeout(() => startFinalRound(room), 60000);
    } else beginSelect(room);
  }, wait);
}
function startFinalRound(room) {
  if (room.phase !== 'twist') return;
  clearTimeout(room.timer); E.useGame(room.game); E.startFinal(); room.phase = 'final'; beginSelect(room);
}
function backToLobby(room) {
  clearTimeout(room.timer);
  room.members = room.members.filter(human); room.members.forEach(m => { m.ready = false; m.pick = null; m.thrown = false; });
  room.game = null; room.phase = 'lobby'; room.step = null; room.events = []; push(room);
}

/* ---------- 요청 처리 ---------- */
function act(room, m, b) {
  const t = b.type;
  if (t === 'profile' && room.phase === 'lobby') {
    if (typeof b.nick === 'string') { const n = b.nick.trim().slice(0, 8); if (!room.members.some(x => x !== m && x.nick && x.nick === n)) m.nick = n; else return { error: '이미 있는 닉네임입니다.' }; }
    if (b.ch === null || E.CH.some(c => c.id === b.ch)) m.ch = b.ch;
    if (m.nick.length < 2 || !m.ch) m.ready = false;
    push(room);
  } else if (t === 'ready' && room.phase === 'lobby') {
    if (m.nick.length < 2 || !m.ch) return { error: '닉네임(2자 이상)과 역할을 먼저 정하세요.' };
    m.ready = !!b.ready; push(room);
  } else if (t === 'start' && room.phase === 'lobby') {
    if (host(room) !== m) return { error: '방장만 시작할 수 있습니다.' };
    const hs = room.members.filter(human);
    if (hs.some(x => x.nick.length < 2 || !x.ch)) return { error: '아직 닉네임이나 역할을 정하지 않은 사람이 있습니다.' };
    if (hs.some(x => x !== m && !x.ready)) return { error: '아직 준비하지 않은 사람이 있습니다.' };
    startGame(room);
  } else if (t === 'pick' && room.step === 'select') {
    if (m.thrown) return {};
    m.pick = { action: b.action, target: b.target, item: b.item || null }; push(room);
  } else if (t === 'throw' && room.step === 'select') {
    if (!m.pick) return { error: '행동을 먼저 고르세요.' };
    m.thrown = true;
    if (room.members.filter(x => mustAct(room, x)).every(x => x.thrown)) resolve(room); else push(room);
  } else if (t === 'chat') {
    const text = String(b.text || '').trim().slice(0, 60); if (text) chat(room, m.seat, m.nick || '(이름 없음)', text);
  } else if (t === 'next' && room.phase === 'twist') {
    if (host(room) !== m) return { error: '방장만 시작할 수 있습니다.' };
    startFinalRound(room);
  } else if (t === 'again' && room.phase === 'verdict') {
    if (host(room) !== m) return { error: '방장만 할 수 있습니다.' };
    backToLobby(room);
  }
  return {};
}
function json(res, code, obj) { res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8' }); res.end(JSON.stringify(obj)); }
function body(req, cb) { let d = ''; req.on('data', c => { d += c; if (d.length > 4000) req.destroy(); }); req.on('end', () => { try { cb(JSON.parse(d || '{}')); } catch (e) { cb(null); } }); }
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon' };

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://x');
  if (url.pathname === '/healthz') return json(res, 200, { ok: true, rooms: rooms.size });
  if (url.pathname === '/api/create' && req.method === 'POST') { const room = createRoom(), m = addMember(room); return json(res, 200, { code: room.code, token: m.token }); }
  if (url.pathname === '/api/join' && req.method === 'POST') return body(req, b => {
    const room = b && rooms.get(String(b.code || '').toUpperCase()); if (!room) return json(res, 404, { error: '그런 방이 없습니다. 코드를 확인하세요.' });
    const old = b.token && room.members.find(m => m.token === b.token); if (old) return json(res, 200, { code: room.code, token: old.token });
    const m = addMember(room); if (m.error) return json(res, 400, m);
    json(res, 200, { code: room.code, token: m.token }); push(room);
  });
  if (url.pathname === '/api/events') {
    const room = rooms.get(url.searchParams.get('code')), m = room && room.members.find(x => x.token && x.token === url.searchParams.get('token'));
    if (!m) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8', 'Cache-Control': 'no-cache, no-transform', Connection: 'keep-alive', 'X-Accel-Buffering': 'no' });
    if (m.res) m.res.end();
    m.res = res; res.write('retry: 2000\n\n');
    send(m, 'history', room.chat); push(room);
    req.on('close', () => {
      if (m.res !== res) return; m.res = null;
      if (room.phase === 'lobby') { room.members = room.members.filter(x => x !== m); }
      if (!room.members.some(online)) { clearTimeout(room.timer); rooms.delete(room.code); return; }
      push(room);
      if (room.step === 'select' && room.members.filter(x => mustAct(room, x)).every(x => x.thrown)) resolve(room);
    });
    return;
  }
  if (url.pathname === '/api/act' && req.method === 'POST') return body(req, b => {
    const room = b && rooms.get(b.code), m = room && room.members.find(x => x.token && x.token === b.token);
    if (!m) return json(res, 404, { error: '방 연결이 끊겼습니다. 새로고침해 주세요.' });
    json(res, 200, act(room, m, b));
  });
  /* 정적 파일 */
  let file = url.pathname === '/' ? '/index.html' : url.pathname;
  file = path.join(__dirname, 'public', path.normalize(file).replace(/^(\.\.[/\\])+/, ''));
  if (!file.startsWith(path.join(__dirname, 'public'))) { res.writeHead(403); return res.end(); }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' }); return res.end('찾을 수 없습니다'); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-cache' }); res.end(data);
  });
});
/* 연결 유지 신호와 빈 방 정리 */
setInterval(() => {
  for (const room of rooms.values()) {
    room.members.forEach(m => { if (m.res) m.res.write(': ping\n\n'); });
    if (Date.now() - room.touched > 60 * 60 * 1000) { clearTimeout(room.timer); room.members.forEach(m => m.res && m.res.end()); rooms.delete(room.code); }
  }
}, 20000).unref();
server.listen(PORT, () => console.log(`회장님의 유언장 서버 실행 중: http://localhost:${PORT}`));
