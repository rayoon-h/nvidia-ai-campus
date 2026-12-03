// 원탁(아레나) 그리기. 판정은 하지 않고, 서버가 보내 준 상태를 그리기만 한다.
import { ARENA, BY_PLAYERS, COLORS as C, TAU } from '../shared/config.js';
import { zoneCenter, zoneOf } from '../shared/sim.js';

const { R, PADDLE_R: RP, BALL_R: BR } = ARENA;
const D2R = Math.PI / 180;
export const FONT_BIG = "'Noto Sans KR','Apple SD Gothic Neo','Malgun Gothic',system-ui,sans-serif"; // 제목용도 본문과 같은 글꼴(굵기만 다르게)
export const FONT = "'Noto Sans KR','Apple SD Gothic Neo','Malgun Gothic',system-ui,sans-serif";

function star(ctx, x, y, r, fill, stroke = C.dk) {
  const q = r * 0.34;
  ctx.beginPath();
  ctx.moveTo(x, y - r); ctx.lineTo(x + q, y - q); ctx.lineTo(x + r, y); ctx.lineTo(x + q, y + q);
  ctx.lineTo(x, y + r); ctx.lineTo(x - q, y + q); ctx.lineTo(x - r, y); ctx.lineTo(x - q, y - q); ctx.closePath();
  ctx.fillStyle = fill; ctx.fill();
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.stroke(); }
}

function rrect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}

// 부장님. mood: calm | smug | hit | angry
export function drawBoss(ctx, x, y, s = 1, mood = 'calm', tie = C.red, wobble = 0) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s * (1 + wobble * 0.06), s * (1 - wobble * 0.06));
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.beginPath(); ctx.arc(0, 0, 48, 0, TAU); ctx.fillStyle = '#3A3D52'; ctx.fill(); ctx.strokeStyle = C.dk; ctx.lineWidth = 3; ctx.stroke();
  ctx.beginPath(); ctx.arc(0, 0, 40, 0, TAU); ctx.fillStyle = mood === 'angry' ? '#FF8E7A' : '#FFD9A8'; ctx.fill(); ctx.stroke();
  ctx.strokeStyle = C.dk; ctx.lineWidth = 8; ctx.beginPath(); ctx.moveTo(-35, -18); ctx.quadraticCurveTo(-8, -52, 36, -20); ctx.stroke();
  ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(-30, -10); ctx.quadraticCurveTo(-6, -38, 30, -20); ctx.stroke();
  ctx.lineWidth = 3; ctx.fillStyle = '#FFFFFF';
  rrect(ctx, -26, -7, 21, 16, 5); ctx.fill(); ctx.stroke(); rrect(ctx, 5, -7, 21, 16, 5); ctx.fill(); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(-5, 0); ctx.lineTo(5, 0); ctx.stroke();
  ctx.fillStyle = C.dk;
  if (mood === 'hit') { ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-19, -3); ctx.lineTo(-11, 5); ctx.moveTo(-11, -3); ctx.lineTo(-19, 5); ctx.moveTo(11, -3); ctx.lineTo(19, 5); ctx.moveTo(19, -3); ctx.lineTo(11, 5); ctx.stroke(); }
  else { ctx.beginPath(); ctx.arc(-15, 1, 3, 0, TAU); ctx.arc(15, 1, 3, 0, TAU); ctx.fill(); }
  ctx.lineWidth = 3.5;
  if (mood === 'angry') {
    ctx.lineWidth = 4.5; ctx.beginPath(); ctx.moveTo(-28, -17); ctx.lineTo(-6, -11); ctx.moveTo(28, -17); ctx.lineTo(6, -11); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(-10, 26); ctx.quadraticCurveTo(0, 14, 10, 26); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = C.red; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(-44, -44); ctx.quadraticCurveTo(-49, -51, -44, -57); ctx.moveTo(44, -44); ctx.quadraticCurveTo(49, -51, 44, -57); ctx.stroke();
  } else if (mood === 'smug') { ctx.beginPath(); ctx.moveTo(-8, 20); ctx.quadraticCurveTo(3, 28, 13, 17); ctx.stroke(); }
  else if (mood === 'hit') { ctx.beginPath(); ctx.arc(0, 22, 5, 0, TAU); ctx.fill(); }
  else { ctx.beginPath(); ctx.moveTo(-8, 21); ctx.lineTo(8, 21); ctx.stroke(); }
  ctx.strokeStyle = C.dk; ctx.lineWidth = 2.5; ctx.fillStyle = tie;
  ctx.beginPath(); ctx.moveTo(-7, 39); ctx.lineTo(0, 34); ctx.lineTo(7, 39); ctx.lineTo(4, 55); ctx.lineTo(0, 61); ctx.lineTo(-4, 55); ctx.closePath(); ctx.fill(); ctx.stroke();
  ctx.restore();
}

