// 게임 판정 코드. 화면, 소리, 네트워크를 직접 건드리지 않는다. 일어난 일은 S.events 에 쌓는다.
import { ARENA, BY_PLAYERS, TIME, BALL, PADDLE, SMASH, SCORE, BLOCKS, DROP, ITEMS, TRAPS, GHOST, DECREE, TAU } from './config.js';

const { R, PADDLE_R: RP, PADDLE_THICK: PT, BALL_R: BR, BOSS_R, POST_R, SPAWN_R, RINGS } = ARENA;
const D2R = Math.PI / 180;

export const norm = (a) => { a %= TAU; return a < 0 ? a + TAU : a; };
export const adiff = (a, b) => { let d = norm(a - b); if (d > Math.PI) d -= TAU; return d; };
export const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
export const zoneCenter = (k, n) => Math.PI / 2 + (k * TAU) / n;
export const zoneOf = (ang, n) => Math.floor(norm(ang - (Math.PI / 2 - Math.PI / n)) / (TAU / n)) % n;

export function sizeMul(p, now) { return p.sizeUntil > now ? p.sizeMul : 1; }
export function padHalf(p, n, now) { return (BY_PLAYERS[n].paddleDeg * D2R * sizeMul(p, now)) / 2; }
export function maxOff(p, n, now) { return Math.max(0, Math.PI / n - padHalf(p, n, now) - 0.07); }

// 패들 한 걸음. 서버와 화면(내 패들 미리 움직이기)이 같은 함수를 쓴다.
export function stepPaddle(p, n, dt, now) {
  const lim = maxOff(p, n, now);
  if (p.awayUntil > now) { p.off = clamp(p.off, -lim, lim); return; }
  const speed = PADDLE.SPEED * (BY_PLAYERS[n].speedMul || 1) * (p.mondayUntil > now ? PADDLE.MONDAY_MUL : 1);
  const rev = p.reverseUntil > now ? -1 : 1;
  if (p.in.tg != null) {
    const target = clamp(p.in.tg * rev, -lim, lim);
    p.off += clamp(target - p.off, -speed * dt, speed * dt);
  } else {
    p.off += p.in.d * rev * speed * dt;
  }
  p.off = clamp(p.off, -lim, lim);
}

// ---------- 아레나(서류 탑) 만들기 ----------
const PATTERNS = {
  1: [{ 1: ['n'] }, { 1: ['n'] }, null],
  2: [{ 2: ['h', 'n'] }, { 1: ['n'] }, { 4: ['h', 'h', 'n', 'h'], 3: ['h', 'h', 'n'], 2: ['h', 'n'] }],
  3: [{ 1: ['h'] }, { 4: ['u', 'n', null, 'n'], 3: ['u', 'n', 'n'], 2: ['u', 'n'] }, { 4: ['n', 'h', 'n', null], 3: ['n', 'h', null], 2: ['n', 'h'] }],
  4: [{ 1: ['h'] }, { 4: ['u', 'n', null, 'n'], 3: ['u', 'n', null], 2: ['u', null] }, { 4: ['m', null, 'n', null], 3: ['m', null, 'n'], 2: ['m', null] }],
  5: [{ 2: ['h', 'h'] }, { 4: ['u', 'a', 'n', null], 3: ['a', 'n', 'u'], 2: ['a', 'n'] }, { 4: ['m', 'n', null, 'n'], 3: ['m', null, 'n'], 2: ['m', null] }],
};

export function ringCounts(n) { return [8, 12, 16].map((t) => n * Math.max(1, Math.round(t / n))); }

export function buildBlocks(arena, n, rnd = Math.random) {
  const counts = ringCounts(n);
  const blocks = [];
  PATTERNS[arena].forEach((pat, ri) => {
    if (!pat) { if (n < 6) return; pat = { 1: ['n'] }; } // 1라운드: 6명 이상이면 안쪽 고리도 채운다
    const count = counts[ri];
    const period = [4, 3, 2, 1].find((q) => pat[q] && count % q === 0);
    const types = pat[period];
    const w = TAU / count;
    for (let i = 0; i < count; i++) {
      const type = types[i % period];
      if (!type) continue;
      blocks.push({
        id: blocks.length, ring: ri, r0: RINGS[ri][0], r1: RINGS[ri][1], a0: i * w + (ri === 1 ? w / 2 : 0), w,
        type, hp: BLOCKS.HP[type], dead: false, dir: i % 4 < 2 ? 1 : -1, cd: BLOCKS.ATTACK_EVERY * (0.4 + rnd()), revenge: -1,
      });
    }
  });
  return blocks;
}

