// MAESTRO RUSH 웹 버전 — 화면·소리·입력 (maestro_rush.py의 OrchestraApp/OrchestraAudio를 옮김)
import { ScoreGame, SECTIONS, SECTION_COLORS, COLORS, HARMONY, clamp, seeded, gestureFromJoints } from './game.js';
import { PoseCamera } from './pose.js';

const W = 1280, H = 720;
const { IVORY, MUTED, GOLD, ROSE, AZURE, MINT } = COLORS;
const SECTION_KEYS = { STRINGS: 'A', BRASS: 'D', TUTTI: 'W', SILENCE: 'S' };
const SECTION_HINTS = { STRINGS: 'LEFT HAND UP', BRASS: 'RIGHT HAND UP', TUTTI: 'BOTH HANDS UP', SILENCE: 'BOTH HANDS DOWN' };
const KEY_TO_SECTION = { a: 'STRINGS', d: 'BRASS', w: 'TUTTI', s: 'SILENCE' };
const FONT = '"DejaVu Sans", Verdana, "Segoe UI", system-ui, sans-serif';

const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');
const rgb = (c, a = 1) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

/* ---------- 그리기 도우미 (pygame 함수와 같은 모양) ---------- */
function txt(s, x, y, size = 18, color = IVORY, bold = false, align = 'left', g = ctx) {
  g.font = `${bold ? '700 ' : ''}${size}px ${FONT}`;
  g.textBaseline = 'top';
  g.textAlign = align === 'center' ? 'center' : align;
  g.fillStyle = rgb(color);
  g.fillText(String(s), x, y);
}
function rect(x, y, w, h, color, radius = 12, width = 0, alpha = 1, g = ctx) {
  g.beginPath();
  g.roundRect(x, y, w, h, radius);
  if (width) { g.lineWidth = width; g.strokeStyle = rgb(color, alpha); g.stroke(); }
  else { g.fillStyle = rgb(color, alpha); g.fill(); }
}
const alphaRect = (x, y, w, h, color, alpha = 180, radius = 12) => rect(x, y, w, h, color, radius, 0, alpha / 255);
function line(x1, y1, x2, y2, color, width = 1, g = ctx) {
  g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2);
  g.lineWidth = width; g.strokeStyle = rgb(color); g.lineCap = 'round'; g.stroke();
}
function circle(x, y, r, color, width = 0, alpha = 1, g = ctx) {
  g.beginPath(); g.arc(x, y, Math.max(0.5, r), 0, Math.PI * 2);
  if (width) { g.lineWidth = width; g.strokeStyle = rgb(color, alpha); g.stroke(); }
  else { g.fillStyle = rgb(color, alpha); g.fill(); }
}
function ellipse(x, y, w, h, color, width = 0, g = ctx) {
  g.beginPath(); g.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, 0, 0, Math.PI * 2);
  if (width) { g.lineWidth = width; g.strokeStyle = rgb(color); g.stroke(); }
  else { g.fillStyle = rgb(color); g.fill(); }
}
// pygame.draw.arc는 반시계(위쪽이 +) 각도라서 캔버스에선 부호를 뒤집습니다.
function arc(x, y, w, h, start, stop, color, width, g = ctx) {
  g.beginPath(); g.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, 0, -stop, -start);
  g.lineWidth = width; g.strokeStyle = rgb(color); g.stroke();
}
function poly(points, color, g = ctx) {
  g.beginPath(); points.forEach(([px, py], i) => (i ? g.lineTo(px, py) : g.moveTo(px, py)));
  g.closePath(); g.fillStyle = rgb(color); g.fill();
}

