'use strict';
// 36-Grid: 폭탄 돌리기 배틀로얄 — 게임 서버
// 외부 패키지 없이 Node.js(18 이상)만으로 실행됩니다:  node server.js

const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

// SPEED=10 처럼 주면 모든 시간이 그만큼 빨라집니다(테스트용).
const SPEED = Number(process.env.SPEED) || 1;

// 밸런스 수치는 모두 여기서 조정합니다.
const CONFIG = {
  port: Number(process.env.PORT) || 3000,
  maxPlayers: 36,
  minPlayersToStart: 2,
  moveCooldownMs: 250 / SPEED,      // 이동 후 다음 이동까지 잠금
  warnStartMs: 7000 / SPEED,        // 첫 라운드 폭탄 예고 시간
  warnMinMs: 3000 / SPEED,          // 예고 시간 하한
  warnStepMs: 150 / SPEED,          // 라운드마다 줄어드는 예고 시간
  settleMs: 3000 / SPEED,           // 폭발 후 정산 시간
  fireRatioStart: 0.22,             // 첫 라운드 불구덩이 비율(남은 칸 대비)
  fireRatioStep: 0.01,              // 라운드마다 늘어나는 비율
  fireRatioMax: 0.35,
  tilesPerAlive: 2,                 // 남은 칸을 생존자의 이 배수로 맞춰 줄임
  crumbleMaxRatio: 0.12,            // 한 라운드에 사라지는 칸의 상한(남은 칸 대비, 최소 2칸)
  idleCrumble: 1,                   // 아무도 탈락하지 않은 라운드 다음에 추가로 사라지는 칸
  // 시작 판 크기: 참가자가 players 이하면 size×size, 그보다 많으면 8×8
  startSizes: [
    { players: 8, size: 4 },
    { players: 20, size: 6 },
  ],
  tickMs: 50,                       // 상태 전송 주기
  dropAfterMs: 10000,               // 로비에서 끊긴 사람을 지우기까지
  chatMaxLen: 80,                   // 채팅 한 줄 최대 글자 수
  chatCooldownMs: 700,              // 채팅 도배 방지 간격
  chatHistory: 30,                  // 새로 들어온 사람에게 보여 줄 최근 채팅 수
  pushCooldownMs: 5000 / SPEED,     // 밀치기 재사용 대기
  maxItems: 5,                      // 한 사람이 가질 수 있는 아이템 수
  killBonus: 3,                     // 내 공격으로 누가 탈락하면 받는 점수(처치 1회당)
  hotMinAlive: 4,                   // 폭탄 돌리기 라운드가 나오는 최소 생존자 수
  hotPassLockMs: 1000 / SPEED,      // 폭탄을 넘긴 사람이 바로 되받지 않는 시간
  itemMinAlive: 2,                  // 생존자가 이 수 이상일 때만 아이템 등장(주운 아이템은 스페이스바로 사용)
  itemPerAlive: 8,                  // 라운드당 아이템 수 = 1 + 생존자 / 이 값
  freezeMs: 1500 / SPEED,           // 얼음에 맞은 사람이 멈추는 시간
  freezeRadius: 2,                  // 얼음 범위(칸)
  specialEvery: 2,                  // N라운드마다 특수 라운드(2 = 짝수 라운드마다)
  darkShowMs: 2000 / SPEED,         // 암전 라운드에서 불구덩이가 보이는 시간
  emoteCooldownMs: 800,
  winnerBonus: 5,                   // 우승 보너스 점수
};

const SIZE = 8;
const EMOTE_COUNT = 6;
const ITEM_POOL = ['shield', 'shield', 'shield', 'teleport', 'teleport', 'freeze', 'freeze', 'swap', 'swap', 'flame'];
const SPECIALS = ['dark', 'wild', 'confuse', 'hot'];
const pick = (a) => a[Math.floor(Math.random() * a.length)];
const WS_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11';
const INDEX_HTML = path.join(__dirname, 'public', 'index.html');

// ---------- 게임 상태 ----------
const players = new Map(); // id -> player
const conns = new Set();
let nextId = 1;
let dirty = true;
let timers = [];
function later(fn, ms) { const t = setTimeout(fn, ms); timers.push(t); return t; }
function clearTimers() { timers.forEach(clearTimeout); timers = []; }
const chatLog = [];