// ---------- 라운드 만들기 ----------
export function createRound({ n, arena, aceSeat = -1, rookieSeat = -1, rnd = Math.random }) {
  const cfg = BY_PLAYERS[n];
  const S = {
    n, arena, cfg, rnd, t: 0, over: false, reason: null, sudden: false, suddenAt: 0, nextAdd: 0, bonus: 0,
    rot: 0, bossHp: BLOCKS.BOSS_HP, bossHitAt: -9, players: [], balls: [], blocks: buildBlocks(arena, n, rnd),
    caps: [], bullets: [], events: [], order: [], pending: [], snq: [], lastVictim: -1, nextId: 1, ranking: null,
    decrees: [...DECREE.AT], fastUntil: 0, darkUntil: 0, heavyNext: 0,
  };
  for (let k = 0; k < n; k++) {
    S.players.push({
      seat: k, zc: zoneCenter(k, n), off: 0, hp: cfg.hp, alive: true, in: { d: 0, tg: null },
      smashPress: -9, smashHold: false, smashCd: 0, accelUntil: 0, sizeMul: 1, sizeUntil: 0,
      shieldUntil: k === rookieSeat ? 25 : 0, vacUntil: 0, invUntil: 0, magnet: false, holding: false, holdStart: 0, bombNext: false,
      reverseUntil: 0, fogUntil: 0, mondayUntil: 0, awayUntil: 0, ace: k === aceSeat, rival: (k + n / 2) % n,
      score: 0, grudge: new Set(), goalTimes: [], concededAt: -9, ghostCd: 0, killer: -1,
      stats: { smash: 0, goals: 0, blocks: 0, toss: 0, grudge: 0 },
    });
  }
  for (let i = 0; i < cfg.balls; i++) spawnBall(S, -1, false, i);
  return S;
}

const aliveList = (S) => S.players.filter((p) => p.alive);

function ballTarget(S) {
  const a = aliveList(S).length;
  const base = a <= 2 ? 2 : a <= 4 ? 3 : a <= 6 ? 4 : a <= 8 ? 5 : 6;
  return Math.min(S.cfg.maxBalls, Math.min(base, S.cfg.balls) + S.bonus);
}

function spawnBall(S, avoid, extra, idx = -1, heavy = false) {
  let cand = aliveList(S).filter((p) => p.seat !== avoid);
  if (!cand.length) cand = aliveList(S);
  if (!cand.length) return;
  const p = idx >= 0 ? cand[Math.floor((idx * cand.length) / S.cfg.balls + S.rnd() * 0.99) % cand.length] : cand[Math.floor(S.rnd() * cand.length)];
  const ang = p.zc + (S.rnd() - 0.5) * (TAU / S.n) * 0.7;
  const dirA = ang + (S.rnd() - 0.5) * 0.9;
  S.balls.push({ id: S.nextId++, x: Math.cos(ang) * SPAWN_R, y: Math.sin(ang) * SPAWN_R, dx: Math.cos(dirA), dy: Math.sin(dirA), owner: -1, mul: BALL.START_MUL, smash: false, bomb: false, extra, held: -1, heldUntil: 0, heldD: 0, dmg: heavy ? 2 : 1 });
  S.events.push({ e: 'spawn' });
}

export function pressSmash(S, seat) {
  const p = S.players[seat];
  if (!p || S.over) return;
  const now = S.t;
  if (!p.alive) { // 탈락자의 복수: 나를 보낸 사람(없으면 멘탈이 가장 많은 사람)에게 호출을 쏜다
    if (now < p.ghostCd) return;
    const alive = S.players.filter((o) => o.alive);
    const target = (S.players[p.killer] && S.players[p.killer].alive ? S.players[p.killer] : alive.sort((a, b) => b.hp - a.hp)[0]);
    if (!target) return;
    p.ghostCd = now + GHOST.CD;
    fireBullet(S, Math.cos(p.zc) * (RP - 26), Math.sin(p.zc) * (RP - 26), target.seat);
    S.events.push({ e: 'ghost', s: seat, to: target.seat });
    return;
  }
  if (p.holding) { p.holdRelease = true; return; }
  if (p.awayUntil > now) return;
  // 누른 시각만 기억한다. 헛쳐도 벌칙은 없고, 실제로 성공했을 때만 재사용 대기가 시작된다
  p.smashPress = now;
  if (now >= p.smashCd) S.events.push({ e: 'swing', s: seat });
}

