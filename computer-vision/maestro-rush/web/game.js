// MAESTRO RUSH 게임 규칙 — maestro_rush.py의 ScoreGame을 그대로 옮긴 것 (화면·카메라와 무관)
export const SECTIONS = ['STRINGS', 'BRASS', 'TUTTI', 'SILENCE'];
export const DIFFICULTIES = { EASY: [96, 24, 0.36], CLASSIC: [112, 28, 0.30], MAESTRO: [128, 32, 0.245] };
export const HARMONY = [[62, [0, 3, 7]], [58, [0, 4, 7]], [65, [0, 4, 7]], [60, [0, 4, 7]],
  [55, [0, 3, 7]], [58, [0, 4, 7]], [60, [0, 4, 7]], [62, [0, 3, 7]]];
export const MELODY = [74, 77, 81, 79, 77, 74, 72, 74, 75, 79, 82, 79, 77, 75, 74, 72,
  74, 77, 81, 84, 82, 79, 77, 74, 72, 74, 77, 79, 81, 77, 74, 74];
export const COLORS = {
  IVORY: [244, 236, 220], MUTED: [174, 155, 153], GOLD: [251, 197, 103], ROSE: [250, 115, 135],
  AZURE: [109, 216, 232], MINT: [141, 235, 174], PURPLE: [193, 147, 248],
};
export const SECTION_COLORS = { STRINGS: COLORS.GOLD, BRASS: COLORS.ROSE, TUTTI: COLORS.AZURE, SILENCE: COLORS.PURPLE };

export const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

/** 시드 고정 난수 (같은 난이도면 항상 같은 악보) */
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

function weightedChoice(rng, items, weights) {
  const total = weights.reduce((a, b) => a + b, 0);
  let r = rng() * total;
  for (let i = 0; i < items.length; i++) { r -= weights[i]; if (r < 0) return items[i]; }
  return items[items.length - 1];
}

const storage = {
  get() { try { return parseInt(localStorage.getItem('maestro-rush-best') || '0', 10) || 0; } catch { return 0; } },
  set(v) { try { localStorage.setItem('maestro-rush-best', String(v)); } catch { /* 저장 불가 환경 */ } },
};

export class ScoreGame {
  constructor(difficulty = 'CLASSIC', { best } = {}) {
    this.difficulty = difficulty;
    this.best = best ?? storage.get();
    this.restart('MENU');
  }

  restart(state = 'COUNTDOWN') {
    [this.bpm, this.bars, this.window] = DIFFICULTIES[this.difficulty];
    this.beatSeconds = 60 / this.bpm;
    this.duration = this.bars * 4 * this.beatSeconds;
    this.cues = this.generateCues();
    this.state = state;
    this.countdown = 3.15;
    this.elapsed = 0;
    this.score = 0; this.combo = 0; this.maxCombo = 0;
    this.perfect = 0; this.great = 0; this.good = 0; this.misses = 0;
    this.audience = 55;
    this.lastBeat = -1;
    this.prevControl = null;
    this.feedback = ''; this.feedbackColor = COLORS.GOLD; this.feedbackLeft = 0;
    this.lastHitKind = null; this.pulseLeft = 0;
    this.events = [];
  }

  generateCues() {
    const rng = seeded(8241 + Object.keys(DIFFICULTIES).indexOf(this.difficulty) * 113);
    const cues = [];
    let prev = null;
    // 네 박자 인트로 뒤부터 두 박자마다 지시 하나
    for (let n = 0, beat = 4; beat < this.bars * 4 - 1; n++, beat += 2) {
      const choices = SECTIONS.filter((s) => s !== prev);
      const weights = choices.map((s) => (s === 'STRINGS' || s === 'BRASS' ? 3 : s === 'TUTTI' ? 2.8 : 1));
      const kind = weightedChoice(rng, choices, weights);
      prev = kind;
      cues.push({ number: n, time: beat * this.beatSeconds, kind, note: MELODY[n % MELODY.length],
        bar: Math.floor(beat / 4), judged: false, result: '' });
    }
    return cues;
  }

  get total() { return this.cues.length; }
  get hits() { return this.perfect + this.great + this.good; }
  get accuracy() { return Math.round(100 * this.hits / Math.max(1, this.hits + this.misses)); }
  get grade() {
    const acc = this.hits / Math.max(1, this.total);
    if (acc >= 0.94 && this.perfect >= this.total * 0.48) return 'S';
    if (acc >= 0.84) return 'A';
    if (acc >= 0.67) return 'B';
    if (acc >= 0.43) return 'C';
    return 'D';
  }
  nextCue() { return this.cues.find((c) => !c.judged) || null; }
  start() { this.restart('COUNTDOWN'); }
  togglePause() {
    if (this.state === 'PLAY') this.state = 'PAUSE';
    else if (this.state === 'PAUSE') this.state = 'PLAY';
  }

