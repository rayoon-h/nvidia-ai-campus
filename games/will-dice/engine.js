'use strict';
/* 회장님의 유언장 - 게임 엔진. 화면, 네트워크와 무관한 순수 규칙 */
const R = n => Math.floor(Math.random() * n);
const d6 = () => 1 + R(6);
const sum = a => a.reduce((x, y) => x + y, 0);
const CAP = 150, ACT1_ROUNDS = 3;

const CH = [
  { id: 'son', name: '장남', ini: '장', hp: 100, dice: 2, rule: '같은 눈이면 합 × 4 (김치 싸대기)', secrets: ['회사 돈을 횡령했다', '본부장 자리는 낙하산이다', '회장님 도장을 몰래 판 적이 있다'],
    atk: d => (d.length >= 2 && d.every(x => x === d[0])) ? { dmg: sum(d) * 4, note: '김치 싸대기!' } : { dmg: sum(d) } },
  { id: 'sis', name: '장녀', ini: '녀', hp: 80, dice: 2, rule: '맞을 때마다 주사위 +1 (최대 4개), 공격하면 초기화', secrets: ['전남편이 경쟁사 대표다', '지분을 이미 담보로 잡혔다', '네 번째 결혼을 준비 중이다'],
    atk: d => ({ dmg: sum(d) }) },
  { id: 'inlaw', name: '데릴사위', ini: '사', hp: 70, dice: 2, rule: '홀짝이 다르면 큰 눈만. 같으면 2개 더 굴려 조합 (두 쌍 50, 트리플 30, 올킬 75)', secrets: ['이혼 서류를 준비 중이다', '경쟁사에서 스카우트 제안을 받았다', '장인어른 험담을 일기에 적어 왔다'],
    atk: (d, c) => {
      if (d.length < 2) return { dmg: d[0] };
      if (d[0] % 2 !== d[1] % 2) return { dmg: Math.max(d[0], d[1]) };
      c.more(); c.more();
      const cnt = {}; d.forEach(x => cnt[x] = (cnt[x] || 0) + 1);
      const v = Object.values(cnt).sort((a, b) => b - a);
      if (v[0] >= 4) return { dmg: 75, note: '일격필살!' };
      if (v[0] === 3) return { dmg: 30, note: '트리플' };
      if (v[0] === 2 && v[1] === 2) return { dmg: 50, note: '두 쌍!' };
      return { dmg: sum(d), note: '한 번 더!' };
    } },
  { id: 'step', name: '새어머니', ini: '새', hp: 70, dice: 2, rule: '두 눈의 차 × 5. 6과 1이면 혼인신고서 (30 + 금고 20)', secrets: ['혼인신고를 하지 않았다', '회장님보다 변호사와 더 친하다', '나이를 다섯 살 속였다'],
    atk: d => {
      if (d.length < 2) return { dmg: d[0] };
      const mx = Math.max(...d), mn = Math.min(...d);
      if (mx === 6 && mn === 1) return { dmg: 30, vault: 20, note: '혼인신고서!' };
      if (mx === mn) return { dmg: sum(d) };
      return { dmg: (mx - mn) * 5 };
    } },
  { id: 'dil', name: '둘째 며느리', ini: '며', hp: 60, dice: 2, rule: '낮은 눈(1, 2)은 자동으로 다시 굴림. 합 4 이하면 눈물 연기로 받는 공격 무효', secrets: ['변호사와 대학 동기다', '눈물은 전부 안약이다', '시댁 단톡방을 캡처해 모아 왔다'],
    atk: (d, c) => {
      const i = d.indexOf(Math.min(...d));
      if (d[i] < 3) d[i] = c.re();
      const s = sum(d);
      return s <= 4 ? { dmg: s, tears: true, note: '눈물 연기' } : { dmg: s };
    } },
  { id: 'young', name: '막내딸', ini: '막', hp: 60, dice: 1, rule: '눈 × 3. 6이면 계속 굴림, 1이 나오면 도박 빚 −10', secrets: ['유학을 간 적이 없다', '등록금으로 코인을 샀다', '졸업장은 포토샵이다'],
    atk: (d, c) => {
      let n = 0;
      while (d[d.length - 1] === 6 && n < 4) { c.more(); n++; }
      const one = d.includes(1);
      return { dmg: sum(d) * 3, self: one ? 10 : 0, note: n ? '6! 계속 굴린다' : (one ? '도박 빚…' : '') };
    } },
  { id: 'hidden', name: '숨겨둔 자식', ini: '숨', hp: 50, dice: 3, rule: '6·6·6은 100, 1·1·1은 즉시 0. 모두 홀/짝이면 합 × 2, 연속이면 45, 그 외 최고 눈', secrets: ['사실 쌍둥이다', '유전자 검사를 한 번도 받지 않았다', '회장님 얼굴을 오늘 처음 봤다'],
    atk: d => {
      if (d.length !== 3) return { dmg: sum(d) };
      const a = d[0];
      if (d.every(x => x === a)) {
        if (a === 6) return { dmg: 100, note: '친자 확인 완료!' };
        if (a === 1) return { dmg: 0, selfKill: true, note: '유전자 불일치…' };
        if (a === 2 || a === 4) return { dmg: 0, self: 25, note: 'FAIL' };
        return { dmg: 25 };
      }
      if (d.every(x => x % 2 === a % 2)) return { dmg: sum(d) * 2 };
      const s = [...d].sort((x, y) => x - y);
      if (s[1] === s[0] + 1 && s[2] === s[1] + 1) return { dmg: 45, note: '연속!' };
      return { dmg: Math.max(...d) };
    } },
  { id: 'maid', name: '가정부', ini: '가', hp: 40, dice: 4, rule: '낮은 눈 2개의 합 × 2. 1이 3번 쌓이면 대상의 주사위 1개 영구 압수', secrets: ['모두의 비밀을 알고 있다', '금고 비밀번호를 안다', '사실 회장님의 첫사랑이다'],
    atk: d => { const s = [...d].sort((x, y) => x - y); return { dmg: (s[0] + (s[1] || 0)) * 2, ones: d.filter(x => x === 1).length }; } },
  { id: 'dog', name: '뭉치', ini: '뭉', hp: 30, dice: 1, rule: '눈 × 5. 멍.', secrets: ['유언장에 이름이 있다', '유언장을 한 번 물어뜯었다', '사실 옆집 개다'],
    atk: d => ({ dmg: d[0] * 5, note: '멍!' }) }
];
const ITEMS = {
  kim: { name: '김치', desc: '이번 공격 +10' },
  sec: { name: '출생의 비밀', desc: '대상 주사위 −1개' },
  dna: { name: '유전자 검사서', desc: '이번에 받는 공격 반사' }
};
/* 회장님의 심사 기준: 판마다 하나가 무작위로 정해진다 */
const CRIT = [
  { id: 'coward', title: '비겁한 놈이 제일 싫다', bad: '지분이 가장 적은 사람을 공격', good: '지분이 가장 많은 사람을 공격', tip: '약한 사람은 건드리지 말고, 제일 부자에게 덤비세요.' },
  { id: 'flatter', title: '제 밥그릇만 챙기는 놈이 제일 싫다', bad: '내 지분 채우기', good: '맞고소 (서로를 공격해 정면 승부)', tip: '지분 채우기는 참고, 나를 노리는 사람과 맞붙으세요.' },
  { id: 'gang', title: '떼로 덤비는 놈이 제일 싫다', bad: '둘 이상이 같은 사람을 공격 (가담자 전원)', good: '아무도 안 노리는 사람을 혼자 공격', tip: '남들이 안 칠 것 같은 사람을 고르세요.' },
  { id: 'back', title: '뒤통수치는 놈이 제일 싫다', bad: '아이템 사용, 나를 때린 적 없는 사람을 공격 (2라운드부터)', good: '나를 가장 많이 때린 원수를 공격', tip: '아이템은 넣어 두고, 맞은 만큼만 되갚으세요.' }
];
let G = null;

