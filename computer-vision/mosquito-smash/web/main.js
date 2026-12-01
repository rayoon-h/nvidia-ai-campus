// MOSQUITO SMASH 웹 버전 — 화면·소리·입력 (mosquito_smash.py의 Game/Webcam을 옮김)
import { Rules, PLAY_W, PLAY_H, START_LIVES, clamp, seeded } from './game.js';
import { PoseCamera } from './pose.js';

const WIDTH = 1280, HEIGHT = 720;
const PLAY_X = 24, PLAY_Y = 106;
const SIDE_X = 967, SIDE_Y = 106, SIDE_W = 289, SIDE_H = 520;
const INK = [9, 13, 29], NAVY = [17, 25, 46], PANEL = [26, 35, 57], WHITE = [243, 250, 255], MUTED = [148, 169, 191];
const CYAN = [65, 239, 225], PINK = [255, 98, 157], YELLOW = [255, 211, 91], GREEN = [102, 241, 178], RED = [255, 92, 116];
const FONT = 'Arial, "Helvetica Neue", system-ui, sans-serif';
const F = { xs: [14, false], sm: [17, true], md: [23, true], lg: [34, true], xl: [63, true], score: [48, true] };

const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');
const rgb = (c, a = 1) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

/* ---------- 그리기 도우미 ---------- */
function text(label, x, y, font = F.sm, color = WHITE, center = false, shadow = false) {
  ctx.font = `${font[1] ? '700 ' : ''}${font[0]}px ${FONT}`;
  ctx.textAlign = center ? 'center' : 'left';
  ctx.textBaseline = center ? 'middle' : 'top';
  if (shadow) { ctx.fillStyle = rgb([5, 9, 21]); ctx.fillText(label, x + 2, y + 2); }
  ctx.fillStyle = rgb(color); ctx.fillText(label, x, y);
}
function rounded(x, y, w, h, color, radius = 15, width = 0, alpha = 1) {
  ctx.beginPath(); ctx.roundRect(x, y, w, h, radius);
  if (width) { ctx.lineWidth = width; ctx.strokeStyle = rgb(color, alpha); ctx.stroke(); }
  else { ctx.fillStyle = rgb(color, alpha); ctx.fill(); }
}
function line(x1, y1, x2, y2, color, width = 1, alpha = 1) {
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2);
  ctx.lineWidth = width; ctx.strokeStyle = rgb(color, alpha); ctx.lineCap = 'round'; ctx.stroke();
}
function circle(x, y, r, color, width = 0, alpha = 1) {
  ctx.beginPath(); ctx.arc(x, y, Math.max(0.5, r), 0, Math.PI * 2);
  if (width) { ctx.lineWidth = width; ctx.strokeStyle = rgb(color, alpha); ctx.stroke(); }
  else { ctx.fillStyle = rgb(color, alpha); ctx.fill(); }
}
function ellipse(x, y, w, h, color, alpha = 1, width = 0) {
  ctx.beginPath(); ctx.ellipse(x + w / 2, y + h / 2, Math.max(0.5, w / 2), Math.max(0.5, h / 2), 0, 0, Math.PI * 2);
  if (width) { ctx.lineWidth = width; ctx.strokeStyle = rgb(color, alpha); ctx.stroke(); }
  else { ctx.fillStyle = rgb(color, alpha); ctx.fill(); }
}

/* ---------- 소리 (직접 합성한 짧은 효과음) ---------- */
const sounds = {
  ac: null, bufs: {},
  unlock() {
    if (!this.ac) {
      try { this.ac = new (window.AudioContext || window.webkitAudioContext)(); } catch { return; }
      const rate = 22050;
      for (const [name, freq, secs] of [['hit', 700, 0.12], ['gold', 1020, 0.19], ['miss', 170, 0.20], ['start', 540, 0.14]]) {
        const n = Math.floor(rate * secs), buf = this.ac.createBuffer(1, n, rate), d = buf.getChannelData(0);
        for (let i = 0; i < n; i++) { const t = i / rate; d[i] = Math.sin(2 * Math.PI * (freq * t + 170 * t * t)) * (1 - t / secs) ** 2 * 0.16; }
        this.bufs[name] = buf;
      }
    }
    if (this.ac.state === 'suspended') this.ac.resume();
  },
  play(name) {
    if (!this.ac || this.ac.state !== 'running' || !this.bufs[name]) return;
    const s = this.ac.createBufferSource(); s.buffer = this.bufs[name]; s.connect(this.ac.destination); s.start();
  },
};