function startSudden(S) {
  if (S.sudden) return;
  S.sudden = true; S.suddenAt = S.t; S.nextAdd = S.t + BALL.SUDDEN_ADD_EVERY;
  S.events.push({ e: 'sudden' });
}

function dropCapsule(S, x, y) {
  const r = S.rnd();
  let table = null, trap = false;
  if (r < DROP.ITEM) table = ITEMS; else if (r < DROP.ITEM + DROP.TRAP) { table = TRAPS; trap = true; }
  if (!table) return;
  const keys = Object.keys(table);
  let total = keys.reduce((s, k) => s + table[k].w, 0), roll = S.rnd() * total, kind = keys[0];
  for (const k of keys) { roll -= table[k].w; if (roll <= 0) { kind = k; break; } }
  const d = Math.hypot(x, y) || 1;
  S.caps.push({ id: S.nextId++, x, y, vx: (x / d) * DROP.SPEED, vy: (y / d) * DROP.SPEED, kind, trap, by: -1, pushedUntil: 0 });
}

function destroyBlock(S, b, owner) {
  if (b.dead || b.type === 'u') return;
  b.dead = true; b.hp = 0; b.deadAt = S.t;
  const a = b.a0 + b.w / 2 + S.rot, rm = (b.r0 + b.r1) / 2, x = Math.cos(a) * rm, y = Math.sin(a) * rm;
  if (owner >= 0) { const o = S.players[owner]; o.score += SCORE.BLOCK[b.type]; o.stats.blocks++; }
  S.events.push({ e: 'brk', id: b.id, x, y, ty: b.type, by: owner });
  dropCapsule(S, x, y);
}

function hitBlock(S, ball, b) {
  if (b.type === 'u' || S.t < (ball.hitCd || 0)) { S.events.push({ e: 'tick' }); if (b.type !== 'u') return; }
  else {
    ball.hitCd = S.t + BALL.HIT_CD;
    b.hp--;
    if (b.hp <= 0) destroyBlock(S, b, ball.owner);
    else { S.events.push({ e: 'crack', id: b.id }); if (b.type === 'a') { b.revenge = ball.owner; b.cd = Math.min(b.cd, 0.6); } }
  }
  if (ball.bomb) {
    ball.bomb = false;
    const c = b.a0 + b.w / 2;
    for (const o of S.blocks) {
      if (o === b || o.dead || o.type === 'u' || Math.abs(o.ring - b.ring) > 1) continue;
      if (Math.abs(adiff(o.a0 + o.w / 2, c)) < (o.w + b.w) / 2 + 0.06) destroyBlock(S, o, ball.owner);
    }
    S.events.push({ e: 'boom', x: ball.x, y: ball.y });
  }
  if (ball.smash) { ball.smash = false; ball.mul = 1; }
}

function fireBullet(S, x, y, target) {
  const p = S.players[target];
  if (!p || !p.alive) return;
  const a = p.zc + p.off, tx = Math.cos(a) * RP, ty = Math.sin(a) * RP, d = Math.hypot(tx - x, ty - y) || 1;
  S.bullets.push({ id: S.nextId++, x, y, vx: ((tx - x) / d) * BLOCKS.BULLET_SPEED, vy: ((ty - y) / d) * BLOCKS.BULLET_SPEED });
  S.events.push({ e: 'shot' });
}

function pickTarget(S, exclude = -1) {
  const list = aliveList(S).filter((p) => p.seat !== exclude);
  if (!list.length) return -1;
  const weighted = [];
  for (const p of list) { weighted.push(p.seat); if (p.ace) weighted.push(p.seat); }
  return weighted[Math.floor(S.rnd() * weighted.length)];
}