const G = {
  phase: 'lobby', // lobby | warn | settle | ended
  round: 0,
  tiles: new Set(), // 아직 남아 있는 칸
  fall: [],         // 이번 폭발과 함께 무너질 칸
  bombs: [],
  rematch: false,
  endsAt: 0,
  hostId: null,
  lastDead: [],
  ranking: null,
  special: null,   // dark | wild | confuse | hot
  hideAt: 0,
  wildPending: 0,
  bombCount: 0,
  cells: [],
  items: new Map(), // 칸 -> 아이템 종류
  votes: new Map(), // 탈락자 id -> 칸
  ghost: null,      // 유령 투표로 정해진 칸
  pushDeaths: 0,    // 이번 라운드에 밀려 떨어져 탈락한 사람 수
  carrier: null,    // 폭탄 돌리기 라운드에서 폭탄을 든 사람 id
  flameBy: new Map(), // 화염 아이템으로 생긴 불구덩이 칸 -> 쓴 사람 id
  gameNo: 0,
};

function squareTiles(size) {
  const min = (SIZE - size) / 2, set = new Set();
  for (let y = min; y < min + size; y++) for (let x = min; x < min + size; x++) set.add(y * SIZE + x);
  return set;
}
G.tiles = squareTiles(SIZE);
// 중심에서 먼 정도: 바깥 줄일수록 큼
const ringOf = (c) => Math.max(Math.abs((c % SIZE) - 3.5), Math.abs(Math.floor(c / SIZE) - 3.5));

const idx = (x, y) => y * SIZE + x;
const now = () => Date.now();
const alivePlayers = () => [...players.values()].filter((p) => p.alive);

function occupied(x, y) {
  for (const p of players.values()) if (p.alive && p.x === x && p.y === y) return true;
  return false;
}

function randomFreeTile(exclude) {
  const free = [...G.tiles].filter((c) => !(exclude && exclude.has(c)) && !occupied(c % SIZE, Math.floor(c / SIZE)));
  if (!free.length) return null;
  const c = free[Math.floor(Math.random() * free.length)];
  return [c % SIZE, Math.floor(c / SIZE)];
}

