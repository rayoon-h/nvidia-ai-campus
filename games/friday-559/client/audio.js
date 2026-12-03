// 효과음과 배경음악. 음원 파일 없이 Web Audio 로 합성한다.
let ac = null, master = null, bgmTimer = null, bgmStep = 0, bgmFast = false, bgmOn = false;
let volume = 0.7;
try { const v = parseFloat(localStorage.getItem('f559.vol')); if (v >= 0 && v <= 1) volume = v; } catch { /* 저장소를 못 쓰는 환경 */ }

export function unlock() {
  if (ac) { if (ac.state === 'suspended') ac.resume(); return; }
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return;
  ac = new AC(); master = ac.createGain(); master.gain.value = volume; master.connect(ac.destination);
}
export function getVolume() { return volume; }
export function setVolume(v) { volume = Math.max(0, Math.min(1, v)); if (master) master.gain.value = volume; try { localStorage.setItem('f559.vol', String(volume)); } catch { /* 무시 */ } }

function tone(freq, dur, type = 'sine', gain = 0.2, slide = 0, delay = 0) {
  if (!ac) return;
  const t = ac.currentTime + delay, o = ac.createOscillator(), g = ac.createGain();
  o.type = type; o.frequency.setValueAtTime(freq, t);
  if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(30, freq * slide), t + dur);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(gain, t + 0.008); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  o.connect(g); g.connect(master); o.start(t); o.stop(t + dur + 0.02);
}
function noise(dur, gain = 0.2, hp = 800, delay = 0) {
  if (!ac) return;
  const t = ac.currentTime + delay, len = Math.floor(ac.sampleRate * dur), buf = ac.createBuffer(1, len, ac.sampleRate), d = buf.getChannelData(0);
  for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / len);
  const s = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain();
  s.buffer = buf; f.type = 'highpass'; f.frequency.value = hp; g.gain.value = gain;
  s.connect(f); f.connect(g); g.connect(master); s.start(t);
}

let combo = 0, comboAt = 0;
const SCALE = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21];
export const sfx = {
  tick: () => tone(520, 0.05, 'triangle', 0.08),
  pad: (seat) => tone(300 * Math.pow(2, SCALE[seat % 10] / 12), 0.09, 'square', 0.1),
  smash: (counter) => { tone(counter ? 220 : 160, 0.22, 'sawtooth', 0.28, 0.4); noise(0.12, 0.25, 500); },
  swing: () => noise(0.06, 0.08, 2500),
  brk: () => { const now = performance.now(); combo = now - comboAt < 900 ? Math.min(combo + 1, 9) : 0; comboAt = now; noise(0.09, 0.16, 2200); tone(660 * Math.pow(2, SCALE[combo] / 12), 0.08, 'triangle', 0.12); },
  crack: () => noise(0.05, 0.12, 1500),
  boss: () => { tone(180, 0.18, 'sine', 0.3, 0.6); tone(240, 0.12, 'triangle', 0.15, 1.4, 0.05); },
  coffee: () => { noise(0.35, 0.3, 3000); tone(900, 0.3, 'triangle', 0.18, 0.3); },
  item: () => { tone(880, 0.08, 'square', 0.12); tone(1320, 0.14, 'square', 0.12, 0, 0.08); },
  trap: () => { tone(420, 0.1, 'square', 0.14); tone(320, 0.1, 'square', 0.14, 0, 0.1); tone(420, 0.1, 'square', 0.14, 0, 0.2); },
  goal: () => { noise(0.1, 0.35, 300); tone(196, 0.2, 'sawtooth', 0.22); tone(130, 0.35, 'sawtooth', 0.22, 0, 0.16); },
  out: () => { tone(260, 0.25, 'sawtooth', 0.24, 0.5); tone(120, 0.6, 'sawtooth', 0.24, 0.5, 0.2); noise(0.2, 0.3, 200, 0.2); },
  shield: () => { tone(1200, 0.12, 'sine', 0.2, 1.5); },
  shot: () => tone(980, 0.07, 'square', 0.07, 1.2),
  called: () => { tone(740, 0.09, 'square', 0.15); tone(988, 0.16, 'square', 0.15, 0, 0.09); },
  sudden: () => { for (let i = 0; i < 4; i++) { tone(640, 0.22, 'sawtooth', 0.18, 1.5, i * 0.26); } },
  bell: () => { for (let i = 0; i < 3; i++) { tone(1046, 0.9, 'sine', 0.25, 0, i * 0.35); tone(1568, 0.7, 'sine', 0.1, 0, i * 0.35); } },
  streak: () => { [523, 659, 784, 1046].forEach((f, i) => tone(f, 0.12, 'square', 0.14, 0, i * 0.07)); },
  count: () => tone(440, 0.12, 'square', 0.14),
  go: () => tone(880, 0.3, 'square', 0.16),
  win: () => { [523, 659, 784, 1046, 1318].forEach((f, i) => tone(f, 0.22, 'triangle', 0.2, 0, i * 0.12)); },
  lose: () => { [392, 349, 311, 262].forEach((f, i) => tone(f, 0.3, 'triangle', 0.18, 0, i * 0.2)); },
  stamp: () => { noise(0.08, 0.4, 200); tone(90, 0.15, 'sine', 0.4); },
  spin: () => tone(700 + Math.random() * 200, 0.03, 'square', 0.06),
  click: () => tone(600, 0.04, 'triangle', 0.08),
};

// 배경음악: 짧은 음을 차례로 울리는 단순한 반복. calm = 타이틀/대기실, 아니면 초조한 박자.
const BGM = { calm: [0, 7, 12, 7, 4, 7, 12, 16], tense: [0, 0, 12, 0, 3, 0, 10, 7] };
export function bgm(mode, fast = false) {
  bgmFast = fast;
  if (bgmOn === mode) return;
  bgmOn = mode; bgmStep = 0;
  if (bgmTimer) { clearTimeout(bgmTimer); bgmTimer = null; }
  if (!mode) return;
  const loop = () => {
    if (!bgmOn) return;
    const pat = BGM[bgmOn], calm = bgmOn === 'calm', base = calm ? 196 : 110;
    const note = pat[bgmStep % pat.length] + (Math.floor(bgmStep / 16) % 2 ? (calm ? 5 : 3) : 0);
    if (ac && ac.state === 'running') {
      tone(base * Math.pow(2, note / 12), calm ? 0.5 : 0.14, calm ? 'sine' : 'square', calm ? 0.05 : 0.045);
      if (!calm && bgmStep % 4 === 0) noise(0.04, 0.05, 5000);
    }
    bgmStep++;
    bgmTimer = setTimeout(loop, calm ? 420 : bgmFast ? 125 : 190);
  };
  loop();
}