function applyCapsule(S, p, c) {
  const now = S.t, k = c.kind;
  if (c.trap) {
    if (k === 'reverse') p.reverseUntil = now + TRAPS.reverse.dur;
    else if (k === 'fog') p.fogUntil = now + TRAPS.fog.dur;
    else if (k === 'monday') p.mondayUntil = now + TRAPS.monday.dur;
    else if (k === 'away') p.awayUntil = Math.max(p.awayUntil, now + TRAPS.away.dur);
    let toss = false;
    if (c.by >= 0 && c.by !== p.seat) { const o = S.players[c.by]; o.score += SCORE.TOSS; o.stats.toss++; toss = true; }
    S.events.push({ e: 'trap', s: p.seat, k, by: toss ? c.by : -1 });
    return;
  }
  if (k === 'accel') p.accelUntil = now + ITEMS.accel.dur;
  else if (k === 'shrink') { for (const o of S.players) if (o !== p && o.alive) { o.sizeMul = 0.6; o.sizeUntil = now + ITEMS.shrink.dur; } }
  else if (k === 'shield') p.shieldUntil = now + ITEMS.shield.dur;
  else if (k === 'grow') { p.sizeMul = 1.5; p.sizeUntil = now + ITEMS.grow.dur; }
  else if (k === 'multi') { for (let i = 0; i < 2; i++) if (S.balls.length < S.cfg.maxBalls) spawnBall(S, p.seat, true); }
  else if (k === 'magnet') p.magnet = true;
  else if (k === 'shred') p.bombNext = true;
  else if (k === 'card') p.hp = Math.min(S.cfg.hp, p.hp + 1);
  else if (k === 'vacation') p.vacUntil = now + ITEMS.vacation.dur;
  else if (k === 'snitch') {
    let target = S.players.find((o) => o.ace && o.alive && o !== p);
    if (!target) target = aliveList(S).filter((o) => o !== p).sort((a, b) => b.hp - a.hp)[0];
    if (target) for (let i = 0; i < 3; i++) S.snq.push({ at: now + 0.2 + i * 0.3, target: target.seat });
  }
  S.events.push({ e: 'item', s: p.seat, k });
}

function concede(S, p, ball) {
  const now = S.t, k = p.seat;
  const dmg = ball.dmg || 1;
  p.hp = Math.max(0, p.hp - dmg); p.invUntil = now + 1.5; p.concededAt = now; p.killer = ball.owner;
  const ev = { e: 'goal', v: k, by: -1, pts: 0, hp: p.hp, grudge: false, streak: 0, dmg };
  const o = S.players[ball.owner];
  if (o && o !== p) {
    let pts = SCORE.GOAL * (p.ace ? 2 : 1) + (o.rival === k ? SCORE.RIVAL_BONUS : 0);
    if (o.grudge.has(k)) { pts += SCORE.GRUDGE_BONUS; o.grudge.delete(k); o.stats.grudge++; ev.grudge = true; }
    p.grudge.add(o.seat);
    o.goalTimes = o.goalTimes.filter((t) => now - t <= SCORE.STREAK_WINDOW); o.goalTimes.push(now);
    if (o.goalTimes.length >= 2) { pts += SCORE.STREAK_BONUS; ev.streak = o.goalTimes.length; }
    o.score += pts; o.stats.goals++; ev.by = o.seat; ev.pts = pts;
  }
  S.lastVictim = k;
  if (p.hp <= 0) {
    p.alive = false; p.holding = false; S.order.push(k); ev.out = true;
    for (const b of S.balls) if (b.held === k) b.held = -1;
  }
  S.events.push(ev);
}

function paddleHit(S, p, ball, d, ux, uy) {
  const now = S.t;
  if (p.magnet && !p.holding) {
    p.magnet = false; p.holding = true; p.holdStart = now; p.holdRelease = false;
    ball.held = p.seat; ball.heldUntil = now + ITEMS.magnet.hold; ball.heldD = d; ball.owner = p.seat; ball.smash = false; ball.mul = 1;
    S.events.push({ e: 'hold', s: p.seat });
    return;
  }
  const half = padHalf(p, S.n, now);
  const t = clamp(d / half, -1, 1), phi = t * BALL.PADDLE_ANGLE * D2R;
  const c = Math.cos(phi), s = Math.sin(phi);
  ball.dx = -ux * c + -uy * s; ball.dy = -uy * c + ux * s;
  const counter = ball.smash && ball.owner !== p.seat;
  const smashOk = now >= p.smashCd && (p.smashHold || now - p.smashPress <= SMASH.WINDOW);
  let mul = p.accelUntil > now ? BALL.ACCEL : 1;
  if (smashOk) { mul = counter ? BALL.COUNTER : Math.min(BALL.MAX_MUL, mul * BALL.SMASH); p.smashCd = now + SMASH.COOLDOWN; p.smashPress = -9; p.stats.smash++; S.events.push({ e: 'smash', s: p.seat, c: counter }); }
  else S.events.push({ e: 'pad', s: p.seat });
  ball.mul = Math.min(BALL.MAX_MUL, mul); ball.smash = smashOk; ball.owner = p.seat;
  if (p.bombNext) { ball.bomb = true; p.bombNext = false; }
  const r = RP - PT / 2 - BR - 0.5;
  ball.x = ux * r; ball.y = uy * r;
}