function shuffle(a) {
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// 캐릭터 겉모습(12종 × 색 3가지 = 36가지). 아직 아무도 안 쓰는 모습, 그중에서도 덜 쓰인 종류부터 줍니다.
const LOOK_TYPES = 12, LOOK_VARIANTS = 3;
function pickLook() {
  const used = new Set(), perType = new Array(LOOK_TYPES).fill(0);
  for (const p of players.values()) { used.add(p.look); perType[Math.floor(p.look / LOOK_VARIANTS)]++; }
  let free = [];
  for (let i = 0; i < LOOK_TYPES * LOOK_VARIANTS; i++) if (!used.has(i)) free.push(i);
  if (!free.length) return Math.floor(Math.random() * LOOK_TYPES * LOOK_VARIANTS);
  const least = Math.min(...free.map((i) => perType[Math.floor(i / LOOK_VARIANTS)]));
  free = free.filter((i) => perType[Math.floor(i / LOOK_VARIANTS)] === least);
  return pick(free);
}

function pickHost() {
  const cur = players.get(G.hostId);
  if (cur && cur.connected) return;
  const next = [...players.values()].find((p) => p.connected);
  G.hostId = next ? next.id : null;
}

function resetToLobby() {
  clearTimers();
  for (const p of [...players.values()]) if (!p.connected) players.delete(p.id);
  Object.assign(G, { phase: 'lobby', round: 0, tiles: squareTiles(SIZE), fall: [], bombs: [], rematch: false, endsAt: 0, lastDead: [], ranking: null, special: null, hideAt: 0, wildPending: 0, bombCount: 0, ghost: null, carrier: null });
  G.items.clear(); G.votes.clear(); G.flameBy.clear();
  for (const p of players.values()) { p.alive = false; }
  for (const p of players.values()) {
    const c = randomFreeTile();
    p.x = c[0]; p.y = c[1]; p.alive = true; p.moves = 0; p.outRound = 0; p.cause = ''; p.items = []; p.kills = 0; p.hitBy = null; p.noHotUntil = 0; p.frozenUntil = 0; p.pushReadyAt = 0;
  }
  pickHost();
  dirty = true;
}

function startGame() {
  if (G.phase !== 'lobby') return;
  for (const p of [...players.values()]) if (!p.connected) players.delete(p.id);
  if (players.size < CONFIG.minPlayersToStart) return;
  // 인원에 맞는 판 크기로 시작하고 모두 무작위 자리에 다시 배치
  let size = SIZE;
  for (const st of CONFIG.startSizes) if (players.size <= st.players) { size = st.size; break; }
  G.tiles = squareTiles(size);
  G.fall = [];
  for (const p of players.values()) p.alive = false;
  for (const p of players.values()) {
    const c = randomFreeTile();
    p.x = c[0]; p.y = c[1]; p.alive = true; p.moves = 0; p.outRound = 0; p.cause = ''; p.items = []; p.kills = 0; p.hitBy = null; p.noHotUntil = 0; p.frozenUntil = 0; p.pushReadyAt = 0;
  }
  for (const c of conns) { const q = players.get(c.pid); if (q) send(c, JSON.stringify({ t: 'push', readyAt: 0 })); }
  G.gameNo++; G.votes.clear(); G.items.clear(); G.pushDeaths = 0;
  G.round = 0; G.ranking = null; G.lastDead = [];
  nextRound();
}

function nextRound() {
  timers = [];
  const noDeathLast = G.round >= 1 && G.lastDead.length === 0 && G.pushDeaths === 0 && !G.rematch;
  G.pushDeaths = 0;
  G.round++;
  G.rematch = false;
  G.lastDead = [];
  const alive = alivePlayers().length;
  const T = G.tiles.size;
  const ratio = Math.min(CONFIG.fireRatioMax, CONFIG.fireRatioStart + CONFIG.fireRatioStep * (G.round - 1));
  const fireFor = (R) => Math.min(Math.max(1, Math.floor(R * ratio)), Math.max(0, R - alive));

  // 1) 영영 무너질 칸: 남은 칸을 생존자의 2배로 맞춥니다(바깥쪽부터, 한 번에 너무 많이 사라지지 않게 상한 적용).
  //    지난 라운드에 아무도 탈락하지 않았다면 1칸이 더 사라집니다.
  const cap = Math.max(2, Math.ceil(T * CONFIG.crumbleMaxRatio));
  let K = Math.min(cap, Math.max(0, T - alive * CONFIG.tilesPerAlive));
  if (noDeathLast) K = Math.max(K, CONFIG.idleCrumble);
  if (K === 0 && fireFor(T) === 0) K = 1; // 불도 무너짐도 없는 빈 라운드 방지
  K = Math.min(K, T - 1);
  const byRing = shuffle([...G.tiles]).sort((a, b) => ringOf(b) - ringOf(a));
  const fall = byRing.slice(0, K);
  let rest = byRing.slice(K);
  const R = rest.length;

  // 2) 불구덩이: 남는 칸의 일부만. 모두가 설 자리는 남기고, 칸이 모자랄 때는 불을 놓지 않습니다.
  const fire = fireFor(R);

  // 3) 유령 투표: 가장 많은 표를 받은 칸이 불구덩이(불이 없는 라운드에는 무너지는 칸)가 됩니다
  const tally = new Map();
  for (const [pid, c] of G.votes) {
    const v = players.get(pid);
    if (v && !v.alive && G.tiles.has(c)) tally.set(c, (tally.get(c) || 0) + 1);
  }
  G.votes.clear();
  let ghost = null, best = 0;
  for (const [c, nv] of shuffle([...tally])) if (nv > best) { best = nv; ghost = c; }
  if (ghost !== null && fire === 0 && fall.length && !fall.includes(ghost)) {
    rest.splice(rest.indexOf(ghost), 1);
    rest.push(fall.pop());
    fall.push(ghost);
  }
  G.ghost = ghost;
  G.fall = fall;
  G.cells = rest;

  // 특수 라운드: 불구덩이가 2칸 미만이면 암전·들불은 의미가 없어 혼란만 나옵니다
  // 생존자가 hotMinAlive명 미만이면 폭탄 돌리기는 나오지 않습니다(막판에는 넘긴 쪽이 일방적으로 유리해서)
  let pool = fire >= 2 ? SPECIALS : ['confuse', 'hot'];
  if (alive < CONFIG.hotMinAlive) pool = pool.filter((x) => x !== 'hot');
  G.special = G.round % CONFIG.specialEvery === 0 ? pick(pool) : null;
  G.flameBy.clear();
  G.carrier = null;
  if (G.special === 'hot') {
    // 폭탄 돌리기: 무작위 한 명이 폭탄을 들고 시작. 다른 사람에게 부딪히면 넘어갑니다.
    const c = pick(alivePlayers());
    G.carrier = c.id; c.hitBy = null;
    note(c, '폭탄을 받았습니다! 다른 사람에게 부딪혀 넘기세요.');
  }

  const order = shuffle(rest.slice());
  if (ghost !== null && fire > 0 && order.includes(ghost)) { order.splice(order.indexOf(ghost), 1); order.unshift(ghost); }
  const all = order.slice(0, fire);
  G.bombCount = all.length;

  const warn = Math.max(CONFIG.warnMinMs, CONFIG.warnStartMs - CONFIG.warnStepMs * (G.round - 1));

  // 들불: 처음엔 60%만 보이고, 예고 시간의 절반이 지나면 불 옆으로 번집니다(총 개수는 같음)
  G.wildPending = 0;
  if (G.special === 'wild' && all.length >= 3) {
    const first = Math.ceil(all.length * 0.6);
    G.bombs = all.slice(0, first);
    G.wildPending = all.length - first;
    later(spreadFire, warn / 2);
  } else {
    G.bombs = all;
  }

  // 암전: 잠깐 보여 준 뒤 숨깁니다(숨긴 동안에는 위치를 아예 보내지 않음)
  G.hideAt = 0;
  if (G.special === 'dark') {
    G.hideAt = now() + CONFIG.darkShowMs;
    later(() => { dirty = true; }, CONFIG.darkShowMs + 5);
  }

  // 아이템: 불구덩이도 무너질 칸도 아닌 빈칸에 등장, 이번 라운드 동안만 유지
  G.items.clear();
  if (alive >= CONFIG.itemMinAlive) {
    const taken = new Set(G.bombs);
    const free = shuffle(rest.filter((c) => !taken.has(c) && !occupied(c % SIZE, Math.floor(c / SIZE))));
    const count = Math.min(free.length, 1 + Math.floor(alive / CONFIG.itemPerAlive));
    for (let i = 0; i < count; i++) G.items.set(free[i], pick(ITEM_POOL));
  }

  G.phase = 'warn';
  G.endsAt = now() + warn;
  dirty = true;
  later(explode, warn);
}

function spreadFire() {
  if (G.phase !== 'warn' || !G.wildPending) return;
  const fire = new Set(G.bombs);
  const near = [], far = [];
  for (const c of G.cells) {
    if (fire.has(c)) continue;
    const x = c % SIZE, y = (c - x) / SIZE;
    const adj = (x > 0 && fire.has(c - 1)) || (x < SIZE - 1 && fire.has(c + 1)) || fire.has(c - SIZE) || fire.has(c + SIZE);
    (adj ? near : far).push(c);
  }
  const add = shuffle(near).concat(shuffle(far)).slice(0, G.wildPending);
  for (const c of add) { G.bombs.push(c); G.items.delete(c); }
  G.wildPending = 0;
  dirty = true;
}

function explode() {
  const bombSet = new Set(G.bombs), fallSet = new Set(G.fall);
  const alive = alivePlayers();
  const dead = [];
  // 방패는 갖고만 있어도 자동으로 한 번 막아 주고 사라집니다
  const shielded = (p, what) => {
    const i = p.items.indexOf('shield');
    if (i < 0) return false;
    p.items.splice(i, 1);
    note(p, '방패가 ' + what + ' 막아 줬습니다!');
    broadcast({ t: 'fx', kind: 'shield', id: p.id, name: p.name, x: p.x, y: p.y });
    return true;
  };
  for (const p of alive) {
    const c = idx(p.x, p.y);
    if (fallSet.has(c)) dead.push([p, '무너진 칸', null]);
    else if (bombSet.has(c)) { if (!shielded(p, '불길을')) dead.push([p, '불구덩이', G.flameBy.get(c) || null]); }
    else if (G.carrier === p.id) { if (!shielded(p, '폭탄을')) dead.push([p, '폭탄', null]); }
  }
  G.carrier = null;
  for (const c of G.fall) G.tiles.delete(c);
  G.fall = [];
  G.items.clear();
  G.wildPending = 0;

  if (dead.length === alive.length) {
    // 남은 전원이 동시에 탈락 → 그 인원끼리 가운데 판에서 재대결
    G.rematch = true;
    G.tiles = squareTiles(alive.length <= 8 ? 4 : alive.length <= 20 ? 6 : 8);
    for (const p of alive) p.alive = false;
    for (const p of alive) { const c = randomFreeTile(); p.x = c[0]; p.y = c[1]; p.alive = true; }
  } else {
    for (const [p, cause, flameOwner] of dead) {
      p.alive = false; p.outRound = G.round; p.cause = cause; p.items = [];
      // 처치 기록: 화염 주인, 아니면 이번 라운드에 마지막으로 나를 공격한 사람
      const kid = flameOwner || (p.hitBy && p.hitBy.round === G.round ? p.hitBy.id : null);
      const killer = kid ? players.get(kid) : null;
      if (killer && killer !== p) {
        killer.kills++;
        broadcast({ t: 'kill', killer: killer.name, kid: killer.id, victim: p.name, vid: p.id, cause });
      }
    }
    G.lastDead = dead.map(([p]) => p.id);
  }

  dirty = true;
  if (alivePlayers().length <= 1) return endGame();
  G.phase = 'settle';
  G.endsAt = now() + CONFIG.settleMs;
  later(nextRound, CONFIG.settleMs);
}

function endGame() {
  clearTimers();
  G.phase = 'ended';
  G.endsAt = 0;
  const all = [...players.values()];
  const score = (p) => (p.alive ? Infinity : p.outRound);
  G.ranking = all
    .map((p) => {
      const rank = 1 + all.filter((q) => score(q) > score(p)).length;
      const pts = all.length - rank + (rank === 1 ? CONFIG.winnerBonus : 0) + p.kills * CONFIG.killBonus; // 이긴 사람 수 + 우승 보너스 + 처치 보너스
      return { p, id: p.id, name: p.name, rank, round: p.alive ? 0 : p.outRound, cause: p.cause, moves: p.moves, kills: p.kills, pts };
    })
    .sort((a, b) => a.rank - b.rank || a.name.localeCompare(b.name));
  for (const r of G.ranking) { r.p.score += r.pts; if (r.rank === 1) r.p.wins++; r.total = r.p.score; delete r.p; }
  dirty = true;
}

// ---------- 메시지 처리 ----------
const DIRS = { U: [0, -1], D: [0, 1], L: [-1, 0], R: [1, 0] };

function cleanName(raw) {
  const s = String(raw || '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, 8);
  return s || '플레이어' + nextId;
}

function note(p, text) {
  const raw = JSON.stringify({ t: 'note', text });
  for (const c of conns) if (c.pid === p.id) send(c, raw);
}

const ITEM_NAME = { shield: '방패', teleport: '순간이동', freeze: '얼음', swap: '자리 바꾸기', flame: '화염' };

function broadcast(obj) {
  const raw = JSON.stringify(obj);
  for (const c of conns) send(c, raw);
}

// 누가 누구를 공격했는지 기록(그 라운드에 탈락하면 처치로 인정)
function markHit(target, by) { if (target !== by) target.hitBy = { id: by.id, round: G.round }; }

// 아이템 칸에 들어서면(밀려서 들어가도) 줍습니다. 여러 개를 가질 수 있고 주운 순서대로 씁니다.
function pickup(p) {
  const c = idx(p.x, p.y);
  const type = G.items.get(c);
  if (!type || p.items.length >= CONFIG.maxItems) return;
  G.items.delete(c);
  p.items.push(type);
  note(p, type === 'shield' ? '방패 획득! 불구덩이에서 자동으로 한 번 막아 줍니다.' : ITEM_NAME[type] + ' 획득! 스페이스바로 사용하세요.');
}

// 가진 아이템 중 가장 먼저 주운 것(방패 제외)을 사용. 누가 무엇을 썼는지 모두에게 알립니다.
function useItem(p) {
  const t = now();
  if (!p.alive || t < p.frozenUntil) return;
  if (G.phase !== 'warn' && G.phase !== 'settle') return;
  const i = p.items.findIndex((x) => x !== 'shield');
  if (i < 0) { if (p.items.length) note(p, '방패는 누르지 않아도 자동으로 막아 줍니다.'); return; }
  const type = p.items[i];
  if (type === 'flame' && G.phase !== 'warn') { note(p, '화염은 폭발 예고 중에만 쓸 수 있습니다.'); return; }
  const others = alivePlayers().filter((q) => q !== p);
  if (type === 'swap' && !others.length) return;
  p.items.splice(i, 1);
  const fx = { t: 'fx', kind: type, id: p.id, name: p.name, x: p.x, y: p.y };
  if (type === 'teleport') {
    const dest = randomFreeTile(new Set([...G.fall, ...G.bombs])) || randomFreeTile(new Set(G.fall));
    if (dest) { p.x = dest[0]; p.y = dest[1]; }
    fx.tx = p.x; fx.ty = p.y;
    pickup(p);
  } else if (type === 'freeze') {
    const until = t + CONFIG.freezeMs;
    fx.hit = 0; fx.r = CONFIG.freezeRadius;
    for (const q of others) {
      if (Math.max(Math.abs(q.x - p.x), Math.abs(q.y - p.y)) > CONFIG.freezeRadius) continue;
      q.frozenUntil = until; fx.hit++; // 얼음은 처치로 인정하지 않습니다
      note(q, p.name + '의 얼음에 맞아 잠깐 얼어붙었습니다!');
    }
    later(() => { dirty = true; }, CONFIG.freezeMs + 10);
  } else if (type === 'swap') {
    // 가장 가까운 사람과 자리를 맞바꿉니다(같은 거리면 무작위)
    const dist = (q) => Math.abs(q.x - p.x) + Math.abs(q.y - p.y);
    const best = Math.min(...others.map(dist));
    const target = pick(others.filter((q) => dist(q) === best));
    const ox = p.x, oy = p.y;
    p.x = target.x; p.y = target.y; target.x = ox; target.y = oy;
    markHit(target, p);
    fx.tx = p.x; fx.ty = p.y; fx.target = target.name;
    note(target, p.name + ' 님이 자리를 바꿔 버렸습니다!');
  } else if (type === 'flame') {
    // 내 상하좌우 칸을 이번 라운드의 불구덩이로 만듭니다
    const taken = new Set([...G.fall, ...G.bombs]);
    fx.cells = [];
    for (const [dx, dy] of Object.values(DIRS)) {
      const x = p.x + dx, y = p.y + dy, c = idx(x, y);
      if (x < 0 || x >= SIZE || y < 0 || y >= SIZE || !G.tiles.has(c) || taken.has(c)) continue;
      G.bombs.push(c); G.flameBy.set(c, p.id); G.items.delete(c); fx.cells.push(c);
    }
    G.bombCount = Math.max(G.bombCount, G.bombs.length);
  }
  broadcast(fx);
  dirty = true;
}

function onMessage(conn, msg) {
  if (!msg || typeof msg !== 'object') return;

  if (msg.t === 'join') {
    // 이미 플레이어가 붙은 연결의 재입장 요청은 무시합니다(한 연결이 자리를 여러 개 차지하지 못하게)
    if (conn.pid && players.has(conn.pid)) return;
    let p = null;
    if (typeof msg.token === 'string') p = [...players.values()].find((q) => q.token === msg.token) || null;
    if (p) {
      for (const c of conns) if (c !== conn && c.pid === p.id) c.pid = null; // 같은 사람의 이전 연결
      p.connected = true;
    } else if (G.phase === 'lobby' && players.size < CONFIG.maxPlayers && G.tiles.size > players.size) {
      const c = randomFreeTile();
      p = { look: pickLook(), id: nextId++, token: crypto.randomBytes(12).toString('hex'), name: cleanName(msg.name), x: c[0], y: c[1], alive: true, connected: true, lastMove: 0, moves: 0, outRound: 0, cause: '', discAt: 0, items: [], kills: 0, hitBy: null, noHotUntil: 0, frozenUntil: 0, pushReadyAt: 0, score: 0, wins: 0, lastChat: 0, lastEmote: 0 };
      players.set(p.id, p);
    }
    conn.pid = p ? p.id : null;
    pickHost();
    send(conn, JSON.stringify({ t: 'hello', id: p ? p.id : null, token: p ? p.token : null, max: CONFIG.maxPlayers, cooldown: CONFIG.moveCooldownMs, chat: chatLog, pushReadyAt: p ? p.pushReadyAt : 0 }));
    dirty = true;
    return;
  }

  const p = players.get(conn.pid);
  if (!p) return;

  if (msg.t === 'move') {
    let d = DIRS[msg.d];
    if (!d || !p.alive) return;
    if (G.phase !== 'lobby' && G.phase !== 'warn' && G.phase !== 'settle') return;
    const t = now();
    if (t < p.frozenUntil) return;
    if (t - p.lastMove < CONFIG.moveCooldownMs - 20) return;
    if (G.special === 'confuse' && G.phase === 'warn') d = [-d[0], -d[1]]; // 혼란: 방향 반전
    const inside = (x, y) => x >= 0 && x < SIZE && y >= 0 && y < SIZE && G.tiles.has(idx(x, y));
    const nx = p.x + d[0], ny = p.y + d[1];
    if (!inside(nx, ny)) return;
    if (occupied(nx, ny)) {
      const target = alivePlayers().find((q) => q.x === nx && q.y === ny);
      if (!target) return;
      // 폭탄 돌리기: 폭탄을 든 사람이 부딪히면 폭탄이 넘어갑니다
      if (G.carrier === p.id && G.phase === 'warn' && t >= target.noHotUntil) {
        G.carrier = target.id; p.noHotUntil = t + CONFIG.hotPassLockMs; p.lastMove = t;
        markHit(target, p);
        note(target, p.name + ' 님이 폭탄을 넘겼습니다! 다른 사람에게 부딪혀 넘기세요.');
        broadcast({ t: 'fx', kind: 'hot', id: p.id, name: p.name, x: p.x, y: p.y, tx: nx, ty: ny, target: target.name });
        dirty = true;
      }
      // 한 칸에 한 명. Shift를 누른 채라면 밀치기: 뒤에 줄지어 선 사람들까지 한꺼번에 밉니다.
      if (!msg.push || t < p.pushReadyAt) return;
      const chain = [target];
      let cx = nx + d[0], cy = ny + d[1];
      while (inside(cx, cy) && occupied(cx, cy)) {
        chain.push(alivePlayers().find((q) => q.x === cx && q.y === cy));
        cx += d[0]; cy += d[1];
      }
      // 줄 끝이 구덩이나 판 밖이면 맨 끝 사람이 떨어져 즉시 탈락합니다(로비에서는 밀 수 없음)
      const edge = !inside(cx, cy);
      if (edge && G.phase === 'lobby') return;
      let fell = null;
      for (let i = chain.length - 1; i >= 0; i--) {
        const q = chain[i];
        if (edge && i === chain.length - 1) { fell = q; q.x += d[0]; q.y += d[1]; continue; }
        q.x += d[0]; q.y += d[1]; q.lastMove = t;
        markHit(q, p);
        note(q, p.name + '에게 밀렸습니다!');
        pickup(q);
      }
      p.lastMove = t; p.pushReadyAt = t + CONFIG.pushCooldownMs;
      for (const c of conns) if (c.pid === p.id) send(c, JSON.stringify({ t: 'push', readyAt: p.pushReadyAt }));
      broadcast({ t: 'fx', kind: 'push', id: p.id, name: p.name, x: p.x, y: p.y, tx: nx + d[0], ty: ny + d[1], target: target.name, count: chain.length, ids: chain.map((q) => q.id), fell: fell ? fell.id : null });
      if (fell) {
        fell.alive = false; fell.outRound = G.round; fell.cause = '밀려 떨어짐'; fell.items = [];
        if (G.carrier === fell.id) G.carrier = null;
        G.pushDeaths++;
        p.kills++;
        note(fell, p.name + ' 님에게 밀려 떨어졌습니다!');
        broadcast({ t: 'kill', killer: p.name, kid: p.id, victim: fell.name, vid: fell.id, cause: '밀려 떨어짐' });
        if (alivePlayers().length <= 1) { dirty = true; endGame(); return; }
      }
      dirty = true;
      return;
    }
    p.x = nx; p.y = ny; p.lastMove = t;
    if (G.phase !== 'lobby') p.moves++;
    pickup(p);
    dirty = true;
  } else if (msg.t === 'chat') {
    const t = now();
    if (t - (p.lastChat || 0) < CONFIG.chatCooldownMs) return;
    const text = String(msg.text || '').replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, CONFIG.chatMaxLen);
    if (!text) return;
    p.lastChat = t;
    const line = { t: 'chat', id: p.id, name: p.name, text, out: !p.alive && G.phase !== 'lobby' && G.phase !== 'ended' };
    chatLog.push(line);
    if (chatLog.length > CONFIG.chatHistory) chatLog.shift();
    const raw = JSON.stringify(line);
    for (const c of conns) send(c, raw);
  } else if (msg.t === 'use') {
    useItem(p);
  } else if (msg.t === 'emote') {
    const k = Number(msg.k), t = now();
    if (!Number.isInteger(k) || k < 0 || k >= EMOTE_COUNT || !p.alive) return;
    if (t - p.lastEmote < CONFIG.emoteCooldownMs) return;
    p.lastEmote = t;
    const raw = JSON.stringify({ t: 'emote', id: p.id, k });
    for (const c of conns) send(c, raw);
  } else if (msg.t === 'vote') {
    const c = Number(msg.c);
    if (p.alive || (G.phase !== 'warn' && G.phase !== 'settle')) return;
    if (!Number.isInteger(c) || c < 0 || c >= SIZE * SIZE) return;
    G.votes.set(p.id, c);
    dirty = true;
  } else if (msg.t === 'resetScores') {
    if (p.id !== G.hostId || G.phase !== 'lobby') return;
    for (const q of players.values()) { q.score = 0; q.wins = 0; }
    G.gameNo = 0;
    dirty = true;
  } else if (msg.t === 'start') {
    if (p.id === G.hostId) startGame();
  } else if (msg.t === 'lobby') {
    if (p.id === G.hostId && G.phase !== 'lobby') resetToLobby();
  }
}

function snapshot() {
  const t = now();
  const showing = G.phase === 'warn' || G.phase === 'settle';
  const hidden = G.special === 'dark' && G.phase === 'warn' && t >= G.hideAt;
  const votes = new Map();
  for (const c of G.votes.values()) votes.set(c, (votes.get(c) || 0) + 1);
  return JSON.stringify({
    t: 's', now: t, phase: G.phase, round: G.round, tiles: [...G.tiles],
    fall: G.phase === 'warn' ? G.fall : [],
    bombs: showing && !hidden ? G.bombs : [],
    bombCount: G.bombCount, hidden, special: showing ? G.special : null,
    ghost: showing && !hidden ? G.ghost : null,
    rematch: G.rematch, endsAt: G.endsAt, hostId: G.hostId,
    lastDead: G.lastDead, ranking: G.ranking, gameNo: G.gameNo,
    carrier: G.phase === 'warn' ? G.carrier : null,
    items: G.phase === 'warn' ? [...G.items] : [],
    votes: [...votes],
    players: [...players.values()].map((p) => [p.id, p.name, p.x, p.y, p.alive ? 1 : 0, p.connected ? 1 : 0, p.items.indexOf('shield') >= 0 ? 1 : 0, t < p.frozenUntil ? 1 : 0, p.score, p.items, p.kills, p.look]),
  });
}

setInterval(() => {
  const t = now();
  // 로비·결과 화면에서 오래 끊긴 사람 정리, 진행자 재지정
  for (const p of [...players.values()]) {
    if (!p.connected && t - p.discAt > CONFIG.dropAfterMs) {
      if (G.phase === 'lobby') { players.delete(p.id); dirty = true; }
      if (p.id === G.hostId) { pickHost(); dirty = true; }
    }
  }
  if (!dirty) return;
  dirty = false;
  const s = snapshot();
  for (const c of conns) send(c, s);
}, CONFIG.tickMs);

// ---------- HTTP + WebSocket (의존성 없는 최소 구현) ----------
const server = http.createServer((req, res) => {
  const url = req.url.split('?')[0];
  if (url === '/' || url === '/index.html') {
    fs.readFile(INDEX_HTML, (err, data) => {
      if (err) { res.writeHead(500); res.end('index.html not found'); return; }
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-cache' });
      res.end(data);
    });
  } else if (url === '/health') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ phase: G.phase, players: players.size, connections: conns.size }));
  } else {
    res.writeHead(404); res.end('Not found');
  }
});

