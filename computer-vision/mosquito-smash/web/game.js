// MOSQUITO SMASH 게임 규칙 — mosquito_smash.py의 Rules를 그대로 옮긴 것 (화면·카메라와 무관)
export const PLAY_W = 922, PLAY_H = 520;
export const DURATION = 60, START_LIVES = 6;
const TAU = Math.PI * 2;

export const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));

/** 모기 중심과 손목이 지나간 선분 사이의 픽셀 거리 */
export function distanceToSegment(px, py, ax, ay, bx, by) {
  const dx = bx - ax, dy = by - ay, den = dx * dx + dy * dy;
  if (den < 1e-9) return Math.hypot(px - ax, py - ay);
  const t = clamp(((px - ax) * dx + (py - ay) * dy) / den, 0, 1);
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

export function seeded(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const storage = {
  get() { try { return Math.max(0, parseInt(localStorage.getItem('mosquito-smash-best') || '0', 10) || 0); } catch { return 0; } },
  set(v) { try { localStorage.setItem('mosquito-smash-best', String(v)); } catch { /* 저장 불가 환경 */ } },
};

export class Rules {
  constructor({ duration = DURATION, rng = Math.random, best } = {}) {
    this.duration = duration;
    this.rng = rng;
    this.uniform = (a, b) => a + (b - a) * this.rng();
    this.best = best ?? storage.get();
    this.reset();
  }

  reset() {
    this.state = 'menu'; // menu/countdown/play/pause/over
    this.countdown = 3.1;
    this.elapsed = 0; this.left = this.duration;
    this.lives = START_LIVES;
    this.score = 0; this.hits = 0; this.misses = 0; this.combo = 0; this.maxCombo = 0;
    this.bugs = [];
    this.spawnIn = 0.5; this.spawnNumber = 0;
    this.events = [];
    this.ending = '';
  }

  start() { this.reset(); this.state = 'countdown'; }
  pause() {
    if (this.state === 'play') this.state = 'pause';
    else if (this.state === 'pause') this.state = 'play';
  }

  finish(reason) {
    if (this.state === 'over') return;
    this.state = 'over'; this.ending = reason;
    if (this.score > this.best) { this.best = this.score; storage.set(this.best); }
    this.events.push(['over', 0.5, 0.5, 0]);
  }

  spawn(kind = null) {
    if (kind == null) {
      this.spawnNumber++;
      const roll = this.rng();
      kind = this.spawnNumber % 7 === 0 || roll < 0.10 ? 'gold' : roll < 0.26 ? 'fast' : 'normal';
    }
    let speed = 0.09 + Math.min(0.085, this.elapsed / 750);
    if (kind === 'fast') speed *= 1.7;
    const angle = this.rng() * TAU;
    let lifetime = this.uniform(5.1, 7.6);
    if (kind === 'fast') lifetime *= 0.85;
    this.bugs.push({
      x: this.uniform(0.12, 0.88), y: this.uniform(0.16, 0.82),
      vx: Math.cos(angle) * speed, vy: Math.sin(angle) * speed * 0.74,
      ttl: lifetime, maxTtl: lifetime, kind, age: 0,
      seed: this.rng() * TAU,
      size: kind === 'gold' ? 27 : kind === 'fast' ? 20 : 24,
    });
  }

  /** x, y(0..1) 위치나 previous→(x, y) 경로에 걸린 모기 한 마리를 잡습니다. */
  swat(x, y, previous = null) {
    if (this.state !== 'play') return false;
    const bx = x * PLAY_W, by = y * PLAY_H;
    const [ax, ay] = previous ? [previous[0] * PLAY_W, previous[1] * PLAY_H] : [bx, by];
    let chosen = null, nearest = Infinity;
    for (const bug of this.bugs) {
      const d = distanceToSegment(bug.x * PLAY_W, bug.y * PLAY_H, ax, ay, bx, by);
      const hitbox = bug.size + (previous ? 24 : 15); // 웹캠 추적이 잘 맞도록 넉넉한 판정
      if (d <= hitbox && d < nearest) { nearest = d; chosen = bug; }
    }
    if (!chosen) return false;
    this.bugs.splice(this.bugs.indexOf(chosen), 1);
    this.hits++; this.combo++;
    this.maxCombo = Math.max(this.combo, this.maxCombo);
    const base = { normal: 100, fast: 160, gold: 250 }[chosen.kind];
    const quick = chosen.age < 1.35 ? 50 : 0;
    const points = Math.floor((base + quick) * (1 + Math.min(10, this.combo - 1) * 0.15));
    this.score += points;
    this.events.push(['hit', chosen.x, chosen.y, points, chosen.kind]);
    return true;
  }

  update(dt) {
    dt = clamp(dt, 0, 0.1);
    this.events.length = 0;
    if (this.state === 'countdown') {
      this.countdown -= dt;
      if (this.countdown <= 0) { this.state = 'play'; this.spawn('normal'); this.spawnIn = 1.15; }
      return;
    }
    if (this.state !== 'play') return;

    this.elapsed += dt;
    this.left = Math.max(0, this.duration - this.elapsed);
    if (this.left <= 0) { this.finish("TIME'S UP!"); return; }

    this.spawnIn -= dt;
    if (this.spawnIn <= 0) {
      if (this.bugs.length < 5) this.spawn();
      this.spawnIn = this.uniform(1.15, 1.55) - Math.min(0.45, this.elapsed / 150);
    }

    for (const bug of [...this.bugs]) {
      bug.age += dt; bug.ttl -= dt;
      bug.x += (bug.vx + Math.sin(bug.age * 5.2 + bug.seed) * 0.020) * dt;
      bug.y += (bug.vy + Math.cos(bug.age * 6.4 + bug.seed) * 0.034) * dt;
      if (bug.x < 0.06 || bug.x > 0.94) { bug.vx *= -1; bug.x = clamp(bug.x, 0.06, 0.94); }
      if (bug.y < 0.09 || bug.y > 0.91) { bug.vy *= -1; bug.y = clamp(bug.y, 0.09, 0.91); }
      if (bug.ttl <= 0) {
        this.bugs.splice(this.bugs.indexOf(bug), 1);
        this.misses++; this.combo = 0; this.lives--;
        this.events.push(['miss', bug.x, bug.y, 0]);
      }
    }
    if (this.lives <= 0) this.finish('OUT OF LIVES');
  }
}