function stepBall(S, ball, dt, speedMul) {
  const now = S.t, n = S.n;
  if (ball.held >= 0) {
    const p = S.players[ball.held];
    const a = p.zc + p.off, r = RP - PT / 2 - BR - 1;
    ball.x = Math.cos(a) * r; ball.y = Math.sin(a) * r;
    if (p.holdRelease || now >= ball.heldUntil || p.awayUntil > now) {
      const fast = p.holdRelease;
      ball.held = -1; p.holding = false; p.holdRelease = false;
      ball.dx = -Math.cos(a); ball.dy = -Math.sin(a);
      ball.mul = fast ? BALL.SMASH : 1; ball.smash = fast;
      if (p.bombNext) { ball.bomb = true; p.bombNext = false; }
      if (fast) { p.stats.smash++; S.events.push({ e: 'smash', s: p.seat, c: false }); }
    }
    return true;
  }
  const speed = BALL.SPEED * ball.mul * speedMul;
  ball.x += ball.dx * speed * dt; ball.y += ball.dy * speed * dt;
  let r = Math.hypot(ball.x, ball.y) || 0.001, ux = ball.x / r, uy = ball.y / r;
  let vr = ball.dx * ux + ball.dy * uy;

  // 부장님
  if (r < BOSS_R + BR) {
    const vt = -ball.dx * uy + ball.dy * ux;
    vr = Math.abs(vr);
    ball.dx = vr * ux - vt * uy; ball.dy = vr * uy + vt * ux;
    ball.x = ux * (BOSS_R + BR); ball.y = uy * (BOSS_R + BR);
    if (ball.owner < 0 || now - S.bossHitAt <= BLOCKS.BOSS_CD) S.events.push({ e: 'tick' });
    else {
      S.bossHitAt = now;
      if (S.bossHp > 0) {
        S.bossHp--;
        if (S.bossHp === 0) {
          const o = S.players[ball.owner];
          if (o) { o.score += SCORE.BOSS; if (o.alive) o.hp = Math.min(S.cfg.hp, o.hp + 1); }
          S.events.push({ e: 'coffee', by: ball.owner });
          startSudden(S);
        } else S.events.push({ e: 'bosshit', hp: S.bossHp });
      } else S.events.push({ e: 'tick' });
    }
    if (ball.smash) { ball.smash = false; ball.mul = 1; }
    return true;
  }

  // 블록
  if (r < RINGS[2][1] + BR + 2) {
    const th = Math.atan2(ball.y, ball.x) - S.rot;
    for (const b of S.blocks) {
      if (b.dead || r <= b.r0 + 2 - BR || r >= b.r1 - 2 + BR) continue;
      const d = adiff(th, b.a0 + b.w / 2), pad = BR / r, hw = b.w / 2 - 3 / r;
      if (Math.abs(d) >= hw + pad) continue;
      const oOut = b.r1 - 2 + BR - r, oIn = r - (b.r0 + 2 - BR), oAng = (hw + pad - Math.abs(d)) * r;
      let vt = -ball.dx * uy + ball.dy * ux;
      if (Math.min(oOut, oIn) < oAng) {
        if (oOut < oIn) { vr = Math.abs(vr); r += oOut; } else { vr = -Math.abs(vr); r -= oIn; }
        ball.x = ux * r; ball.y = uy * r;
      } else {
        const sgn = d > 0 ? 1 : -1;
        vt = sgn * Math.abs(vt);
        ball.x += -uy * sgn * oAng; ball.y += ux * sgn * oAng;
      }
      ball.dx = vr * ux - vt * uy; ball.dy = vr * uy + vt * ux;
      hitBlock(S, ball, b);
      return true;
    }
  }

  if (vr <= 0 || r < RP - PT / 2 - BR - 6) {
    // 테두리를 따라 빙빙 도는 공 보정
    if (r > SPAWN_R && Math.abs(vr) < BALL.MIN_RADIAL) {
      const vt0 = -ball.dx * uy + ball.dy * ux, nr = -BALL.MIN_RADIAL - 0.05, nt = Math.sign(vt0 || 1) * Math.sqrt(1 - nr * nr);
      ball.dx = nr * ux - nt * uy; ball.dy = nr * uy + nt * ux;
    }
    return true;
  }

  const ang = Math.atan2(ball.y, ball.x);
  // 경계 기둥
  if (r > R - POST_R - BR - 2) {
    for (let k = 0; k < n; k++) {
      const pa = zoneCenter(k, n) + Math.PI / n, px = Math.cos(pa) * R, py = Math.sin(pa) * R;
      const dx = ball.x - px, dy = ball.y - py, dist = Math.hypot(dx, dy);
      if (dist < POST_R + BR && dist > 0) {
        const nx = dx / dist, ny = dy / dist, dot = ball.dx * nx + ball.dy * ny;
        if (dot < 0) { ball.dx -= 2 * dot * nx; ball.dy -= 2 * dot * ny; }
        ball.x = px + nx * (POST_R + BR); ball.y = py + ny * (POST_R + BR);
        // 기둥에 맞고도 바깥으로 향하면 안쪽으로 돌려보낸다
        const r2 = Math.hypot(ball.x, ball.y), vr2 = (ball.dx * ball.x + ball.dy * ball.y) / r2;
        if (vr2 > 0) { ball.dx -= 2 * vr2 * (ball.x / r2); ball.dy -= 2 * vr2 * (ball.y / r2); }
        S.events.push({ e: 'tick' });
        return true;
      }
    }
  }
  const k = zoneOf(ang, n), p = S.players[k];
  // 패들
  if (r + BR >= RP - PT / 2 && r - BR <= RP + PT / 2 && p.alive && p.awayUntil <= now) {
    const d = adiff(ang, p.zc + p.off);
    if (Math.abs(d) <= padHalf(p, n, now) + BR / r) { paddleHit(S, p, ball, d, ux, uy); return true; }
  }
  // 테두리
  if (r + BR >= R) {
    let bounce = !p.alive || p.vacUntil > now || p.invUntil > now;
    if (!bounce && p.shieldUntil > now) { bounce = true; p.shieldUntil = 0; S.events.push({ e: 'shield', s: k }); }
    if (bounce) {
      const vt = -ball.dx * uy + ball.dy * ux;
      vr = -Math.abs(vr);
      ball.dx = vr * ux - vt * uy; ball.dy = vr * uy + vt * ux;
      ball.x = ux * (R - BR); ball.y = uy * (R - BR);
      if (ball.smash) { ball.smash = false; ball.mul = 1; }
      S.events.push({ e: 'tick' });
      return true;
    }
    concede(S, p, ball);
    return false;
  }
  return true;
}