/* ---------- 소리 (OrchestraAudio: 직접 합성한 음, 외부 음원 없음) ---------- */
class OrchestraAudio {
  constructor() { this.ac = null; this.cache = new Map(); this.active = new Set(); this.silenceUntilBeat = -1; }
  unlock() {
    if (!this.ac) {
      try { this.ac = new (window.AudioContext || window.webkitAudioContext)(); } catch { return; }
    }
    if (this.ac.state === 'suspended') this.ac.resume();
  }
  tone(midi, voice) {
    if (!this.ac) return null;
    const key = `${midi}|${voice}`;
    if (this.cache.has(key)) return this.cache.get(key);
    const sr = 22050;
    const duration = { strings: 0.8, brass: 0.54, flute: 0.83, bass: 0.34, click: 0.11, hush: 0.42, pad: 1.28 }[voice];
    const n = Math.floor(sr * duration);
    const buf = this.ac.createBuffer(1, n, sr);
    const out = buf.getChannelData(0);
    const f = 440 * 2 ** ((midi - 69) / 12);
    const [attack, release] = { strings: [0.065, 0.24], brass: [0.042, 0.18], flute: [0.08, 0.27], pad: [0.38, 0.42],
      bass: [0.007, 0.19], hush: [0.012, 0.30], click: [0.003, 0.09] }[voice];
    const gain = { strings: 0.23, brass: 0.19, flute: 0.17, pad: 0.105, bass: 0.15, click: 0.085, hush: 0.13 }[voice];
    const rnd = seeded(92);
    const gauss = () => Math.sqrt(-2 * Math.log(rnd() || 1e-9)) * Math.cos(2 * Math.PI * rnd());
    const S = Math.sin;
    for (let i = 0; i < n; i++) {
      const t = i / sr, ph = 2 * Math.PI * f * t;
      let w;
      if (voice === 'strings') { const p = ph + 0.08 * S(2 * Math.PI * 5.2 * t); w = 0.55 * S(p) + 0.27 * S(2 * p) + 0.14 * S(3 * p); }
      else if (voice === 'brass') w = 0.51 * S(ph) + 0.31 * S(2 * ph) + 0.19 * S(3 * ph) + 0.10 * S(4 * ph);
      else if (voice === 'flute') w = 0.81 * S(ph + 0.04 * S(2 * Math.PI * 4.5 * t)) + 0.12 * S(2 * ph);
      else if (voice === 'pad') w = 0.46 * S(ph) + 0.18 * S(2 * ph);
      else if (voice === 'bass') w = 0.67 * S(ph) + 0.19 * S(2 * ph);
      else if (voice === 'hush') w = 0.55 * S(ph) + 0.18 * S(ph * 1.5);
      else w = 0.36 * S(2 * Math.PI * 110 * t) + 0.48 * gauss();
      let env = Math.min(1, t / attack) * Math.min(1, (duration - t) / release);
      if (voice === 'click') env *= Math.exp(-t * 13);
      if (voice === 'bass') env *= Math.exp(-t * 3.2);
      out[i] = clamp(w * env * gain, -0.95, 0.95);
    }
    this.cache.set(key, buf);
    return buf;
  }
  play(midi, voice) {
    const buf = this.tone(midi, voice);
    if (!buf || this.ac.state !== 'running') return;
    const src = this.ac.createBufferSource();
    src.buffer = buf; src.connect(this.ac.destination); src.start();
    this.active.add(src); src.onended = () => this.active.delete(src);
  }
  beat(beat) {
    if (beat < this.silenceUntilBeat) return;
    const [root, chord] = HARMONY[Math.floor(beat / 4) % HARMONY.length];
    this.play(69, 'click');
    if (beat % 2 === 0) this.play(root - 12, 'bass');
    if (beat % 4 === 0) { this.play(root, 'pad'); this.play(root + chord[1], 'pad'); }
  }
  cue(cue) {
    const [root, chord] = HARMONY[cue.bar % HARMONY.length];
    if (cue.kind === 'SILENCE') { this.stop(); this.play(86, 'hush'); return; }
    if (cue.kind === 'STRINGS' || cue.kind === 'TUTTI') { this.play(cue.note, 'strings'); this.play(cue.note - 12, 'strings'); }
    if (cue.kind === 'BRASS' || cue.kind === 'TUTTI') { this.play(root + 12, 'brass'); this.play(root + 12 + chord[1], 'brass'); }
    if (cue.kind === 'TUTTI') { this.play(cue.note + 12, 'flute'); this.play(72, 'click'); }
  }
  stop() { for (const s of this.active) { try { s.stop(); } catch { /* 이미 끝남 */ } } this.active.clear(); }
}