function newGame(list) {
  G = { vault: 100, round: 1, act: 1, gold: d6(), crit: CRIT[R(CRIT.length)], over: false, verdict: null,
    players: list.map((x, i) => { const ch = CH.find(c => c.id === x.ch); return { idx: i, ch, n: x.nick, secret: ch.secrets[R(ch.secrets.length)], hp: ch.hp, bot: !!x.bot, items: [], gw: 0, gwLog: [], from: {}, flags: {}, pick: {}, diceLost: 0, bonusDice: 0, ledger: 0, roll: null }; }) };
  return G;
}
const act = () => G.players.filter(p => !p.mourner);
const alive = () => act().filter(p => p.hp > 0);
function gain(p, n) { const g = Math.max(0, Math.min(n, CAP - p.hp)); p.hp += g; return g; }
function fromVault(p, n) { const g = Math.max(0, Math.min(n, G.vault, CAP - p.hp)); G.vault -= g; p.hp += g; return g; }
function nemesis(p) { let b = -1, m = 0; for (const k in p.from) if (p.from[k] > m) { m = p.from[k]; b = +k; } return b; }
/* 괘씸 점수 기록. 1막에서는 조용히 쌓이고, 마지막 한 판에서는 2배로 공개된다 */
function mark(p, n, why, ev, flat) {
  const v = (G.act === 2 && !flat) ? n * 2 : n;
  p.gw += v; p.gwLog.push({ r: G.act === 2 ? '마지막 판' : 'R' + G.round, why, v });
  if (G.act === 2) ev(`회장님: "${p.n}, ${why}." ${v > 0 ? '괘씸 +' + v : '기특 ' + v}`, v > 0 ? 'big' : 'good');
}