/* ---------- 상태 ---------- */
const rules = new Rules();
const pose = new PoseCamera({ onStatus: (s) => { snap.status = s; snap.seen = false; } });
let snap = { hands: {}, joints: {}, seen: false, status: 'MOUSE MODE / CAMERA OFF' };
let poseEnabled = false, cameraVisible = true;
let lastHands = {}, handCooldown = { L: 0, R: 0 }, trails = { L: [], R: [] };
let particles = [], floats = [], rings = [];
let aim = [0.5, 0.5], frameT = 0, flash = 0, mousePrev = null;
const held = new Set();

const background = (() => {
  const c = document.createElement('canvas'); c.width = WIDTH; c.height = HEIGHT;
  const g = c.getContext('2d');
  for (let y = 0; y < HEIGHT; y++) { const t = y / HEIGHT; g.fillStyle = rgb([9 + 13 * t, 15 + 16 * t, 33 + 31 * t].map(Math.floor)); g.fillRect(0, y, WIDTH, 1); }
  const rnd = seeded(82);
  for (let i = 0; i < 95; i++) {
    g.beginPath(); g.arc(Math.floor(rnd() * WIDTH), Math.floor(rnd() * HEIGHT), [1, 1, 2][Math.floor(rnd() * 3)], 0, Math.PI * 2);
    g.fillStyle = rgb([41, 64, 91]); g.fill();
  }
  return c;
})();

function emit(x, y, color, amount = 18) {
  for (let i = 0; i < amount; i++) {
    const th = Math.random() * Math.PI * 2, v = 55 + Math.random() * 220, life = 0.25 + Math.random() * 0.45;
    particles.push([x, y, Math.cos(th) * v, Math.sin(th) * v, life, life, color]);
  }
}

function processEvents() {
  for (const [action, x, y, points, kind] of rules.events) {
    const xx = x * PLAY_W, yy = y * PLAY_H;
    if (action === 'hit') {
      const color = kind === 'gold' ? YELLOW : kind === 'fast' ? PINK : CYAN;
      emit(xx, yy, color, kind === 'gold' ? 24 : 17);
      rings.push([xx, yy, 0, 0.42, color]);
      floats.push([xx, yy - 20, `+${points}`, 0.85, color]);
      if (rules.combo && rules.combo % 5 === 0) floats.push([xx, yy - 51, `${rules.combo} HIT COMBO!`, 1.1, YELLOW]);
      sounds.play(kind === 'gold' ? 'gold' : 'hit');
    } else if (action === 'miss') {
      emit(xx, yy, RED, 9); floats.push([xx, yy - 8, 'ESCAPED! -1', 1.05, RED]); flash = 0.2; sounds.play('miss');
    } else if (action === 'over') sounds.play('miss');
  }
}

function swat(p, previous = null) {
  if (rules.swat(p[0], p[1], previous)) { processEvents(); rules.events.length = 0; return true; }
  return false;
}

function startGame() {
  rules.start(); particles = []; floats = []; rings = []; lastHands = {};
  sounds.play('start');
}

async function toggleCamera() {
  if (pose.running) {
    pose.stop(); poseEnabled = false;
    snap = { hands: {}, joints: {}, seen: false, status: 'MOUSE MODE / CAMERA OFF' };
  } else {
    poseEnabled = await pose.start();
  }
  updateButtons();
}