/* ---------- 카메라 → 지휘 동작 ---------- */
const cam = {
  pose: new PoseCamera({ onStatus: (s) => { cam.status = s; } }),
  status: 'CAMERA OFF - press C',
  gesture: null, lastSeen: -1e9, hist: [], wrists: null,
  poll(now) {
    const r = this.pose.detect();
    if (!r) return;
    const kind = gestureFromJoints(r.joints, r.w, r.h);
    this.wrists = kind && r.joints ? [9, 10].map((k) => r.joints[k]) : null;
    this.hist = [...this.hist, kind].slice(-3);
    const stable = this.hist.length >= 2 && this.hist.at(-1) === this.hist.at(-2) ? this.hist.at(-1) : null;
    this.gesture = stable;
    if (stable != null) { this.lastSeen = now; this.status = 'POSE ACTIVE / ' + stable; }
    else this.status = 'Show both shoulders + wrists';
  },
  snapshot(now) {
    const active = this.pose.running && now - this.lastSeen < 0.7;
    return { gesture: active ? this.gesture : null, active, status: this.status };
  },
};

/* ---------- 앱 ---------- */
const game = new ScoreGame();
const audio = new OrchestraAudio();
const pressed = new Set();
let keyHeld = null, keyExpire = 0, time = 0, lastInput = null, particles = [];
let useCamera = false;

function makeBackground() {
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const g = c.getContext('2d');
  for (let y = 0; y < H; y++) { const t = y / H; line(0, y, W, y, [15 + 17 * t, 12 + 5 * t, 27 + 4 * t].map(Math.floor), 1, g); }
  rect(9, 77, 920, 631, [30, 17, 34], 21, 0, 1, g);
  for (let r = 0; r < 15; r++) arc(39 + r * 7, 120 + r * 6, 850 - r * 14, 790 - r * 5, Math.PI, 2 * Math.PI, [40 + r * 2, 22 + r, 42 + r], 2, g);
  for (let i = 0; i < 5; i++) { const xx = 50 + i * 213; line(xx, 79, xx - 24, 300, [93, 45, 51], 3, g); circle(xx, 89, 4, GOLD, 0, 1, g); }
  poly([[16, 82], [212, 83], [174, 227], [62, 185], [16, 262]], [78, 30, 44], g);
  poly([[925, 82], [725, 83], [775, 227], [878, 185], [925, 262]], [78, 30, 44], g);
  for (const x of [47, 892]) { line(x, 85, x, 680, [148, 76, 65], 9, g); line(x + 4, 91, x + 4, 678, [238, 166, 82], 2, g); }
  ellipse(44, 383, 838, 380, [65, 35, 44], 0, g);
  ellipse(52, 481, 831, 277, [100, 55, 52], 0, g);
  ellipse(48, 516, 844, 259, [42, 26, 38], 6, g);
  for (let x = 67; x < 884; x += 55) circle(x, 685, 2, [167, 109, 61], 0, 1, g);
  const rnd = seeded(144);
  for (let i = 0; i < 90; i++) {
    const x = 86 + Math.floor(rnd() * 767), y = 225 + Math.floor(rnd() * 241);
    circle(x, y, [1, 1, 2][Math.floor(rnd() * 3)], [75, 58, 66], 0, 1, g);
  }
  return c;
}
const background = makeBackground();

const musicians = [];
[308, 385, 464, 542, 625].forEach((x, i) => musicians.push([x, 295 + Math.abs(i - 2) * 8, 'PERC', 0.85]));
[290, 352, 415, 476, 538, 600].forEach((x, i) => musicians.push([x, 357 + Math.abs(i - 2.5) * 4, 'WIND', 0.94]));
[617, 674, 733, 790].forEach((x, i) => musicians.push([x, 429 + Math.floor(Math.abs(i - 1.5) * 10), 'BRASS', 1.07]));
[122, 173, 224, 275, 326, 377].forEach((x, i) => musicians.push([x, 437 + Math.abs(i - 2.5) * 7, 'STRINGS', 1.06]));
[111, 172, 233, 294, 355, 416].forEach((x, i) => musicians.push([x, 521 + Math.abs(i - 2.5) * 5, 'STRINGS', 1.16]));