  hit(cue, offset, changed) {
    const d = Math.abs(offset);
    let rating, pts, color;
    if (changed && d <= 0.11) { [rating, pts, color] = ['PERFECT', 250, COLORS.GOLD]; this.perfect++; }
    else if (changed && d <= 0.22) { [rating, pts, color] = ['GREAT', 180, COLORS.MINT]; this.great++; }
    else { [rating, pts, color] = ['GOOD', 115, COLORS.AZURE]; this.good++; }
    this.combo++;
    this.maxCombo = Math.max(this.maxCombo, this.combo);
    let mult = Math.min(2.5, 1 + Math.floor(this.combo / 5) * 0.15);
    const finale = (cue.number + 1) % 8 === 0;
    if (finale) mult *= 2; // 여덟 번째 지시마다 골든 피날레
    this.score += Math.floor(pts * mult);
    this.audience = clamp(this.audience + (rating === 'GOOD' ? 2 : 3.2), 0, 100);
    cue.judged = true; cue.result = rating;
    this.feedback = rating + (finale ? '  ×2 FINALE!' : '');
    this.feedbackColor = color; this.feedbackLeft = 0.75;
    this.lastHitKind = cue.kind; this.pulseLeft = 0.65;
    this.events.push(['hit', cue]);
  }

  miss(cue) {
    cue.judged = true; cue.result = 'MISS';
    this.misses++; this.combo = 0;
    this.audience = clamp(this.audience - 6.5, 0, 100);
    this.feedback = 'MISSED CUE'; this.feedbackColor = COLORS.ROSE; this.feedbackLeft = 0.55;
    this.events.push(['miss', cue]);
  }

  finish() {
    if (this.state === 'OVER') return;
    this.state = 'OVER';
    if (this.score > this.best) { this.best = this.score; storage.set(this.best); }
    this.events.push(['finish', null]);
  }

  update(dt, control) {
    this.events = [];
    dt = clamp(dt, 0, 0.1);
    if (this.state === 'COUNTDOWN') {
      this.countdown -= dt;
      if (this.countdown <= 0) { this.state = 'PLAY'; this.countdown = 0; this.events.push(['start', null]); }
      this.prevControl = control;
      return this.events;
    }
    if (this.state !== 'PLAY') return this.events;

    this.elapsed += dt;
    this.feedbackLeft = Math.max(0, this.feedbackLeft - dt);
    this.pulseLeft = Math.max(0, this.pulseLeft - dt);
    const currentBeat = Math.min(this.bars * 4 - 1, Math.floor(this.elapsed / this.beatSeconds));
    if (currentBeat > this.lastBeat) {
      for (let b = this.lastBeat + 1; b <= currentBeat; b++) this.events.push(['beat', b]);
      this.lastBeat = currentBeat;
    }
    const changed = control != null && control !== this.prevControl;
    for (const cue of this.cues) {
      if (cue.judged) continue;
      const delta = this.elapsed - cue.time;
      if (delta > this.window) { this.miss(cue); continue; }
      if (delta < -this.window) break;
      // 박자 근처에서 동작을 '바꾸면' GREAT/PERFECT, 미리 들고 있으면 박자에 GOOD
      if (control === cue.kind && (changed || delta >= 0)) this.hit(cue, delta, changed);
      break; // 한 동작으로 여러 지시를 맞히지 않음
    }
    this.prevControl = control;
    if (this.elapsed >= this.duration + 0.55) {
      for (const c of this.cues) if (!c.judged) this.miss(c);
      this.finish();
    }
    return this.events;
  }
}

/** 관절 좌표 → 지휘 동작. maestro_rush.py PoseWorker와 같은 규칙.
 *  joints: {5,6,9,10: {x,y,v}} (0..1, 원본 영상 기준), w/h: 영상 크기 */
export function gestureFromJoints(joints, w, h, minVis = 0.5) {
  if (!joints) return null;
  const need = [5, 6, 9, 10];
  if (!need.every((k) => joints[k] && joints[k].v >= minVis)) return null;
  // Python 버전은 가로 480픽셀 기준이라, 같은 크기로 환산해서 같은 임계값을 씁니다.
  const sx = 480, sy = 480 * h / w;
  const P = (k) => [joints[k].x * sx, joints[k].y * sy];
  const [l, r, lw, rw] = need.map(P);
  const sw = Math.max(35, Math.hypot(l[0] - r[0], l[1] - r[1]));
  const margin = Math.max(18, sw * 0.24);
  const left = lw[1] < l[1] - margin;
  const right = rw[1] < r[1] - margin;
  return left && right ? 'TUTTI' : left ? 'STRINGS' : right ? 'BRASS' : 'SILENCE';
}