/* ---------- 카메라 읽기 (mosquito_smash.py read_camera) ---------- */
function readCamera(dt) {
  for (const s of ['L', 'R']) handCooldown[s] = Math.max(0, handCooldown[s] - dt);
  if (!pose.running) return;
  const r = pose.detect();
  if (!r) return;
  const joints = {}, hands = {};
  const aspect = PLAY_W / PLAY_H;
  for (const [k, j] of Object.entries(r.joints || {})) {
    if (j.v < 0.35) continue;
    const v = pose.toView(j, aspect);
    if (v.x < -0.05 || v.x > 1.05 || v.y < -0.05 || v.y > 1.05) continue; // 잘린 영역 밖
    joints[k] = [clamp(v.x, 0, 1), clamp(v.y, 0, 1)];
  }
  if (joints[9]) hands.L = joints[9];
  if (joints[10]) hands.R = joints[10];
  snap = { hands, joints, seen: Object.keys(hands).length > 0, status: Object.keys(hands).length ? 'POSE TRACKING' : 'Show wrists to the camera' };
  for (const side of ['L', 'R']) {
    const point = hands[side];
    if (!point) { delete lastHands[side]; trails[side] = []; continue; }
    trails[side] = [...trails[side], point].slice(-7);
    if (poseEnabled && handCooldown[side] <= 0) {
      let previous = lastHands[side];
      // 포즈를 잃었다가 다시 잡으며 생기는 큰 점프는 무시
      if (previous && Math.hypot((point[0] - previous[0]) * PLAY_W, (point[1] - previous[1]) * PLAY_H) > 360) previous = null;
      if (swat(point, previous || null)) handCooldown[side] = 0.24;
    }
    lastHands[side] = point;
  }
}

function update(dt) {
  frameT += dt; flash = Math.max(0, flash - dt);
  readCamera(dt);
  if (rules.state === 'play') {
    const dx = (held.has('arrowright') || held.has('d') ? 1 : 0) - (held.has('arrowleft') || held.has('a') ? 1 : 0);
    const dy = (held.has('arrowdown') || held.has('s') ? 1 : 0) - (held.has('arrowup') || held.has('w') ? 1 : 0);
    aim[0] = clamp(aim[0] + dx * dt * 0.62, 0, 1);
    aim[1] = clamp(aim[1] + dy * dt * 0.93, 0, 1);
  }
  rules.update(dt); processEvents(); rules.events.length = 0;
  for (const p of particles) { p[0] += p[2] * dt; p[1] += p[3] * dt; p[2] *= Math.max(0, 1 - 3.2 * dt); p[3] *= Math.max(0, 1 - 3.2 * dt); p[4] -= dt; }
  particles = particles.filter((p) => p[4] > 0);
  for (const f of floats) { f[1] -= 38 * dt; f[3] -= dt; }
  floats = floats.filter((f) => f[3] > 0);
  for (const r of rings) r[2] += dt;
  rings = rings.filter((r) => r[2] < r[3]);
}