function spawnBurst(kind, amount = 28) {
  const cx = { STRINGS: 262, BRASS: 698, TUTTI: 476, SILENCE: 475 }[kind];
  const cy = { STRINGS: 464, BRASS: 410, TUTTI: 345, SILENCE: 285 }[kind];
  for (let i = 0; i < amount; i++) {
    const a = Math.random() * Math.PI * 2, v = 60 + Math.random() * 190;
    particles.push([cx, cy, Math.cos(a) * v, Math.sin(a) * v, 0.3 + Math.random() * 0.8, SECTION_COLORS[kind]]);
  }
}

async function toggleCamera() {
  if (cam.pose.running) { cam.pose.stop(); useCamera = false; cam.status = 'CAMERA OFF - press C'; cam.gesture = null; }
  else { useCamera = await cam.pose.start(); }
  updateButtons();
}

function startGame() { game.start(); audio.stop(); audio.silenceUntilBeat = -1; }

function getControl(snap) {
  let keyboard = null;
  for (const k of ['a', 'd', 'w', 's']) if (pressed.has(k)) keyboard = KEY_TO_SECTION[k];
  if (keyboard) { keyHeld = keyboard; keyExpire = time + 0.18; }
  if (keyHeld && time < keyExpire) return keyHeld;
  keyHeld = null;
  return useCamera ? snap.gesture : null;
}

function update(dt, snap) {
  time += dt;
  const command = getControl(snap);
  lastInput = command;
  for (const [what, item] of game.update(dt, command)) {
    if (what === 'beat') audio.beat(item);
    else if (what === 'hit') {
      if (item.kind === 'SILENCE') audio.silenceUntilBeat = Math.floor(game.elapsed / game.beatSeconds) + 2;
      audio.cue(item);
      spawnBurst(item.kind, item.kind === 'TUTTI' ? 30 : 18);
    } else if (what === 'finish') audio.play(86, 'hush');
  }
  for (const p of particles) {
    p[0] += p[2] * dt; p[1] += p[3] * dt;
    p[2] *= Math.max(0, 1 - 1.5 * dt);
    p[3] = p[3] * Math.max(0, 1 - 1.2 * dt) + 48 * dt;
    p[4] -= dt;
  }
  particles = particles.filter((p) => p[4] > 0);
}

function drawMusician(x0, y0, group, sz, beat) {
  const x = Math.floor(x0), y = Math.floor(y0);
  const active = game.pulseLeft > 0 && (game.lastHitKind === 'TUTTI' || game.lastHitKind === group);
  const color = SECTION_COLORS[group] || AZURE;
  const yy = y + Math.trunc(Math.sin(beat * Math.PI * 2 + x * 0.3) * (active ? 5 : 1.2));
  if (active) circle(x, yy - 1, 42, color, 0, 43 / 255);
  line(x + 12, yy + 11, x + 12, yy + 30, [112, 85, 72], 2);
  poly([[x - 1, yy + 8], [x + 26, yy + 8], [x + 22, yy + 19], [x + 3, yy + 19]], [81, 66, 68]);
  line(x, yy + 9, x + 25, yy + 9, [214, 171, 103], 2);
  ellipse(x - 13 * sz, yy - 5 * sz, 25 * sz, 26 * sz, [13, 15, 25]);
  circle(x, yy - 16 * sz, Math.max(5, Math.floor(7 * sz)), [197, 155, 130]);
  arc(x - 8 * sz, yy - 25 * sz, 16 * sz, 14 * sz, 0, Math.PI, [22, 19, 25], 3);
  line(x, yy - 5 * sz, x, yy + 5 * sz, [230, 221, 200], Math.max(1, Math.floor(2 * sz)));
  if (group === 'STRINGS') {
    ellipse(x - 18, yy + 1, 22, 10, [201, 120, 63]);
    line(x - 10, yy - 8, x + 8, yy + 10, [230, 187, 114], 2);
    line(x - 18, yy - 3, x + 12, yy - 3, [221, 177, 106], 2);
  } else if (group === 'BRASS') {
    line(x - 12, yy + 3, x + 15, yy + 3, [223, 169, 77], 4);
    poly([[x + 13, yy - 3], [x + 24, yy - 8], [x + 24, yy + 13], [x + 13, yy + 8]], [250, 205, 105]);
  } else if (group === 'WIND') {
    line(x - 15, yy - 2, x + 17, yy + 2, [155, 220, 221], 3);
    circle(x + 13, yy + 2, 2, [237, 242, 231]);
  } else {
    circle(x + 10, yy + 7, 13, [171, 123, 67], 3);
    line(x - 11, yy - 13, x + 19, yy + 8, [228, 190, 116], 2);
  }
}