function stepCaps(S, dt) {
  const now = S.t, n = S.n;
  S.caps = S.caps.filter((c) => {
    const r0 = Math.hypot(c.x, c.y) || 1, ux = c.x / r0, uy = c.y / r0;
    if (c.pushedUntil > now) { /* 밀려나는 중 */ }
    else {
      // 다시 바깥쪽으로 천천히, 살짝 휘어지며
      c.vx += (ux * DROP.SPEED - uy * DROP.SPEED * DROP.SWIRL - c.vx) * Math.min(1, dt * 2.5);
      c.vy += (uy * DROP.SPEED + ux * DROP.SPEED * DROP.SWIRL - c.vy) * Math.min(1, dt * 2.5);
    }
    c.x += c.vx * dt; c.y += c.vy * dt;
    let r = Math.hypot(c.x, c.y);
    if (r < RINGS[2][1] + 14 && c.pushedUntil > now) { // 서류 탑 안으로는 못 들어간다
      const vr = (c.vx * c.x + c.vy * c.y) / r;
      if (vr < 0) { c.vx -= 2 * vr * (c.x / r); c.vy -= 2 * vr * (c.y / r); }
    }
    for (const b of S.balls) {
      if (b.held >= 0) continue;
      if (Math.hypot(b.x - c.x, b.y - c.y) < BR + 13) { c.vx = b.dx * DROP.PUSH; c.vy = b.dy * DROP.PUSH; c.pushedUntil = now + 1.3; c.by = b.owner; }
    }
    if (r >= RP - 14) {
      const ang = Math.atan2(c.y, c.x), p = S.players[zoneOf(ang, n)];
      if (r <= RP + 12 && p.alive && p.awayUntil <= now && Math.abs(adiff(ang, p.zc + p.off)) <= padHalf(p, n, now) + 12 / r) { applyCapsule(S, p, c); return false; }
      if (r > R + 6) return false;
    }
    return true;
  });
}