/* ---------- 그리기 ---------- */
function drawBug(bug) {
  const x = Math.floor(bug.x * PLAY_W), y = Math.floor(bug.y * PLAY_H), r = bug.size;
  const beat = Math.sin(frameT * 37 + bug.seed);
  const color = bug.kind === 'gold' ? YELLOW : bug.kind === 'fast' ? PINK : CYAN;
  const pulse = Math.trunc(3 * Math.sin(frameT * 5 + bug.seed));
  circle(x, y, r + 27 + pulse, color, 0, 18 / 255);
  circle(x, y, r + 9, color, 2, 58 / 255);
  // 빠르게 파닥이는 날개
  const w = Math.trunc(21 + Math.abs(beat) * 16);
  ellipse(x - w - 6, y - 26, w + 6, 25, [200, 239, 255], 125 / 255);
  ellipse(x + 1, y - 26, w + 6, 25, [200, 239, 255], 125 / 255);
  ellipse(x - w, y - 23, w - 2, 12, [255, 255, 255], 100 / 255, 1);
  ellipse(x + 4, y - 23, w - 2, 12, [255, 255, 255], 100 / 255, 1);
  // 가느다란 다리 여섯 개
  ctx.lineWidth = 2; ctx.strokeStyle = rgb([35, 43, 61], 230 / 255); ctx.lineJoin = 'round';
  for (let k = 0; k < 3; k++) {
    const yy = y - 7 + k * 9;
    for (const s of [-1, 1]) {
      ctx.beginPath(); ctx.moveTo(x + s * 7, yy);
      ctx.lineTo(x + s * (18 + 3 * k), yy + (k - 1) * 8); ctx.lineTo(x + s * (25 + 5 * k), yy + 12); ctx.stroke();
    }
  }
  ellipse(x - 10, y - 3, 20, 32, [20, 29, 46]);
  ellipse(x - 8, y, 16, 24, [41, 48, 65]);
  ellipse(x - 5, y + 2, 10, 11, color);
  circle(x, y - 13, 14, [21, 29, 45]);
  circle(x - 6, y - 15, 4, [235, 241, 250]); circle(x + 6, y - 15, 4, [235, 241, 250]);
  circle(x - 5, y - 15, 2, [13, 18, 30]); circle(x + 7, y - 15, 2, [13, 18, 30]);
  line(x, y - 5, x + 3, y + 5, [35, 39, 52], 2);
  // 남은 시간 막대
  rounded(x - 19, y + 43, 38, 4, [29, 39, 54], 3, 0, 220 / 255);
  const bw = Math.floor(38 * Math.max(0, bug.ttl / bug.maxTtl));
  if (bw) rounded(x - 19, y + 43, bw, 4, color, 2);
  if (bug.kind === 'gold') text('x2', x, y - 47, F.sm, YELLOW, true, true);
}

function drawHands() {
  const joints = snap.joints || {};
  if (poseEnabled) {
    for (const [a, b, c] of [[5, 7, CYAN], [7, 9, CYAN], [6, 8, PINK], [8, 10, PINK], [5, 6, WHITE]]) {
      if (joints[a] && joints[b]) line(joints[a][0] * PLAY_W, joints[a][1] * PLAY_H, joints[b][0] * PLAY_W, joints[b][1] * PLAY_H, c, 3);
    }
  }
  for (const [side, color] of [['L', CYAN], ['R', PINK]]) {
    if (!poseEnabled || !snap.hands?.[side]) continue;
    const [hx, hy] = snap.hands[side], x = hx * PLAY_W, y = hy * PLAY_H;
    const tr = trails[side] || [];
    for (let i = 1; i < tr.length; i++) line(tr[i - 1][0] * PLAY_W, tr[i - 1][1] * PLAY_H, tr[i][0] * PLAY_W, tr[i][1] * PLAY_H, color, Math.max(1, Math.floor(i / 2)));
    circle(x, y, 23 + 3 * Math.sin(frameT * 9), color, 3);
    circle(x, y, 6, WHITE);
    line(x - 33, y, x - 13, y, WHITE, 2); line(x + 13, y, x + 33, y, WHITE, 2);
    text(side, x + 30, y - 34, F.sm, color, false, true);
  }
}