function drawConductor(beat) {
  const x = 472, y = 614, cmd = lastInput, pulse = Math.sin(beat * Math.PI * 2);
  ellipse(x - 62, y + 54, 130, 25, [11, 12, 19]);
  poly([[x - 30, y - 10], [x + 30, y - 10], [x + 41, y + 73], [x - 42, y + 73]], [19, 22, 31]);
  poly([[x - 15, y - 4], [x + 14, y - 4], [x + 5, y + 49], [x - 5, y + 49]], [48, 48, 57]);
  circle(x, y - 29, 20, [175, 130, 106]);
  arc(x - 22, y - 50, 44, 31, 0, Math.PI, [35, 31, 36], 6);
  const upL = cmd === 'STRINGS' || cmd === 'TUTTI', upR = cmd === 'BRASS' || cmd === 'TUTTI';
  const hl = upL ? [x - 89, y - 100 + Math.trunc(pulse * 10)] : [x - 71, y + 14];
  const hr = upR ? [x + 95, y - 104 + Math.trunc(pulse * 10)] : [x + 70, y + 11];
  line(x - 27, y + 4, ...hl, [31, 30, 39], 12);
  line(x + 27, y + 4, ...hr, [31, 30, 39], 12);
  circle(...hl, 7, [189, 141, 115]); circle(...hr, 7, [189, 141, 115]);
  const tip = [hr[0] + (upR ? -15 : 27), hr[1] - 75];
  line(...hr, ...tip, IVORY, 3); circle(...tip, 4, GOLD);
}

function drawTimeline() {
  alphaRect(70, 105, 798, 112, [26, 22, 38], 210, 16);
  txt('READ THE SCORE  /  CUE ON THE BEAT', 90, 117, 15, MUTED, true);
  txt(`${game.bpm} BPM`, 843, 117, 15, GOLD, true, 'right');
  line(90, 171, 849, 171, [113, 83, 89], 2);
  const hitx = 220;
  line(hitx, 145, hitx, 201, GOLD, 3); circle(hitx, 171, 10, GOLD, 3);
  txt('HIT', hitx, 201, 12, GOLD, true, 'center');
  const look = 2.75;
  for (const cue of game.cues) {
    const d = cue.time - game.elapsed;
    if (cue.judged || d < -0.75 || d > look) continue;
    const x = hitx + (d / look) * 602;
    if (x < 85 || x > 865) continue;
    const cc = SECTION_COLORS[cue.kind];
    rect(x - 54, 153, 108, 35, [64, 47, 60], 10); rect(x - 54, 153, 108, 35, cc, 10, 2);
    txt(cue.kind === 'SILENCE' ? 'REST' : cue.kind, x, 161, 13, cc, true, 'center');
    if ((cue.number + 1) % 8 === 0) txt('×2', x, 188, 12, GOLD, true, 'center');
  }
  if (game.state === 'PLAY') circle(hitx + ((game.elapsed / game.beatSeconds) % 1) * 40, 171, 5, GOLD);
}