function stepBullets(S, dt) {
  const now = S.t, n = S.n;
  S.bullets = S.bullets.filter((b) => {
    b.x += b.vx * dt; b.y += b.vy * dt;
    const r = Math.hypot(b.x, b.y);
    if (r >= RP - 10) {
      const ang = Math.atan2(b.y, b.x), p = S.players[zoneOf(ang, n)];
      if (p.alive && p.awayUntil <= now && p.vacUntil <= now && Math.abs(adiff(ang, p.zc + p.off)) <= padHalf(p, n, now) + 8 / r) {
        p.awayUntil = now + BLOCKS.BULLET_AWAY;
        S.events.push({ e: 'called', s: p.seat });
        return false;
      }
      if (r > R) return false;
    }
    return true;
  });
}

function stepBlocks(S, dt) {
  S.rot = norm(S.rot + BLOCKS.ROT_SPEED * dt);
  for (const b of S.blocks) {
    if (b.dead) {
      // 깨진 서류는 얼마 뒤 다시 쌓인다 (긴급 회의 전까지)
      if (!S.sudden && S.t - b.deadAt >= BLOCKS.RESPAWN) {
        const c = b.a0 + b.w / 2;
        let free = true;
        for (const q of S.balls) { const r = Math.hypot(q.x, q.y); if (r > b.r0 - 16 && r < b.r1 + 16 && Math.abs(adiff(Math.atan2(q.y, q.x) - S.rot, c)) < b.w / 2 + 16 / r) { free = false; break; } }
        if (free) for (const o of S.blocks) if (o !== b && !o.dead && o.ring === b.ring && Math.abs(adiff(o.a0 + o.w / 2, c)) < (b.w + o.w) / 2 - 0.001) { free = false; break; }
        if (free) { b.dead = false; b.hp = BLOCKS.HP[b.type]; S.events.push({ e: 'regen', id: b.id }); } else b.deadAt += 1;
      }
      continue;
    }
    if (b.type === 'm') {
      const na = b.a0 + b.dir * BLOCKS.MOVE_SPEED * dt;
      let blocked = false;
      for (const o of S.blocks) {
        if (o === b || o.dead || o.ring !== b.ring) continue;
        if (Math.abs(adiff(na + b.w / 2, o.a0 + o.w / 2)) < (b.w + o.w) / 2) { blocked = true; break; }
      }
      if (blocked) b.dir *= -1; else b.a0 = norm(na);
    } else if (b.type === 'a') {
      b.cd -= dt;
      if (b.cd <= 0) {
        b.cd = BLOCKS.ATTACK_EVERY;
        let target = b.revenge >= 0 && S.players[b.revenge] && S.players[b.revenge].alive ? b.revenge : pickTarget(S);
        b.revenge = -1;
        const a = b.a0 + b.w / 2 + S.rot, rm = (b.r0 + b.r1) / 2;
        if (target >= 0) fireBullet(S, Math.cos(a) * rm, Math.sin(a) * rm, target);
      }
    }
  }
  if (S.snq.length && S.snq[0].at <= S.t) {
    const q = S.snq.shift();
    const shooters = S.blocks.filter((b) => !b.dead && b.type === 'a');
    if (shooters.length) {
      const b = shooters[Math.floor(S.rnd() * shooters.length)], a = b.a0 + b.w / 2 + S.rot, rm = (b.r0 + b.r1) / 2;
      fireBullet(S, Math.cos(a) * rm, Math.sin(a) * rm, q.target);
    } else {
      const p = S.players[q.target], a = p.zc;
      fireBullet(S, Math.cos(a) * (BOSS_R + 4), Math.sin(a) * (BOSS_R + 4), q.target);
    }
  }
}

export function speedMulOf(S) { return (S.sudden ? 1 + BALL.SUDDEN_GROW * (S.t - S.suddenAt) : 1) * (S.fastUntil > S.t ? DECREE.FAST : 1); }

export function computeRanking(S) {
  const alive = aliveList(S).sort((a, b) => b.hp - a.hp || b.score - a.score).map((p) => p.seat);
  return alive.concat(S.order.slice().reverse());
}