function rollFor(p) {
  const die = () => d6();
  const n = Math.max(1, p.ch.dice + p.bonusDice - p.diceLost - (p.flags.minus ? 1 : 0));
  const dice = []; for (let i = 0; i < n; i++) dice.push(die(i));
  const baseSum = sum(dice);
  const res = Object.assign({ dmg: 0, note: '', self: 0, selfKill: false, tears: false, vault: 0, ones: 0 },
    p.ch.atk(dice, { more: () => { const r = die(9); dice.push(r); return r; }, re: () => die(9) }));
  res.dice = dice; res.baseSum = baseSum;
  return res;
}

function botPick(p) {
  const others = alive().filter(o => o !== p);
  const pick = { action: 'atk', target: null, item: null };
  const nem = nemesis(p), c = G.crit.id;
  if (!others.length) { p.pick = { action: 'lob', target: null, item: null }; return; }
  if (G.act === 2 && R(100) < 65) {
    /* 마지막 판: 기준을 알게 된 봇은 대체로 얌전해진다 */
    const rich = [...others].sort((a, b) => b.hp - a.hp)[0];
    if (c === 'coward') pick.target = rich.idx;
    else if (c === 'back') { if (nem >= 0 && others.some(o => o.idx === nem)) pick.target = nem; else pick.action = 'lob'; }
    else pick.target = others[R(others.length)].idx;
    p.pick = pick; return;
  }
  if (p.hp < 30 && G.vault >= 10 && R(100) < 60) pick.action = 'lob';
  const hid = others.filter(o => !o.revealed);
  if (!p.expUsed && hid.length && pick.action === 'atk' && R(100) < 14) { p.pick = { action: 'exp', target: hid.sort((a, b) => b.hp - a.hp)[0].idx, item: null }; return; }
  const w = others.map(o => o.hp + (o.idx === nem ? 40 : 0) + 10);
  let r = R(sum(w) || 1), t = others[0];
  for (let i = 0; i < others.length; i++) { if (r < w[i]) { t = others[i]; break; } r -= w[i]; }
  pick.target = t.idx;
  if (p.items.length && R(100) < 50) pick.item = p.items[0];
  p.pick = pick;
}