function drawPlayfield() {
  ctx.save();
  ctx.translate(PLAY_X, PLAY_Y);
  ctx.beginPath(); ctx.roundRect(0, 0, PLAY_W, PLAY_H, 12); ctx.clip();
  const shown = cameraVisible && pose.drawMirrored(ctx, 0, 0, PLAY_W, PLAY_H);
  if (shown) { ctx.fillStyle = rgb([7, 17, 37], 115 / 255); ctx.fillRect(0, 0, PLAY_W, PLAY_H); }
  else {
    const grad = ctx.createLinearGradient(0, 0, 0, PLAY_H);
    grad.addColorStop(0, rgb([12, 33, 50])); grad.addColorStop(1, rgb([25, 48, 73]));
    ctx.fillStyle = grad; ctx.fillRect(0, 0, PLAY_W, PLAY_H);
    const shift = Math.floor(frameT * 7) % 44; // 은은한 레트로 격자
    for (let xx = 0; xx < PLAY_W + 44; xx += 44) line(xx, 0, xx, PLAY_H, [33, 65, 78], 1);
    for (let yy = shift; yy < PLAY_H; yy += 44) line(0, yy, PLAY_W, yy, [33, 65, 78], 1);
  }
  for (const [xx, yy, sx, sy] of [[16, 16, 1, 1], [PLAY_W - 16, 16, -1, 1], [16, PLAY_H - 16, 1, -1], [PLAY_W - 16, PLAY_H - 16, -1, -1]]) {
    line(xx, yy, xx + sx * 28, yy, CYAN, 2); line(xx, yy, xx, yy + sy * 25, CYAN, 2);
  }
  rounded(21, 18, 213, 34, NAVY, 9, 0, 213 / 255);
  text(pose.running && cameraVisible ? 'LIVE CAMERA / POSE' : 'ARCADE / MOUSE READY', 34, 26, F.xs, CYAN);
  text('SWAT THE MOSQUITOES!', PLAY_W - 256, 24, F.sm, WHITE);
  for (const bug of rules.bugs) drawBug(bug);
  for (const [x, y, t, dur, c] of rings) circle(x, y, 18 + 72 * t / dur, c, Math.max(1, Math.floor(5 * (1 - t / dur))));
  for (const [x, y, , , ttl, life, c] of particles) circle(x, y, Math.max(1, Math.floor(5 * ttl / life)), c);
  for (const [x, y, label, , c] of floats) text(label, x, y, F.md, c, true, true);
  drawHands();
  // 키보드 조준점
  const cx = aim[0] * PLAY_W, cy = aim[1] * PLAY_H, c = [245, 245, 247];
  circle(cx, cy, 13, c, 1);
  line(cx - 19, cy, cx - 9, cy, c); line(cx + 9, cy, cx + 19, cy, c); line(cx, cy - 19, cx, cy - 9, c); line(cx, cy + 9, cx, cy + 19, c);
  if (flash > 0) { ctx.fillStyle = rgb(RED, 70 / 255 * flash / 0.2); ctx.fillRect(0, 0, PLAY_W, PLAY_H); }
  ctx.restore();
  rounded(PLAY_X - 2, PLAY_Y - 2, PLAY_W + 4, PLAY_H + 4, [64, 108, 125], 14, 2);
}