function drawHeadsup() {
  txt('MAESTRO', 27, 21, 33, IVORY, true);
  txt('RUSH', 27 + ctx.measureText('MAESTRO ').width, 21, 33, GOLD, true);
  txt('THE ORCHESTRA IS YOUR INSTRUMENT', 389, 39, 12, MUTED, true);
  alphaRect(680, 14, 119, 55, [57, 42, 53], 210, 12);
  txt('SCORE', 698, 19, 12, MUTED, true); txt(game.score.toLocaleString('en-US'), 697, 37, 23, IVORY, true);
  alphaRect(808, 14, 116, 55, [57, 42, 53], 210, 12);
  const left = Math.max(0, game.duration - game.elapsed);
  txt('TIME LEFT', 826, 19, 12, MUTED, true); txt(`${left.toFixed(1).padStart(4, '0')}s`, 826, 37, 22, left > 10 ? GOLD : ROSE, true);
  alphaRect(71, 635, 790, 52, [25, 22, 34], 192, 10);
  txt('AUDIENCE', 90, 651, 14, MUTED, true);
  rect(192, 650, 220, 14, [67, 53, 64], 6);
  if (game.audience > 0) rect(192, 650, Math.floor(220 * game.audience / 100), 14, game.audience > 45 ? MINT : ROSE, 6);
  txt(`${Math.floor(game.audience)}%`, 421, 647, 18, IVORY, true);
  txt(`COMBO  ×${game.combo}`, 535, 648, 20, game.combo >= 5 ? GOLD : IVORY, true);
  txt(`${game.hits}/${game.total} CUES`, 845, 653, 13, MUTED, true, 'right');
}

function drawStage() {
  ctx.drawImage(background, 0, 0);
  const beat = game.elapsed / game.beatSeconds;
  for (const cx of [230, 470, 714]) {
    const on = game.pulseLeft > 0;
    line(cx, 105, cx - 80, 330, on ? [105, 72, 57] : [65, 44, 45], 1);
    circle(cx, 94, 6, on ? [248, 183, 110] : [119, 92, 76]);
  }
  ellipse(145, 552, 654, 100, [113, 78, 53], 2);
  for (const [x, y, gname, sc] of musicians) drawMusician(x, y, gname, sc, beat);
  drawConductor(beat);
  for (const [px, py, , , ttl, c] of particles) circle(px, py, Math.max(1, Math.floor(ttl * 4)), c);
  drawTimeline(); drawHeadsup();
  if (game.feedbackLeft > 0 && game.state === 'PLAY') {
    txt(game.feedback, 472, 250, 34, game.feedbackColor, true, 'center');
    txt(`${game.combo} NOTE STREAK`, 472, 292, 15, IVORY, true, 'center');
  }
}