function applyItems(ev) {
  for (const p of act()) {
    const it = p.pick.item; if (!it || !p.items.includes(it) || p.hp <= 0 || p.flags.cancel) continue;
    const t = typeof p.pick.target === 'number' ? G.players[p.pick.target] : null;
    if (it === 'sec' && (!t || t.mourner)) continue;
    if (it === 'kim' && p.pick.action !== 'atk') continue;
    p.items.splice(p.items.indexOf(it), 1);
    if (it === 'kim') { p.flags.kim = true; ev(`${p.n}, 김치를 집어 들었다. 이번 공격 +10.`); }
    if (it === 'sec') { t.flags.minus = true; ev(`${p.n}: ${t.n}의 출생의 비밀을 흘렸다. 주사위 −1개.`); }
    if (it === 'dna') { p.flags.reflect = true; ev(`${p.n}, 유전자 검사서를 꺼내 들었다.`); }
    if (G.crit.id === 'back') mark(p, 2, '아이템으로 뒤통수를 쳤다', ev);
  }
}
/* 비밀 폭로: 가장 먼저 판정된다. 당한 사람은 이번 라운드에 아무것도 못 한다 */
function exposures(ev) {
  const list = act().filter(p => p.hp > 0 && p.pick.action === 'exp' && !p.expUsed && typeof p.pick.target === 'number')
    .map(p => ({ a: p, t: G.players[p.pick.target] })).filter(k => !k.t.mourner && k.t.hp > 0 && !k.t.revealed && k.t !== k.a);
  for (const k of list) {
    k.a.expUsed = true; k.a.exposing = k.t.idx;
    if (k.t.pick.action !== 'exp' || !list.some(x => x.a === k.t)) k.t.flags.cancel = true;
    k.t.flags.shock = true;
  }
  for (const k of list) {
    if (!k.t.revealed) { k.t.revealed = true; ev(`뚜둥. ${k.a.n}의 폭로! ${k.t.n}의 비밀: "${k.t.secret}". ${k.t.n}, 충격으로 이번 라운드 참여 불가.`, 'big'); }
    else ev(`${k.a.n}도 ${k.t.n}의 비밀을 떠들었다.`);
    mark(k.a, 3, '남의 비밀을 폭로했다', ev);
  }
}
function doRolls(ev) {
  for (const p of act()) {
    p.roll = null;
    if (p.hp <= 0 || p.flags.cancel) continue;
    const r = p.roll = rollFor(p);
    if (r.dice.includes(G.gold)) { const g = fromVault(p, G.gold * 3); if (g) ev(`${p.n}, 조항 적중! 금고에서 +${g}.`); }
    if (r.baseSum === 7 && p.items.length < 2) { const k = Object.keys(ITEMS)[R(3)]; p.items.push(k); ev(`${p.n}, 합이 7! 아이템 "${ITEMS[k].name}" 획득.`); }
    if (r.vault) { const g = fromVault(p, r.vault); if (g) ev(`${p.n}: ${r.note} 금고에서 +${g}.`); }
    if (r.selfKill) { p.hp = 0; ev(`${p.n}: 1·1·1. ${r.note} 지분이 0이 됐다.`, 'big'); }
    else if (r.self) { p.hp = Math.max(0, p.hp - r.self); ev(`${p.n}: ${r.note} 스스로 −${r.self}.`); }
  }
}
function hit(a, t, dmg, ev) {
  if (dmg <= 0) { ev(`${a.n}의 공격은 빗나갔다.`); return; }
  if (t.roll && t.roll.tears) { ev(`${t.n}의 눈물 연기. ${a.n}의 고소장이 무효가 됐다.`); return; }
  let victim = t, gainer = a, reflected = false;
  if (t.flags.reflect) { t.flags.reflect = false; victim = a; gainer = t; reflected = true; }
  const actual = Math.min(dmg, victim.hp);
  victim.hp -= actual;
  const got = gain(gainer, Math.floor(actual / 2));
  G.vault += actual - got;
  victim.from[gainer.idx] = (victim.from[gainer.idx] || 0) + actual;
  if (victim.ch.id === 'sis') victim.bonusDice = Math.min(2, victim.bonusDice + 1);
  const note = a.roll && a.roll.note ? ` ${a.roll.note}` : '';
  if (reflected) ev(`유전자 검사서 반사! ${a.n}, 자기 고소장에 −${actual}.`, 'big');
  else ev(`${a.n} → ${t.n} 고소장!${note} 지분 ${actual} 증발.`, actual >= 20 ? 'big' : '');
  if (!reflected && a.ch.id === 'maid' && a.roll.ones) {
    a.ledger += a.roll.ones;
    if (a.ledger >= 3) { a.ledger -= 3; t.diceLost++; ev(`${a.n}의 비밀 장부 완성. ${t.n}의 주사위 1개 영구 압수.`, 'big'); }
  }
}
function familyAttacks(ev) {
  const c = G.crit.id;
  const atks = act().filter(p => p.roll && p.hp > 0 && p.pick.action === 'atk' && typeof p.pick.target === 'number').map(a => {
    const t = G.players[a.pick.target];
    if (a.ch.id === 'sis') a.bonusDice = 0;
    return { a, t, dmg: a.roll.dmg + (a.flags.kim ? 10 : 0) + (a.comeback ? 3 : 0) + (nemesis(a) === t.idx ? 5 : 0) + (a.ch.id === t.ch.id ? 5 : 0) };
  }).filter(k => !k.t.mourner && k.t.hp0 > 0);
  const cnt = {}; atks.forEach(k => cnt[k.t.idx] = (cnt[k.t.idx] || 0) + 1);
  for (const k of atks) {
    const { a, t } = k;
    if (c === 'coward' && G.minHp < G.maxHp) { if (t.hp0 === G.minHp) mark(a, 2, '지분 꼴찌를 때렸다', ev); else if (t.hp0 === G.maxHp) mark(a, -1, '지분 1위에게 덤볐다', ev); }
    if (c === 'gang') { if (cnt[t.idx] >= 2) mark(a, 2, '떼로 덤볐다', ev); else mark(a, -1, '혼자서 정정당당히 붙었다', ev); }
    if (c === 'back') { if (!a.from[t.idx]) { if (G.act === 2 || G.round > 1) mark(a, 2, '자기를 때린 적 없는 사람을 쳤다', ev); } else if (nemesis(a) === t.idx) mark(a, -1, '원수에게 정당하게 되갚았다', ev); }
  }
  for (const x of atks) for (const y of atks) {
    if (x.a.idx < y.a.idx && x.t === y.a && y.t === x.a) {
      if (c === 'flatter') { mark(x.a, -1, '맞고소로 정면 승부했다', ev); mark(y.a, -1, '맞고소로 정면 승부했다', ev); }
      if (x.dmg !== y.dmg) { const w = x.dmg > y.dmg ? x : y, l = w === x ? y : x; w.dmg *= 2; l.dmg = 0; ev(`맞고소! ${w.a.n}의 승리, 2배로 적중.`, 'big'); }
    }
  }
  for (const k of atks) if (k.a.hp > 0) { if (k.t.hp <= 0) ev(`${k.a.n}의 고소장은 허공을 갈랐다.`); else hit(k.a, k.t, k.dmg, ev); }
}
function mourners(ev) {
  for (const m of G.players.filter(p => p.mourner)) {
    const ts = alive(); if (!ts.length) return;
    const d = d6();
    if (G.act === 1 && d === 6) { m.mourner = false; m.hp = 10; ev(`${m.n}, 주사위 6! 호적에 복귀했다 (지분 10).`, 'big'); continue; }
    const t = ts[R(ts.length)]; const a = Math.min(d, Math.max(0, t.hp - 1));
    if (a) { t.hp -= a; ev(`누군가의 익명 제보. ${t.n} −${a}.`); }
  }
}
function eliminations(ev) {
  for (const p of act()) if (p.hp <= 0) {
    if (G.act === 1 && !p.comeback) { p.comeback = true; p.hp = 20; ev(`${p.n}, 호적에서 파였다… 그런데 점 하나 찍고 돌아왔다! (지분 20, 공격 +3)`, 'big'); }
    else { p.mourner = true; p.hp = 0; ev(`${p.n}, 호적에서 파였습니다.`, 'big'); }
  }
}
function computeVerdict() {
  const ps = G.players.filter(p => !p.mourner && p.hp > 0);
  const L = G.players.map(p => ({ idx: p.idx, before: p.hp, gw: p.gw, notes: [], after: p.hp, out: !!p.mourner || p.hp <= 0 }));
  if (!ps.length) return { lines: L, heir: -1 };
  const mx = Math.max(...ps.map(p => p.gw)), mn = Math.min(...ps.map(p => p.gw));
  if (mx > mn) {
    ps.filter(p => p.gw === mx && mx > 0).forEach(p => { const c = Math.floor(p.hp / 2); p.hp -= c; L[p.idx].notes.push(`괘씸 1위. "네 이놈!" 지분 절반 몰수 (−${c})`); });
    ps.filter(p => p.gw > 0 && p.gw < mx).forEach(p => { const c = Math.min(p.hp, p.gw * 5); p.hp -= c; L[p.idx].notes.push(`괘씸 ${p.gw}점 × 5 (−${c})`); });
  }
  const fair = ps.filter(p => p.gw === mn), share = Math.floor(G.vault / 3 / fair.length);
  fair.forEach(p => { p.hp += share; L[p.idx].notes.push(`페어플레이 1위. 금고의 3분의 1 (+${share})`); });
  G.vault -= share * fair.length;
  ps.forEach(p => { L[p.idx].after = p.hp; if (!L[p.idx].notes.length) L[p.idx].notes.push('흠잡을 데 없음'); });
  const heir = [...ps].sort((a, b) => b.hp - a.hp || a.gw - b.gw)[0].idx;
  return { lines: L, heir };
}
function stepRound() {
  const out = []; const ev = (t, k) => out.push({ t, k: k || '' });
  const al = alive(); G.players.forEach(p => p.hp0 = p.mourner ? 0 : p.hp);
  G.minHp = Math.min(...al.map(p => p.hp)); G.maxHp = Math.max(...al.map(p => p.hp));
  G.players.forEach(p => p.exposing = null);
  exposures(ev);
  applyItems(ev); doRolls(ev);
  for (const p of act()) if (p.roll && p.hp > 0 && p.pick.action === 'lob') {
    const g = fromVault(p, sum(p.roll.dice)); ev(g ? `${p.n}, 내 지분 채우기. 금고에서 +${g}.` : `${p.n}, 지분을 채우려 했지만 금고가 비었다.`);
    if (G.crit.id === 'flatter') mark(p, 2, '제 지분만 채웠다', ev);
  }
  for (const p of act()) if (p.roll && p.hp > 0 && p.exposing != null) {
    const t = G.players[p.exposing], a = Math.min(sum(p.roll.dice), t.hp);
    if (a > 0) { t.hp -= a; G.vault += a; t.from[p.idx] = (t.from[p.idx] || 0) + a; ev(`폭로의 여파. ${t.n} 지분 ${a} 증발 (전부 금고로).`, a >= 20 ? 'big' : ''); }
  }
  familyAttacks(ev); mourners(ev); eliminations(ev);
  const fee = Math.min(5, G.vault); G.vault -= fee; if (fee) ev(`변호사가 수임료로 ${fee}만큼 챙겼다.`);
  for (const p of G.players) p.flags = {};
  if (G.act === 2) { G.over = true; G.verdict = computeVerdict(); }
  else { G.round++; if (G.round > ACT1_ROUNDS) G.act = 1.5; else G.gold = d6(); }
  return out;
}
function startFinal() { G.act = 2; G.gold = d6(); }


function useGame(g) { G = g; }
/* 화면에 보여 줄 '이번 굴림' 요약 */
function summarize(picks, was) {
  G.players.forEach((p, i) => {
    if (!was[i]) return;
    const k = picks[i] || {}, r = p.roll, t = typeof k.target === 'number' ? k.target : null;
    p.last = !r ? { dice: [], kind: 'void' }
      : k.action === 'lob' ? { dice: r.dice, kind: 'lob', value: sum(r.dice) }
      : k.action === 'exp' ? { dice: r.dice, kind: 'exp', target: t, value: sum(r.dice) }
      : { dice: r.dice, kind: 'atk', target: t, value: r.dmg, note: r.note || '' };
  });
}
module.exports = { CH, ITEMS, CRIT, CAP, ACT1_ROUNDS, newGame, useGame, botPick, stepRound, startFinal, summarize, nemesis, alive, act, R, get G() { return G; } };