// 한 걸음 (dt 초). 서버가 고정 간격으로 부른다.
export function step(S, dt) {
  if (S.over) return;
  S.t += dt;
  const now = S.t;
  if (!S.sudden && now >= TIME.SUDDEN) startSudden(S);
  if (S.sudden && now >= S.nextAdd) { S.nextAdd = now + BALL.SUDDEN_ADD_EVERY; S.bonus++; S.heavyNext++; }
  // 부장님 지시: 정해진 시각마다 모두에게 떨어지는 날벼락
  if (S.decrees.length && now >= S.decrees[0]) {
    S.decrees.shift();
    const kinds = ['reverse', 'fast', 'tiny', 'dark'], k = kinds[Math.floor(S.rnd() * kinds.length)], until = now + DECREE.DUR;
    if (k === 'reverse') for (const p of S.players) if (p.alive) p.reverseUntil = until;
    if (k === 'tiny') for (const p of S.players) if (p.alive) { p.sizeMul = DECREE.TINY; p.sizeUntil = until; }
    if (k === 'fast') S.fastUntil = until;
    if (k === 'dark') S.darkUntil = until;
    S.events.push({ e: 'decree', k });
  }
  const speedMul = speedMulOf(S);
  for (const p of S.players) if (p.alive) stepPaddle(p, S.n, dt, now);
  stepBlocks(S, dt);
  S.balls = S.balls.filter((b) => stepBall(S, b, dt, speedMul));
  stepCaps(S, dt);
  stepBullets(S, dt);

  // 공 보충
  const normal = S.balls.filter((b) => !b.extra).length + S.pending.length;
  if (normal < ballTarget(S)) { S.pending.push({ at: now + BALL.RESPAWN, avoid: S.lastVictim }); S.lastVictim = -1; }
  if (S.pending.length && S.pending[0].at <= now) { const q = S.pending.shift(); if (S.balls.length < S.cfg.maxBalls) { const heavy = S.heavyNext > 0; if (heavy) S.heavyNext--; spawnBall(S, q.avoid, false, -1, heavy); } }

  const alive = aliveList(S).length;
  if (alive <= 1) { S.over = true; S.reason = 'last'; }
  else if (now >= TIME.ROUND) { S.over = true; S.reason = 'bell'; }
  if (S.over) { S.ranking = computeRanking(S); S.events.push({ e: 'over', r: S.reason }); }
}

// ---------- 화면으로 보낼 상태 ----------
const r1 = (v) => Math.round(v * 10) / 10;
const left = (until, now) => (until > now ? Math.ceil(until - now) : 0);

export function blockLayout(S) { return S.blocks.map((b) => [b.ring, b.r0, b.r1, Math.round(b.a0 * 1000) / 1000, Math.round(b.w * 1000) / 1000, b.type]); }

export function snapshot(S) {
  const now = S.t;
  const speedMul = speedMulOf(S);
  return {
    dk: left(S.darkUntil, now), fa: S.fastUntil > now ? 1 : 0,
    t: Math.round(now * 100) / 100, sd: S.sudden ? 1 : 0, rot: Math.round(S.rot * 1000) / 1000, bh: S.bossHp,
    p: S.players.map((p) => ({
      o: Math.round(p.off * 1000) / 1000, h: p.hp, a: p.alive ? 1 : 0, sc: p.score, sm: sizeMul(p, now),
      cd: p.smashCd > now ? r1(p.smashCd - now) : 0, g: p.ghostCd > now ? r1(p.ghostCd - now) : 0, aw: p.awayUntil > now ? 1 : 0, iv: p.invUntil > now ? 1 : 0,
      fx: { accel: left(p.accelUntil, now), size: left(p.sizeUntil, now), shield: left(p.shieldUntil, now), vacation: left(p.vacUntil, now), reverse: left(p.reverseUntil, now), fog: left(p.fogUntil, now), monday: left(p.mondayUntil, now), magnet: p.magnet || p.holding ? 1 : 0, shred: p.bombNext ? 1 : 0 },
    })),
    b: S.balls.map((b) => { const sp = b.held >= 0 ? 0 : BALL.SPEED * b.mul * speedMul; return [b.id, r1(b.x), r1(b.y), r1(b.dx * sp), r1(b.dy * sp), b.owner, (b.smash ? 1 : 0) | (b.bomb ? 2 : 0) | (b.held >= 0 ? 4 : 0) | (b.dmg > 1 ? 8 : 0)]; }),
    k: S.blocks.map((b) => (b.dead ? 0 : b.hp === Infinity ? 9 : b.hp)).join(''),
    mv: S.blocks.filter((b) => b.type === 'm' && !b.dead).map((b) => [b.id, Math.round(b.a0 * 1000) / 1000]),
    c: S.caps.map((c) => [c.id, r1(c.x), r1(c.y), r1(c.vx), r1(c.vy), c.kind, c.trap ? 1 : 0]),
    u: S.bullets.map((b) => [b.id, r1(b.x), r1(b.y), r1(b.vx), r1(b.vy)]),
  };
}