function drawSidebar(snap) {
  rect(946, 8, 327, 703, [37, 26, 44], 21); rect(946, 8, 327, 703, [110, 76, 85], 21, 2);
  txt('CONDUCTOR CAM', 966, 22, 20, IVORY, true);
  txt('MEDIAPIPE POSE  /  LIVE MIRROR', 966, 49, 12, MUTED);
  rect(966, 77, 288, 164, [18, 21, 32], 11);
  ctx.save(); ctx.beginPath(); ctx.roundRect(970, 80, 280, 157, 9); ctx.clip();
  const shown = cam.pose.drawMirrored(ctx, 970, 80, 280, 157);
  if (shown && cam.wrists) {
    for (const j of cam.wrists) { const v = cam.pose.toView(j, 280 / 157); circle(970 + v.x * 280, 80 + v.y * 157, 9, [250, 229, 80], 2); }
  }
  ctx.restore();
  if (!shown) {
    txt('CAMERA PREVIEW', 1110, 129, 17, MUTED, true, 'center');
    txt('Press C to turn on webcam', 1110, 159, 13, MUTED, false, 'center');
  }
  rect(966, 77, 288, 164, snap.active ? MINT : [93, 69, 78], 11, 2);
  let st = snap.status; if (st.length > 38) st = st.slice(0, 35) + '...';
  txt(st, 968, 248, 12, snap.active ? MINT : GOLD, true);
  line(965, 280, 1256, 280, [93, 65, 78], 1);
  txt('NEXT CUE', 966, 296, 15, MUTED, true);
  const cue = game.nextCue();
  if (cue && ['PLAY', 'COUNTDOWN', 'PAUSE'].includes(game.state)) {
    const cc = SECTION_COLORS[cue.kind];
    txt(cue.kind === 'SILENCE' ? 'REST' : cue.kind, 966, 324, 36, cc, true);
    txt(SECTION_HINTS[cue.kind], 966, 368, 16, IVORY, true);
    const d = cue.time - game.elapsed;
    txt(`IN  ${Math.max(0, d).toFixed(2)}s`, 966, 399, 18, GOLD, true);
    rect(966, 429, 286, 12, [66, 53, 68], 6);
    const prog = clamp(1 - Math.max(0, d) / 2.75, 0, 1);
    if (prog > 0) rect(966, 429, Math.floor(286 * prog), 12, cc, 6);
    if ((cue.number + 1) % 8 === 0) txt('GOLDEN CUE   ×2 SCORE', 966, 446, 13, GOLD, true);
  } else {
    txt('FOLLOW THE MAESTRO', 966, 331, 18, GOLD, true);
    txt('The concert awaits.', 966, 367, 14, MUTED);
  }
  line(965, 471, 1256, 471, [93, 65, 78], 1);
  txt('YOUR BATON', 966, 485, 16, MUTED, true);
  SECTIONS.forEach((kind, i) => {
    const x = 966 + (i % 2) * 144, y = 516 + Math.floor(i / 2) * 56, color = SECTION_COLORS[kind], on = lastInput === kind;
    rect(x, y, 137, 46, on ? [78, 56, 72] : [51, 39, 54], 8);
    rect(x, y, 137, 46, on ? color : [96, 73, 81], 8, on ? 2 : 1);
    txt(`${SECTION_KEYS[kind]}  ${kind === 'SILENCE' ? 'REST' : kind}`, x + 10, y + 13, 15, on ? color : IVORY, true);
  });
  txt('A left  /  D right  /  W both  /  S down', 966, 630, 12, MUTED);
  txt('C camera   P pause   R restart', 966, 656, 12, IVORY);
  txt('1 / 2 / 3  difficulty (menu)', 966, 679, 12, MUTED);
}

function drawOverlay() {
  const s = game.state;
  if (!['MENU', 'COUNTDOWN', 'PAUSE', 'OVER'].includes(s)) return;
  alphaRect(95, 225, 738, 393, [18, 15, 28], 237, 22);
  const c = 464;
  if (s === 'MENU') {
    txt('MAESTRO RUSH', c, 254, 54, GOLD, true, 'center');
    txt('CONDUCT AN ORCHESTRA WITH YOUR HANDS', c, 330, 19, IVORY, true, 'center');
    txt('LEFT = strings     RIGHT = brass     BOTH = tutti     DOWN = rest', c, 379, 16, MUTED, false, 'center');
    txt('Hit the music cues ON THE BEAT. Build a standing ovation!', c, 413, 16, IVORY, false, 'center');
    txt('1 EASY     2 CLASSIC     3 MAESTRO', c, 465, 17, GOLD, true, 'center');
    txt(`SELECTED: ${game.difficulty}`, c, 492, 14, AZURE, true, 'center');
    rect(294, 539, 338, 48, GOLD, 13);
    txt('ENTER / SPACE  TO START', c, 553, 19, [43, 27, 37], true, 'center');
  } else if (s === 'COUNTDOWN') {
    txt('TAKE THE PODIUM', c, 272, 32, IVORY, true, 'center');
    txt(String(Math.max(1, Math.ceil(game.countdown))), c, 346, 120, GOLD, true, 'center');
    txt('FOLLOW THE FIRST CUE', c, 525, 20, MUTED, true, 'center');
  } else if (s === 'PAUSE') {
    txt('INTERMISSION', c, 335, 55, IVORY, true, 'center');
    txt('PRESS P TO RESUME', c, 450, 23, GOLD, true, 'center');
  } else {
    const gc = { S: GOLD, A: MINT, B: AZURE, C: ROSE, D: MUTED }[game.grade];
    txt(['S', 'A'].includes(game.grade) ? 'STANDING OVATION!' : 'CONCERT COMPLETE', c, 251, 31, IVORY, true, 'center');
    txt(game.grade, c, 300, 99, gc, true, 'center');
    txt(`SCORE   ${game.score.toLocaleString('en-US')}`, c, 420, 29, GOLD, true, 'center');
    txt(`ACCURACY   ${game.accuracy}%     BEST COMBO   ×${game.maxCombo}`, c, 467, 17, IVORY, true, 'center');
    txt(`PERSONAL BEST   ${game.best.toLocaleString('en-US')}`, c, 504, 16, AZURE, true, 'center');
    txt('R / ENTER / SPACE  TO PERFORM AGAIN', c, 562, 18, GOLD, true, 'center');
  }
}