function frame(opcode, payload) {
  const len = payload.length;
  let head;
  if (len < 126) head = Buffer.from([0x80 | opcode, len]);
  else if (len < 65536) { head = Buffer.alloc(4); head[0] = 0x80 | opcode; head[1] = 126; head.writeUInt16BE(len, 2); }
  else { head = Buffer.alloc(10); head[0] = 0x80 | opcode; head[1] = 127; head.writeBigUInt64BE(BigInt(len), 2); }
  return Buffer.concat([head, payload]);
}

function send(conn, text) {
  if (conn.closed) return;
  try { conn.sock.write(frame(1, Buffer.from(text))); } catch (e) { drop(conn); }
}

function drop(conn) {
  if (conn.closed) return;
  conn.closed = true;
  conns.delete(conn);
  try { conn.sock.destroy(); } catch (e) { /* 이미 닫힘 */ }
  const p = players.get(conn.pid);
  if (p && ![...conns].some((c) => c.pid === p.id)) { p.connected = false; p.discAt = now(); dirty = true; }
}

function onData(conn, chunk) {
  conn.buf = Buffer.concat([conn.buf, chunk]);
  if (conn.buf.length > 65536) return drop(conn);
  for (;;) {
    const b = conn.buf;
    if (b.length < 2) return;
    const fin = b[0] & 0x80, op = b[0] & 0x0f, masked = b[1] & 0x80;
    let len = b[1] & 0x7f, off = 2;
    if (len === 126) { if (b.length < 4) return; len = b.readUInt16BE(2); off = 4; }
    else if (len === 127) return drop(conn);
    if (!masked) return drop(conn);
    if (b.length < off + 4 + len) return;
    const mask = b.subarray(off, off + 4);
    const payload = Buffer.from(b.subarray(off + 4, off + 4 + len));
    for (let i = 0; i < len; i++) payload[i] ^= mask[i & 3];
    conn.buf = b.subarray(off + 4 + len);

    if (op === 8) return drop(conn);
    if (op === 9) { try { conn.sock.write(frame(10, payload)); } catch (e) { return drop(conn); } continue; }
    if (op === 10) continue;
    if (op !== 0 && op !== 1) return drop(conn);
    conn.parts.push(payload);
    if (!fin) continue;
    const text = Buffer.concat(conn.parts).toString('utf8');
    conn.parts = [];

    // 과도한 전송 차단: 초당 60건 초과 시 무시
    const t = now();
    if (t - conn.winStart > 1000) { conn.winStart = t; conn.winCount = 0; }
    if (++conn.winCount > 60) continue;
    let msg = null;
    try { msg = JSON.parse(text); } catch (e) { continue; }
    try { onMessage(conn, msg); } catch (e) { console.error('message error', e); }
  }
}