export function drawWorker(ctx, x, y, s, color, sleep = false, ace = false) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  rrect(ctx, -29, -15, 58, 30, 13); ctx.fillStyle = color; ctx.fill(); ctx.strokeStyle = C.dk; ctx.lineWidth = 3; ctx.stroke();
  ctx.fillStyle = C.dk;
  if (sleep) { ctx.lineWidth = 2.8; ctx.beginPath(); ctx.moveTo(-13, -2); ctx.lineTo(-7, 1); ctx.moveTo(13, -2); ctx.lineTo(7, 1); ctx.moveTo(-4, 8); ctx.lineTo(4, 8); ctx.stroke(); }
  else { ctx.beginPath(); ctx.arc(-8, -2, 3.2, 0, TAU); ctx.arc(8, -2, 3.2, 0, TAU); ctx.fill(); ctx.lineWidth = 2.4; ctx.beginPath(); ctx.moveTo(-5, 6); ctx.quadraticCurveTo(0, 10, 5, 6); ctx.stroke(); }
  ctx.lineWidth = 2.5; ctx.beginPath(); ctx.moveTo(0, 15); ctx.lineTo(0, 20); ctx.stroke();
  rrect(ctx, -6, 19, 12, 10, 2); ctx.fillStyle = '#FFFFFF'; ctx.fill(); ctx.lineWidth = 2.2; ctx.stroke();
  if (ace) star(ctx, 0, -27, 10, C.yel);
  ctx.restore();
}

export function drawBomb(ctx, x, y, r, color, t = 0) {
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fillStyle = color; ctx.fill(); ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2.6; ctx.stroke();
  ctx.beginPath(); ctx.arc(x - r * 0.3, y - r * 0.3, r * 0.22, 0, TAU); ctx.fillStyle = 'rgba(255,255,255,.9)'; ctx.fill();
  ctx.beginPath(); ctx.moveTo(x + r * 0.6, y - r * 0.8); ctx.quadraticCurveTo(x + r * 0.9, y - r * 1.4, x + r * 1.4, y - r * 1.3); ctx.lineWidth = 2.4; ctx.lineCap = 'round'; ctx.stroke();
  star(ctx, x + r * 1.6, y - r * 1.4, r * (0.45 + 0.15 * Math.sin(t * 20)), C.yel, null);
}