/* ---------- 입력 ---------- */
function onKey(key) {
  audio.unlock();
  if ((key === 'Enter' || key === ' ') && (game.state === 'MENU' || game.state === 'OVER')) startGame();
  else if ('123'.includes(key) && key.length === 1 && game.state === 'MENU') {
    game.difficulty = ['EASY', 'CLASSIC', 'MAESTRO'][Number(key) - 1]; game.restart('MENU');
  } else if (key === 'r') startGame();
  else if (key === 'p') { game.togglePause(); if (game.state === 'PAUSE') audio.stop(); }
  else if (key === 'c') toggleCamera();
  else if (KEY_TO_SECTION[key]) { keyHeld = KEY_TO_SECTION[key]; keyExpire = time + 0.4; }
}
addEventListener('keydown', (e) => {
  const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  if ([' ', 'Enter', 'a', 'd', 'w', 's', 'p', 'r', 'c', '1', '2', '3'].includes(k)) e.preventDefault();
  if (e.repeat) return;
  if (KEY_TO_SECTION[k]) pressed.add(k);
  onKey(k);
});
addEventListener('keyup', (e) => {
  const k = e.key.toLowerCase();
  if (KEY_TO_SECTION[k]) { pressed.delete(k); keyExpire = Math.min(keyExpire, time + 0.065); }
});
addEventListener('blur', () => pressed.clear());
canvas.addEventListener('pointerdown', () => {
  audio.unlock();
  if (game.state === 'MENU' || game.state === 'OVER') startGame();
});

// 화면 아래 버튼 (터치 기기용)
const camBtn = document.getElementById('camera-btn');
function updateButtons() { camBtn.textContent = cam.pose.running ? '카메라 끄기' : '카메라 켜기'; camBtn.setAttribute('aria-pressed', String(cam.pose.running)); }
camBtn.addEventListener('click', () => { audio.unlock(); toggleCamera(); });
document.getElementById('start-btn').addEventListener('click', () => { audio.unlock(); startGame(); });
document.getElementById('pause-btn').addEventListener('click', () => onKey('p'));
for (const btn of document.querySelectorAll('[data-cue]')) {
  const k = btn.dataset.cue;
  btn.addEventListener('pointerdown', (e) => { e.preventDefault(); audio.unlock(); pressed.add(k); onKey(k); });
  for (const ev of ['pointerup', 'pointerleave', 'pointercancel']) btn.addEventListener(ev, () => { pressed.delete(k); keyExpire = Math.min(keyExpire, time + 0.065); });
}
for (const btn of document.querySelectorAll('[data-level]')) {
  btn.addEventListener('click', () => { if (game.state === 'MENU' || game.state === 'OVER') { game.difficulty = btn.dataset.level; game.restart('MENU'); } });
}

/* ---------- 루프 ---------- */
let last = performance.now();
function frame(now) {
  const dt = Math.min((now - last) / 1000, 0.08); last = now;
  if (useCamera) cam.poll(now / 1000);
  const snap = cam.snapshot(now / 1000);
  update(dt, snap);
  drawStage(); drawSidebar(snap); drawOverlay();
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
updateButtons();
window.__maestro = { game, cam }; // 개발자 도구에서 상태를 볼 수 있게