function drawPanel() {
  rounded(SIDE_X, SIDE_Y, SIDE_W, SIDE_H, PANEL, 22);
  const sep = (dy) => line(SIDE_X + 18, SIDE_Y + dy, SIDE_X + SIDE_W - 18, SIDE_Y + dy, [67, 85, 110]);
  text('FIELD REPORT', SIDE_X + 20, SIDE_Y + 19, F.sm, MUTED); sep(49);
  text('SCORE', SIDE_X + 20, SIDE_Y + 67, F.xs, MUTED);
  text(rules.score.toLocaleString('en-US'), SIDE_X + 18, SIDE_Y + 83, F.score, WHITE);
  text(`BEST  ${rules.best.toLocaleString('en-US')}`, SIDE_X + 20, SIDE_Y + 138, F.xs, CYAN); sep(163);
  text('TIME LEFT', SIDE_X + 20, SIDE_Y + 179, F.xs, MUTED);
  text(`${rules.left.toFixed(1).padStart(4, '0')}s`, SIDE_X + 20, SIDE_Y + 198, F.lg, rules.left < 10 ? RED : YELLOW);
  text('LIVES', SIDE_X + 174, SIDE_Y + 179, F.xs, MUTED);
  for (let i = 0; i < START_LIVES; i++) {
    const x = SIDE_X + 183 + (i % 3) * 25, y = SIDE_Y + 209 + Math.floor(i / 3) * 26;
    circle(x, y, 9, i < rules.lives ? RED : [63, 75, 96]);
    if (i < rules.lives) circle(x - 3, y - 3, 2, [255, 166, 172]);
  }
  sep(270);
  text('COMBO', SIDE_X + 20, SIDE_Y + 283, F.xs, MUTED);
  text(`x${rules.combo}`, SIDE_X + 108, SIDE_Y + 276, F.lg, rules.combo ? CYAN : WHITE);
  const total = rules.hits + rules.misses, acc = total ? Math.floor(rules.hits / total * 100) : 0;
  text(`HITS ${rules.hits}   ACC ${acc}%`, SIDE_X + 20, SIDE_Y + 325, F.xs, MUTED); sep(352);
  const on = snap.seen && poseEnabled, sc = on ? GREEN : YELLOW;
  text('INPUT STATUS', SIDE_X + 20, SIDE_Y + 366, F.xs, MUTED);
  circle(SIDE_X + 26, SIDE_Y + 407, 6, sc);
  text(on ? 'HANDS ACTIVE' : 'MOUSE / KEYBOARD', SIDE_X + 41, SIDE_Y + 396, F.sm, sc);
  text(snap.status.slice(0, 37), SIDE_X + 20, SIDE_Y + 433, F.xs, MUTED);
  text('GOLD x2.5  /  PINK FAST', SIDE_X + 20, SIDE_Y + 457, F.xs, YELLOW);
  text('C  CAMERA   E  POSE   V  VIDEO', SIDE_X + 20, SIDE_Y + 479, F.xs, WHITE);
  text('P  PAUSE     R  RESTART', SIDE_X + 20, SIDE_Y + 499, F.xs, WHITE);
}

function drawOverlay() {
  const s = rules.state;
  if (!['menu', 'countdown', 'pause', 'over'].includes(s)) return;
  ctx.fillStyle = rgb([5, 9, 24], 180 / 255); ctx.fillRect(PLAY_X, PLAY_Y, PLAY_W, PLAY_H);
  const x = PLAY_X + 148, y = PLAY_Y + 106, w = 626, h = 308, mid = x + w / 2;
  rounded(x, y, w, h, [17, 28, 49], 23, 0, 242 / 255); rounded(x, y, w, h, [73, 127, 143], 23, 2);
  if (s === 'menu') {
    text('MOSQUITO', mid, y + 63, F.xl, WHITE, true); text('SMASH!', mid, y + 128, F.xl, CYAN, true);
    text('SWAT WITH YOUR HANDS', mid, y + 193, F.md, YELLOW, true);
    text('Webcam wrists / mouse or touch / keyboard aim', mid, y + 228, F.sm, MUTED, true);
    rounded(mid - 151, y + 251, 302, 41, CYAN, 12);
    text('SPACE OR CLICK TO START', mid, y + 271, F.sm, INK, true);
  } else if (s === 'countdown') {
    text('GET READY TO SWAT', mid, y + 65, F.md, WHITE, true);
    text(String(Math.max(1, Math.ceil(rules.countdown))), mid, y + 184, F.xl, YELLOW, true);
    text(pose.running ? 'Move both wrists into the camera view' : 'Click, drag or press SPACE to swat', mid, y + 259, F.sm, MUTED, true);
  } else if (s === 'pause') {
    text('PAUSED', mid, y + 121, F.xl, YELLOW, true); text('PRESS P TO RESUME', mid, y + 225, F.md, WHITE, true);
  } else {
    text(rules.ending, mid, y + 63, F.lg, PINK, true);
    text(`FINAL SCORE  ${rules.score.toLocaleString('en-US')}`, mid, y + 129, F.lg, WHITE, true);
    text(`BEST  ${rules.best.toLocaleString('en-US')}     MAX COMBO  x${rules.maxCombo}`, mid, y + 188, F.md, CYAN, true);
    text(`HITS ${rules.hits}     ESCAPED ${rules.misses}`, mid, y + 231, F.sm, MUTED, true);
    text('PRESS R OR CLICK TO PLAY AGAIN', mid, y + 275, F.sm, YELLOW, true);
  }
}