// 캡슐: 초록 동그라미 + 는 먹는 것, 빨간 가시 ! 는 피하는 것
export function drawCapsule(ctx, x, y, trap, t = 0, up = 0) {
  ctx.save(); ctx.translate(x, y); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  if (trap) {
    ctx.rotate(t * 1.6);
    ctx.beginPath();
    for (let i = 0; i < 16; i++) { const r = i % 2 ? 11 : 19, a = (i * TAU) / 16; ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r); }
    ctx.closePath(); ctx.fillStyle = C.red; ctx.fill(); ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2.5; ctx.stroke();
    ctx.rotate(-t * 1.6 + up);
    ctx.strokeStyle = C.dk; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(0, -6); ctx.lineTo(0, 1); ctx.stroke(); ctx.beginPath(); ctx.arc(0, 6.5, 2.2, 0, TAU); ctx.fillStyle = C.dk; ctx.fill();
  } else {
    const pulse = 1 + 0.08 * Math.sin(t * 6);
    ctx.beginPath(); ctx.arc(0, 0, 21 * pulse, 0, TAU); ctx.fillStyle = 'rgba(61,220,151,.28)'; ctx.fill();
    ctx.beginPath(); ctx.arc(0, 0, 14, 0, TAU); ctx.fillStyle = '#3DDC97'; ctx.fill(); ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2.5; ctx.stroke();
    ctx.rotate(up); ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 4.5; ctx.beginPath(); ctx.moveTo(-7, 0); ctx.lineTo(7, 0); ctx.moveTo(0, -7); ctx.lineTo(0, 7); ctx.stroke();
  }
  ctx.restore();
}