server.on('upgrade', (req, sock) => {
  const key = req.headers['sec-websocket-key'];
  if (req.url.split('?')[0] !== '/ws' || !key) { sock.destroy(); return; }
  const accept = crypto.createHash('sha1').update(key + WS_GUID).digest('base64');
  sock.write('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ' + accept + '\r\n\r\n');
  sock.setNoDelay(true);
  const conn = { sock, buf: Buffer.alloc(0), parts: [], pid: null, closed: false, winStart: 0, winCount: 0 };
  conns.add(conn);
  sock.on('data', (c) => onData(conn, c));
  sock.on('close', () => drop(conn));
  sock.on('error', () => drop(conn));
});

// 연결 유지용 ping
setInterval(() => {
  const ping = frame(9, Buffer.alloc(0));
  for (const c of conns) { try { c.sock.write(ping); } catch (e) { drop(c); } }
}, 20000);

server.listen(CONFIG.port, '0.0.0.0', () => {
  console.log('36-Grid 서버 실행 중');
  console.log('  이 PC에서:      http://localhost:' + CONFIG.port);
  const nets = require('os').networkInterfaces();
  for (const list of Object.values(nets)) for (const n of list || []) {
    if (n.family === 'IPv4' && !n.internal) console.log('  다른 PC에서:    http://' + n.address + ':' + CONFIG.port);
  }
});