function render() {
  ctx.drawImage(background, 0, 0);
  text('MOSQUITO', 25, 21, F.lg, WHITE);
  ctx.font = `700 34px ${FONT}`;
  text('SMASH', 25 + ctx.measureText('MOSQUITO ').width, 21, F.lg, CYAN);
  text('MEDIAPIPE POSE  /  ARCADE', 371, 36, F.xs, MUTED);
  text('60-SECOND SWAT CHALLENGE', 1001, 38, F.xs, YELLOW);
  drawPlayfield(); drawPanel(); drawOverlay();
  line(25, 649, 1257, 649, [63, 84, 111], 1);
  text('HANDS: touch or sweep a mosquito', 29, 669, F.sm, WHITE);
  text('MOUSE / TOUCH: click / drag', 367, 669, F.sm, CYAN);
  text('WASD / ARROWS: aim   SPACE: swat', 640, 669, F.sm, WHITE);
}

/* ---------- 입력 ---------- */
function toPlay(e) {
  const r = canvas.getBoundingClientRect();
  const x = (e.clientX - r.left) * WIDTH / r.width, y = (e.clientY - r.top) * HEIGHT / r.height;
  if (x < PLAY_X || x >= PLAY_X + PLAY_W || y < PLAY_Y || y >= PLAY_Y + PLAY_H) return null;
  return [(x - PLAY_X) / PLAY_W, (y - PLAY_Y) / PLAY_H];
}
canvas.addEventListener('pointerdown', (e) => {
  sounds.unlock();
  canvas.setPointerCapture?.(e.pointerId);
  const p = toPlay(e); mousePrev = p;
  if (rules.state === 'menu' || rules.state === 'over') startGame();
  else if (rules.state === 'play' && p) swat(p);
});
canvas.addEventListener('pointermove', (e) => {
  if (!e.buttons) return;
  const p = toPlay(e);
  if (rules.state === 'play' && p) swat(p, mousePrev);
  mousePrev = p;
});
for (const ev of ['pointerup', 'pointercancel']) canvas.addEventListener(ev, () => { mousePrev = null; });

const GAME_KEYS = [' ', 'enter', 'p', 'r', 'e', 'v', 'c', 'w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'];
addEventListener('keydown', (e) => {
  const k = e.key.toLowerCase();
  if (GAME_KEYS.includes(k)) e.preventDefault();
  held.add(k);
  if (e.repeat) return;
  sounds.unlock();
  if (k === 'r') startGame();
  else if ((k === 'enter' || k === ' ') && (rules.state === 'menu' || rules.state === 'over')) startGame();
  else if (k === 'p') rules.pause();
  else if (k === 'e') { poseEnabled = pose.running ? !poseEnabled : false; }
  else if (k === 'v') cameraVisible = !cameraVisible;
  else if (k === 'c') toggleCamera();
  else if (k === ' ' && rules.state === 'play') swat([...aim]);
});
addEventListener('keyup', (e) => held.delete(e.key.toLowerCase()));
addEventListener('blur', () => held.clear());

const camBtn = document.getElementById('camera-btn');
function updateButtons() { camBtn.textContent = pose.running ? '카메라 끄기' : '카메라 켜기'; camBtn.setAttribute('aria-pressed', String(pose.running)); }
camBtn.addEventListener('click', () => { sounds.unlock(); toggleCamera(); });
document.getElementById('start-btn').addEventListener('click', () => { sounds.unlock(); startGame(); });
document.getElementById('pause-btn').addEventListener('click', () => rules.pause());

/* ---------- 루프 ---------- */
let last = performance.now();
function frame(now) {
  const dt = Math.min(0.08, (now - last) / 1000); last = now;
  update(dt); render();
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
updateButtons();
window.__mosquito = { rules, pose, get snap() { return snap; } }; // 개발자 도구용