export function drawStamp(ctx, x, y, text, size, rot, alpha = 1, scale = 1) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(rot * D2R); ctx.scale(scale, scale); ctx.globalAlpha = alpha;
  ctx.font = `700 ${size}px ${FONT_BIG}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  const w = ctx.measureText(text).width + 26, hgt = size + 16;
  rrect(ctx, -w / 2, -hgt / 2, w, hgt, 6); ctx.fillStyle = 'rgba(15,16,23,.86)'; ctx.fill(); ctx.strokeStyle = C.red; ctx.lineWidth = 4; ctx.stroke();
  ctx.fillStyle = C.red; ctx.fillText(text, 0, 2);
  ctx.restore();
}

function blockSymbol(ctx, type, hp) {
  ctx.strokeStyle = C.dk; ctx.fillStyle = C.dk; ctx.lineWidth = 2; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.beginPath();
  if (type === 'n') { ctx.globalAlpha = 0.3; ctx.moveTo(-4, -7); ctx.lineTo(-4, 7); ctx.moveTo(2, -7); ctx.lineTo(2, 7); ctx.stroke(); ctx.globalAlpha = 1; }
  else if (type === 'h' && hp >= 2) { ctx.arc(-6, 0, 2.4, 0, TAU); ctx.moveTo(0, -8); ctx.lineTo(0, 8); ctx.moveTo(5, -8); ctx.lineTo(5, 8); ctx.stroke(); }
  else if (type === 'h') { ctx.moveTo(-9, -3); ctx.lineTo(-4, 3); ctx.lineTo(0, -3); ctx.lineTo(4, 3); ctx.lineTo(9, -2); ctx.stroke(); }
  else if (type === 'u') { ctx.moveTo(-6, -9); ctx.lineTo(-6, 9); ctx.stroke(); ctx.beginPath(); ctx.arc(2, -4, 1.6, 0, TAU); ctx.arc(2, 4, 1.6, 0, TAU); ctx.fill(); }
  else if (type === 'm') { ctx.moveTo(-3, -6); ctx.lineTo(0, -10); ctx.lineTo(3, -6); ctx.moveTo(-3, 6); ctx.lineTo(0, 10); ctx.lineTo(3, 6); ctx.moveTo(0, -9); ctx.lineTo(0, 9); ctx.stroke(); }
  else if (type === 'a') { ctx.fillStyle = '#FFFFFF'; rrect(ctx, -7, -7, 14, 12, 3); ctx.fill(); ctx.stroke(); if (hp < 2) { ctx.beginPath(); ctx.moveTo(-4, -3); ctx.lineTo(4, 1); ctx.stroke(); } }
}

/*
 view = { n, me, snap, layout, roster, time(초, 화면용), ext(마지막 상태 이후 지난 초), myOff, ace, flags,
          bossMood, bossTie, bossWobble, fx: { particles, stamps, floats, shake }, hideLabels }
*/
export function drawArena(ctx, cx, cy, view) {
  const { n, snap, layout } = view;
  const cfg = BY_PLAYERS[n], half = Math.PI / n, PCOL = view.colors || C.players;
  const vrot = view.me >= 0 ? -(view.me * TAU) / n : 0;
  const angry = snap && snap.sd;
  const sh = view.fx ? view.fx.shake : 0;
  ctx.save();
  ctx.translate(cx + (sh ? (Math.random() - 0.5) * sh : 0), cy + (sh ? (Math.random() - 0.5) * sh : 0));

  // 테이블
  ctx.beginPath(); ctx.arc(0, 0, R + 20, 0, TAU); ctx.fillStyle = C.edge; ctx.fill();
  ctx.strokeStyle = angry ? C.red : C.line; ctx.lineWidth = angry ? 5 + 2 * Math.sin(view.time * 8) : 3; ctx.stroke();
  ctx.beginPath(); ctx.arc(0, 0, R, 0, TAU); ctx.fillStyle = angry ? C.tableAngry : C.table; ctx.fill();
  ctx.setLineDash([2, 10]); ctx.lineCap = 'round'; ctx.strokeStyle = C.line; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(0, 0, 186, 0, TAU); ctx.stroke();
  ctx.setLineDash([3, 7]);
  for (let k = 0; k < n; k++) { const a = zoneCenter(k, n) + half + vrot; ctx.beginPath(); ctx.moveTo(Math.cos(a) * 196, Math.sin(a) * 196); ctx.lineTo(Math.cos(a) * R, Math.sin(a) * R); ctx.stroke(); }
  ctx.setLineDash([]);

  ctx.save(); ctx.rotate(vrot);
  const P = snap ? snap.p : null;
  // 자리 테두리, 멘탈 불, 패들
  for (let k = 0; k < n; k++) {
    const c = zoneCenter(k, n), col = PCOL[k], a0 = c - half + 0.045, a1 = c + half - 0.045;
    const p = P ? P[k] : { o: 0, h: cfg.hp, a: 1, sm: 1, fx: {} };
    if (!p.a) {
      ctx.lineCap = 'butt'; ctx.strokeStyle = '#4A4E63'; ctx.lineWidth = 22; ctx.beginPath(); ctx.arc(0, 0, R - 5, a0 - 0.02, a1 + 0.02); ctx.stroke();
      ctx.setLineDash([2, 24]); ctx.strokeStyle = '#6B7088'; ctx.beginPath(); ctx.arc(0, 0, R - 5, a0 - 0.02, a1 + 0.02); ctx.stroke(); ctx.setLineDash([]);
      continue;
    }
    ctx.lineCap = 'round'; ctx.strokeStyle = col; ctx.lineWidth = 8; ctx.beginPath(); ctx.arc(0, 0, R, a0, a1); ctx.stroke();
    if (p.iv && Math.floor(view.time * 10) % 2) { ctx.strokeStyle = 'rgba(255,255,255,.7)'; ctx.lineWidth = 4; ctx.beginPath(); ctx.arc(0, 0, R - 9, a0, a1); ctx.stroke(); }
    for (let i = 0; i < cfg.hp; i++) {
      const a = a0 + ((i + 0.5) * (a1 - a0)) / cfg.hp;
      ctx.beginPath(); ctx.arc(Math.cos(a) * R, Math.sin(a) * R, 8.5, 0, TAU); ctx.fillStyle = i < p.h ? C.yel : C.line; ctx.fill(); ctx.strokeStyle = C.dk; ctx.lineWidth = 2.5; ctx.stroke();
    }
    if (k === view.me) { ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, 0, R + 13, a0, a1); ctx.stroke(); }
    if (p.fx.shield || p.fx.vacation) {
      ctx.strokeStyle = p.fx.vacation ? '#7CF0C0' : C.yel; ctx.lineWidth = 6; ctx.globalAlpha = 0.85; ctx.setLineDash(p.fx.vacation ? [] : [14, 8]); ctx.lineDashOffset = -view.time * 30;
      ctx.beginPath(); ctx.arc(0, 0, R - 13, a0, a1); ctx.stroke(); ctx.setLineDash([]); ctx.globalAlpha = 1;
    }
    const off = k === view.me && view.myOff != null ? view.myOff : p.o;
    const ln = cfg.paddleDeg * D2R * p.sm, pc = c + off;
    if (p.aw) {
      ctx.setLineDash([4, 10]); ctx.strokeStyle = col; ctx.globalAlpha = 0.5; ctx.lineWidth = 12; ctx.beginPath(); ctx.arc(0, 0, RP, pc - ln / 2, pc + ln / 2); ctx.stroke(); ctx.setLineDash([]); ctx.globalAlpha = 1;
    } else {
      const pad = 0.03, me = k === view.me;
      ctx.strokeStyle = me ? '#FFFFFF' : C.dk; ctx.lineWidth = me ? 26 : 23; ctx.beginPath(); ctx.arc(0, 0, RP, pc - ln / 2 + pad, pc + ln / 2 - pad); ctx.stroke();
      ctx.strokeStyle = col; ctx.lineWidth = me ? 19 : 17; ctx.beginPath(); ctx.arc(0, 0, RP, pc - ln / 2 + pad, pc + ln / 2 - pad); ctx.stroke();
      ctx.fillStyle = C.dk;
      for (const o of [-0.03, 0.03]) { ctx.beginPath(); ctx.arc(Math.cos(pc + o) * RP, Math.sin(pc + o) * RP, 2.8, 0, TAU); ctx.fill(); }
      if (p.fx.reverse || p.fx.monday) { ctx.fillStyle = C.red; ctx.beginPath(); ctx.arc(Math.cos(pc) * (RP - 22), Math.sin(pc) * (RP - 22), 5 + 2 * Math.sin(view.time * 12), 0, TAU); ctx.fill(); }
      if (view.ace === k) star(ctx, Math.cos(pc) * (RP - 26), Math.sin(pc) * (RP - 26), 10, C.yel);
    }
  }
  // 경계 기둥
  for (let k = 0; k < n; k++) { const a = zoneCenter(k, n) + half; ctx.beginPath(); ctx.arc(Math.cos(a) * R, Math.sin(a) * R, 9, 0, TAU); ctx.fillStyle = C.txt; ctx.fill(); ctx.strokeStyle = C.dk; ctx.lineWidth = 3; ctx.stroke(); }

  // 블록
  if (layout) {
    const rot = snap ? snap.rot : 0, state = snap ? snap.k : null, moved = view.moved || {};
    for (let i = 0; i < layout.length; i++) {
      const hp = state ? +state[i] : 1;
      if (!hp) continue;
      const [, r0, r1, a0raw, w, type] = layout[i];
      const a0 = (moved[i] != null ? moved[i] : a0raw) + rot, rm = (r0 + r1) / 2, g = 4.5 / rm;
      ctx.beginPath(); ctx.arc(0, 0, r1 - 4, a0 + g, a0 + w - g); ctx.arc(0, 0, r0 + 4, a0 + w - g, a0 + g, true); ctx.closePath();
      const flash = view.flash && view.flash[i] > view.time;
      ctx.fillStyle = flash ? '#FFFFFF' : C.block[type]; ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = 5; ctx.lineJoin = 'round'; ctx.fill(); ctx.stroke();
      const am = a0 + w / 2;
      ctx.save(); ctx.translate(Math.cos(am) * rm, Math.sin(am) * rm); ctx.rotate(am); blockSymbol(ctx, type, hp); ctx.restore();
    }
  }

  // 캡슐
  const ext = Math.min(0.12, view.ext || 0);
  if (snap) {
    for (const c of snap.c) {
      const x = c[1] + c[3] * ext, y = c[2] + c[4] * ext, a = Math.atan2(y, x);
      drawCapsule(ctx, x, y, !!c[6], view.time, -vrot);
    }
    for (const b of snap.u) {
      const x = b[1] + b[3] * ext, y = b[2] + b[4] * ext, sp = Math.hypot(b[3], b[4]) || 1;
      ctx.strokeStyle = 'rgba(255,225,74,.5)'; ctx.lineWidth = 6; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(x - (b[3] / sp) * 26, y - (b[4] / sp) * 26); ctx.lineTo(x, y); ctx.stroke();
      rrect(ctx, x - 10, y - 8, 20, 16, 5); ctx.fillStyle = C.yel; ctx.fill(); ctx.strokeStyle = C.dk; ctx.lineWidth = 2.2; ctx.stroke();
      ctx.lineWidth = 2.4; ctx.beginPath(); ctx.moveTo(x, y - 4); ctx.lineTo(x, y); ctx.moveTo(x, y + 3.5); ctx.lineTo(x, y + 4); ctx.stroke();
    }
    // 공(업무 폭탄)
    for (const b of snap.b) {
      const held = b[6] & 4;
      let x = b[1] + b[3] * ext, y = b[2] + b[4] * ext;
      if (held && b[5] === view.me && view.myOff != null) { const a = zoneCenter(view.me, n) + view.myOff; x = Math.cos(a) * (RP - 18); y = Math.sin(a) * (RP - 18); }
      const col = b[5] < 0 ? '#FFFFFF' : PCOL[b[5]];
      if (b[6] & 1) {
        const sp = Math.hypot(b[3], b[4]) || 1, dx = b[3] / sp, dy = b[4] / sp;
        ctx.beginPath(); ctx.moveTo(x - dy * 9, y + dx * 9); ctx.lineTo(x - dx * 96, y - dy * 96); ctx.lineTo(x + dy * 9, y - dx * 9); ctx.closePath();
        ctx.fillStyle = col; ctx.globalAlpha = 0.7; ctx.fill(); ctx.globalAlpha = 1;
      }
      if (b[6] & 2) { ctx.beginPath(); ctx.arc(x, y, BR + 6 + 2 * Math.sin(view.time * 14), 0, TAU); ctx.strokeStyle = C.red; ctx.lineWidth = 3; ctx.stroke(); }
      if (b[6] & 8) { ctx.beginPath(); ctx.arc(x, y, BR + 9 + 2 * Math.sin(view.time * 10), 0, TAU); ctx.fillStyle = 'rgba(255,77,94,.35)'; ctx.fill(); ctx.strokeStyle = C.red; ctx.lineWidth = 3; ctx.stroke(); }
      drawBomb(ctx, x, y, BR + (b[6] & 8 ? 5 : 1), col, view.time + b[0]);
    }
  }
  // 입자
  if (view.fx) for (const q of view.fx.particles) { ctx.globalAlpha = Math.max(0, q.life / q.max); ctx.fillStyle = q.color; ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(q.rot); ctx.fillRect(-q.size / 2, -q.size * 0.65, q.size, q.size * 1.3); ctx.restore(); }
  ctx.globalAlpha = 1;
  ctx.restore(); // 화면 회전 끝

  // 정전(부장 지시): 내 패들 주변만 보인다
  if (snap && snap.dk) {
    ctx.beginPath(); ctx.arc(0, 0, R + 1, 0, TAU);
    if (view.me >= 0 && view.myOff != null) { const a = Math.PI / 2 + view.myOff; ctx.moveTo(Math.cos(a) * RP + 120, Math.sin(a) * RP); ctx.arc(Math.cos(a) * RP, Math.sin(a) * RP, 120, 0, TAU, true); }
    ctx.fillStyle = view.me >= 0 ? 'rgba(6,6,12,.95)' : 'rgba(6,6,12,.6)'; ctx.fill('evenodd');
  }
  // 내 자리로 오는 캡슐에는 "먹어!" / "피해!" 를 붙인다. 묵직한 폭탄에는 x2
  if (snap) {
    const cs0 = Math.cos(vrot), sn0 = Math.sin(vrot);
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
    const label = (x, y, text, color, size) => { const X = x * cs0 - y * sn0, Y = x * sn0 + y * cs0; ctx.font = `700 ${size}px ${FONT}`; ctx.lineWidth = 4; ctx.strokeStyle = C.dk; ctx.strokeText(text, X, Y - 26); ctx.fillStyle = color; ctx.fillText(text, X, Y - 26); };
    if (view.me >= 0) for (const c of snap.c) { if (zoneOf(Math.atan2(c[2], c[1]), n) === view.me && Math.hypot(c[1], c[2]) > 110) label(c[1] + c[3] * ext, c[2] + c[4] * ext, c[6] ? '피해!' : '먹어!', c[6] ? C.red : '#7CF0C0', 15); }
    for (const b of snap.b) if (b[6] & 8) label(b[1] + b[3] * ext, b[2] + b[4] * ext, '멘탈 -2', C.red, 14);
  }
  if (view.showMe && view.me >= 0) {
    const bob = Math.sin(view.time * 7) * 5;
    ctx.font = `700 24px ${FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
    ctx.lineWidth = 6; ctx.strokeStyle = C.dk; ctx.strokeText('▼ 여기가 내 자리', 0, RP - 62 + bob); ctx.fillStyle = C.yel; ctx.fillText('▼ 여기가 내 자리', 0, RP - 62 + bob);
  }

  // 부장님 (항상 똑바로)
  drawBoss(ctx, 0, 0, 0.92, view.bossMood || (angry ? 'angry' : 'calm'), view.bossTie || C.red, view.bossWobble || 0);
  if (snap && snap.bh > 0 && snap.bh < 5) { ctx.fillStyle = C.yel; for (let i = 0; i < snap.bh; i++) { ctx.beginPath(); ctx.arc(-16 + i * 8 + (5 - snap.bh) * 4 - 0, -52, 3, 0, TAU); ctx.fill(); } }

  // 이름표
  if (!view.hideLabels && view.roster) {
    ctx.font = `700 13px ${FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (let k = 0; k < n; k++) {
      const a = zoneCenter(k, n) + vrot, alive = !P || P[k].a;
      let nm = view.roster[k].name;
      const cs = Math.cos(a), side = cs < -0.35 ? 'right' : cs > 0.35 ? 'left' : 'center';
      // 옆쪽 자리는 정보 패널과 겹치지 않게 이름만 쓴다
      if (side === 'center') { if (k === view.me) nm = '나 · ' + nm; else if (view.me >= 0 && k === (view.me + n / 2) % n) nm = '동기 · ' + nm; }
      ctx.fillStyle = alive ? C.txt : C.sub;
      ctx.textAlign = side;
      ctx.fillText(nm, cs * (R + (side === 'center' ? 36 : 28)), Math.sin(a) * (R + 36) + 1);
    }
  }
  // 도장, 떠오르는 글자 (화면 회전을 직접 적용해 글자는 똑바로)
  if (view.fx) {
    const cs = Math.cos(vrot), sn = Math.sin(vrot);
    for (const s of view.fx.stamps) {
      const x = s.x * cs - s.y * sn, y = s.x * sn + s.y * cs, age = s.max - s.life;
      drawStamp(ctx, x, y, s.text, s.size, s.rot, Math.min(1, s.life * 2), age < 0.15 ? 2.2 - age * 8 : 1);
    }
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (const f of view.fx.floats) {
      const x = f.x * cs - f.y * sn, y = f.x * sn + f.y * cs - (f.max - f.life) * 26;
      ctx.globalAlpha = Math.min(1, f.life * 2); ctx.font = `700 ${f.size}px ${FONT_BIG}`;
      ctx.lineWidth = 5; ctx.strokeStyle = C.dk; ctx.lineJoin = 'round'; ctx.strokeText(f.text, x, y); ctx.fillStyle = f.color; ctx.fillText(f.text, x, y);
    }
    ctx.globalAlpha = 1;
  }
  ctx.restore();
}
