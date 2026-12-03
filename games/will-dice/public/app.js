'use strict';
/* 회장님의 유언장 - 브라우저 화면. 규칙 판정은 전부 서버가 하고, 여기서는 받은 상태를 그리기만 한다 */
(function () {
  const $ = id => document.getElementById(id);
  const SEAT = ['#D4AF5A', '#9CC7E8', '#E8B9D0', '#A9D6A0', '#E3A27A', '#C9B8F0'];
  const ITEMS = { kim: ['김치', '이번 공격 +10'], sec: ['출생의 비밀', '대상 주사위 −1개'], dna: ['유전자 검사서', '이번에 받는 공격 반사'] };
  const PIPS = { 1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8] };
  const die = (n, cls) => `<span class="die ${cls || ''}" role="img" aria-label="주사위 ${n}">${[0, 1, 2, 3, 4, 5, 6, 7, 8].map(i => `<i class="${(PIPS[n] || []).includes(i) ? 'on' : ''}"></i>`).join('')}</span>`;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  let S = null, ME = null, es = null;
  const U = { target: null, action: null, item: null, rid: -1, selKey: '', count: 0, tick: null, twist: '', lobbyBuilt: false, banner: '', playing: false };
  const role = id => (S.roles.find(r => r.id === id) || {});
  const me = () => S.players.find(p => p.seat === S.you);
  const bySeat = seat => S.players.find(p => p.seat === seat);
  const save = () => { try { sessionStorage.setItem('will-dice', JSON.stringify(ME)); } catch (e) { /* 저장 불가 환경 */ } };
  const load = () => { try { return JSON.parse(sessionStorage.getItem('will-dice')); } catch (e) { return null; } };

  async function post(path, body) {
    try { const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) }); return await r.json(); }
    catch (e) { return { error: '서버에 연결할 수 없습니다.' }; }
  }
  async function act(type, extra) { const r = await post('/api/act', Object.assign({ code: ME.code, token: ME.token, type }, extra)); if (r.error) notice(r.error); return r; }
  function notice(t) { const h = $('lhint'); if (h) h.textContent = t; else sysMsg(t, 'big'); }

  /* ---------- 채팅 ---------- */
  function addMsg(html, cls) { const d = document.createElement('div'); d.className = cls; d.innerHTML = html; $('chatlog').appendChild(d); $('chatlog').scrollTop = 1e6; return d; }
  function sysMsg(t, k) { const d = addMsg('', 'sys ' + (k === 'log' ? '' : (k || ''))); d.textContent = t; }
  function showChat(c) {
    if (c.seat < 0) return sysMsg(c.text, c.kind);
    const mine = S && c.seat === S.you; const d = addMsg(mine ? '<span></span>' : '<b></b><span></span>', 'msg' + (mine ? ' me' : ''));
    if (!mine) { const b = d.querySelector('b'); b.textContent = c.nick; b.style.color = SEAT[c.seat % 6]; }
    d.querySelector('span').textContent = c.text;
  }
  $('chatform').onsubmit = e => { e.preventDefault(); const v = $('chatin').value.trim(); if (!v || !ME) return; $('chatin').value = ''; act('chat', { text: v }); };
  function setQuick(a) { $('quick').innerHTML = a.map(t => `<button class="item" style="flex:1;border-color:var(--line);font-weight:400" data-q="${t}">${t}</button>`).join(''); $('quick').querySelectorAll('[data-q]').forEach(b => b.onclick = () => act('chat', { text: b.dataset.q })); }

  /* ---------- 입장 전 화면 ---------- */
  function full(html) { $('battle').hidden = true; $('chat').hidden = true; $('overlay').hidden = true; $('screen').hidden = false; $('app').classList.remove('final'); $('screen').innerHTML = html; }
  function opening() {
    full(`<div style="min-height:100%;display:flex;align-items:center;gap:48px;padding:40px 56px">
<div style="width:260px;flex-shrink:0;display:flex;flex-direction:column;gap:18px">
<div style="font-size:13px;color:var(--mute);letter-spacing:3px">제1화</div>
<h1 class="serif" style="margin:0;font-size:48px;line-height:1.25;color:var(--gold)">회장님의<br>유언장</h1>
<div style="font-size:15px;line-height:1.7;color:var(--mute)">장례식장 VIP실, 밤 11시.<br>가족이 모두 모이자 변호사가 봉투를 뜯는다.</div></div>
<div class="serif" style="flex:1;min-width:0;background:#EDE6D6;color:#2A2219;border-radius:4px;padding:44px 52px;display:flex;flex-direction:column;gap:22px;transform:rotate(-1deg);box-shadow:0 24px 60px rgba(0,0,0,.6);font-weight:700">
<div style="text-align:center;font-weight:800;font-size:36px;letter-spacing:24px;padding-left:24px">유언장</div>
<div style="height:2px;background:#2A2219"></div>
<p style="margin:0;font-size:21px;line-height:1.9">내 자식들은 평생 공평을 모르고 살았다.<br>그러니 내 지분은 하늘이 정하게 하라.</p>
<p style="margin:0;font-weight:800;font-size:28px;line-height:1.6;color:#9E1F17">주사위를 굴려, 나온 눈대로<br>공평하게 나눠 가져라.</p>
<p style="margin:0;font-size:21px;line-height:1.9">집행은 변 변호사에게 맡긴다.</p>
<div style="display:flex;align-items:center;justify-content:flex-end;gap:14px;margin-top:8px"><span style="font-weight:800;font-size:22px">회장</span><span style="width:58px;height:58px;border:3px solid #9E1F17;border-radius:50%;color:#9E1F17;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:24px;transform:rotate(8deg)">印</span></div></div>
<div style="width:270px;flex-shrink:0;display:flex;flex-direction:column;gap:18px">
<div style="background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px"><div style="font-size:12px;color:var(--mute);letter-spacing:2px;margin-bottom:8px">유언 집행인 · 변 변호사</div><div class="serif" style="font-size:17px;line-height:1.6;font-weight:700">"참고로, 유언장에는 아직 읽지 않은 조항이 남아 있습니다."</div></div>
<div style="display:flex;align-items:center;gap:12px"><span style="transform:rotate(-8deg)">${die(6, 'gold')}</span><span style="transform:rotate(10deg)">${die(1)}</span><span style="font-size:13px;color:var(--mute);line-height:1.5">변호사가 탁자에<br>주사위를 내려놓는다</span></div>
<button class="cta" id="go">주사위를 집어 든다</button>
<div style="font-size:12px;color:var(--mute)">다음: 게임 방법 → 방 만들기 또는 입장</div></div></div>`);
    $('go').onclick = howto;
  }
  function howto() {
    full(`<div class="wrap">
<div style="font-size:13px;color:var(--mute);letter-spacing:3px">게임 방법</div>
<h1 class="serif" style="margin:6px 0 14px;font-size:38px;color:var(--gold)">회장님의 유언장</h1>
<div class="tut">
<div class="box"><h3>목표</h3>지분이 곧 체력입니다. 남의 지분을 뺏고 내 지분을 지키세요. 지분은 최대 150입니다.<br><b>3라운드</b>가 끝나면 변호사가 유언장의 <b>마지막 조항</b>을 개봉합니다.</div>
<div class="box"><h3>한 라운드 (전원 동시)</h3><ol><li>상대 카드를 눌러 <b>대상</b>을 고릅니다.</li><li><b>행동</b>: 공격, 내 지분 채우기, 비밀 폭로 중 하나를 누릅니다.</li><li><b>주사위</b>: 빛나는 주사위 칸을 <b>꾹 눌렀다 떼면</b> 굴러갑니다.</li></ol>모두 던지면 바로 판정합니다. 시간 안에 안 하면 자동으로 진행됩니다.</div>
<div class="box"><h3>세 가지 행동 (모두 주사위를 굴림)</h3><ul><li><b style="color:#F4A79F">공격</b>: 굴린 값만큼 상대 지분을 깎습니다. 절반은 내가 갖고 절반은 금고로.</li><li><b style="color:var(--gold)">내 지분 채우기 (수비)</b>: 주사위 합만큼 금고에서 내 지분으로 가져옵니다.</li><li><b style="color:#B79AE8">비밀 폭로</b>: 상대의 비밀을 터뜨립니다. 오른쪽 아래 칸 참고.</li></ul></div>
<div class="box"><h3>변호사와 금고</h3><ul><li><b>조항 주사위</b>(금색)와 같은 눈이 내 주사위에 있으면 금고에서 눈 × 3.</li><li>변호사는 라운드마다 수임료 5를 떼어 갑니다.</li></ul></div>
<div class="box"><h3>비밀 폭로 (한 판에 딱 한 번)</h3>모두 <b>비밀 하나</b>를 숨긴 채 시작합니다.<ul><li>폭로당한 사람은 <b>그 라운드에 아무것도 못 합니다.</b> 고른 행동이 통째로 무효가 됩니다.</li><li>폭로한 사람의 주사위 합만큼 상대 지분도 깎입니다(전부 금고로).</li><li>누구나 <b>한 판에 한 번</b>만 쓸 수 있고, 이미 폭로된 사람에게는 못 씁니다.</li></ul></div>
<div class="box"><h3>그 밖의 규칙</h3><ul><li><b>맞고소</b>: 서로 공격하면 높은 쪽만 2배.</li><li><b>원수</b>(나를 가장 많이 때린 사람)나 <b>같은 역할</b>을 치면 +5.</li><li>처음 굴린 눈의 합이 <b>7</b>이면 아이템 1개(김치, 출생의 비밀, 유전자 검사서).</li><li>지분이 0이 되면 <b>점 찍고 한 번 복귀</b>(지분 20). 또 0이 되면 호적에서 파입니다.</li></ul></div>
</div>
<div style="display:flex;align-items:center;gap:18px;margin-top:18px"><button class="cta" id="go2">이해했어요</button><span style="font-size:13px;color:var(--mute)">역할마다 주사위 개수와 눈금 해석이 다릅니다. 한 판 약 3분.</span></div></div>`);
    $('go2').onclick = home;
  }
  function home(msg) {
    const q = new URLSearchParams(location.search).get('room') || '';
    full(`<div class="wrap" style="max-width:720px;padding-top:80px"><div style="font-size:13px;color:var(--mute);letter-spacing:3px">입장</div>
<h1 class="serif" style="margin:6px 0 24px;font-size:34px">방을 만들거나, 코드로 들어가세요</h1>
<div style="display:flex;gap:16px;flex-wrap:wrap">
<div class="box" style="flex:1;min-width:260px"><h3>새 방 만들기</h3><p style="margin:0 0 14px">방을 만들면 4글자 코드가 나옵니다. 같이 할 사람에게 알려 주세요.</p><button class="cta" id="mk">방 만들기</button></div>
<div class="box" style="flex:1;min-width:260px"><h3>코드로 입장</h3><label style="display:block;font-size:13px;color:var(--mute);margin-bottom:6px" for="code">방 코드 (4글자)</label><div style="display:flex;gap:8px"><input class="field" id="code" maxlength="4" autocomplete="off" value="${esc(q)}" style="width:130px;text-transform:uppercase;letter-spacing:4px"><button class="cta" id="jn" style="height:48px;font-size:16px;padding:0 22px">입장</button></div></div></div>
<div class="err" id="herr" style="margin-top:14px">${esc(msg || '')}</div></div>`);
    $('mk').onclick = async () => { const r = await post('/api/create'); if (r.error) return $('herr').textContent = r.error; enter(r); };
    $('jn').onclick = async () => { const r = await post('/api/join', { code: $('code').value.trim().toUpperCase() }); if (r.error) return $('herr').textContent = r.error; enter(r); };
    $('code').onkeydown = e => { if (e.key === 'Enter') $('jn').click(); };
  }
  function enter(r) {
    ME = { code: r.code, token: r.token }; save();
    try { history.replaceState(null, '', '?room=' + r.code); } catch (e) { /* 주소 변경 불가 환경 */ }
    $('chatlog').innerHTML = ''; U.lobbyBuilt = false; S = null;
    if (es) es.close();
    es = new EventSource(`/api/events?code=${r.code}&token=${r.token}`);
    es.addEventListener('state', e => { S = JSON.parse(e.data); route(); });
    es.addEventListener('chat', e => showChat(JSON.parse(e.data)));
    es.addEventListener('history', e => { $('chatlog').innerHTML = ''; JSON.parse(e.data).forEach(showChat); });
    es.onerror = () => { if (es.readyState === 2) { es = null; ME = null; try { sessionStorage.removeItem('will-dice'); } catch (e) { /* 무시 */ } home('방과의 연결이 끊겼습니다. 다시 입장해 주세요.'); } };
  }

  /* ---------- 상태에 따라 화면 고르기 ---------- */
  function route() {
    $('chat').hidden = false;
    if (S.phase === 'lobby') { U.rid = -1; U.twist = ''; U.target = null; $('overlay').hidden = true; $('battle').hidden = true; $('app').classList.remove('final'); return lobby(); }
    U.lobbyBuilt = false; $('screen').hidden = true; $('battle').hidden = false;
    if (S.step === 'select') {
      const key = S.phase + S.round + ':' + S.rid;
      if (U.selKey !== key) {
        U.selKey = key; U.banner = ''; $('overlay').hidden = true;
        const p = me().pick; U.action = p ? p.action : null; U.item = p ? p.item : null; if (p && p.target != null) U.target = p.target;
        const t = U.target != null && bySeat(U.target); if (!t || t.mourner || t.hp <= 0) U.target = null;
        countdown(Math.ceil(S.left / 1000));
        setQuick(['뚜둥', '동맹하자', '호적 파!']);
      }
    }
    render();
    if (S.step === 'reveal' && U.rid !== S.rid) { U.rid = S.rid; clearInterval(U.tick); play(S.events); }
    if (S.phase === 'twist' && U.twist !== S.code + S.rid) { U.twist = S.code + S.rid; twist(); }
    if (S.phase === 'verdict') verdict();
  }
  function countdown(n) {
    clearInterval(U.tick); U.count = n;
    U.tick = setInterval(() => { U.count = Math.max(0, U.count - 1); const t = $('timer'); if (t && S.step === 'select') t.textContent = U.count; }, 1000);
  }

  /* ---------- 대기실: 시간제한 없음 ---------- */
  function lobby() {
    const mine = S.members.find(m => m.seat === S.you), isHost = S.host === S.you;
    if (!U.lobbyBuilt) {
      U.lobbyBuilt = true; $('screen').hidden = false; setQuick(['빨리 골라라', '나 장남 할래', '다들 준비됐어?']);
      const link = location.origin + location.pathname + '?room=' + S.code;
      $('screen').innerHTML = `<div class="wrap" style="padding:22px 28px">
<div style="display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap"><div><div style="font-size:13px;color:var(--mute);letter-spacing:3px">대기실 · 시간제한 없음</div>
<h1 class="serif" style="margin:4px 0 0;font-size:28px">닉네임과 역할을 정하세요</h1></div>
<div style="text-align:right"><div style="font-size:13px;color:var(--mute)">방 코드</div><div class="serif" style="font-size:34px;color:var(--gold);letter-spacing:6px">${esc(S.code)}</div><button class="mini" id="copy">초대 링크 복사</button><div style="font-size:12px;color:var(--mute);margin-top:4px">${esc(link)}</div></div></div>
<div style="display:flex;gap:12px;align-items:flex-end;margin:12px 0;flex-wrap:wrap">
<label style="display:flex;flex-direction:column;gap:6px;font-size:13px;color:var(--mute)">닉네임 (2~8자)<input class="field" id="nick" maxlength="8" autocomplete="off" placeholder="예: 감자튀김" style="width:220px"></label>
<button class="cta" id="ready" style="height:48px;font-size:16px"></button>
<span class="err" id="lhint" style="padding-bottom:12px"></span></div>
<div id="plist" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px"></div>
<div class="pick">${S.roles.map(c => `<button class="pcard" data-ch="${c.id}"><span class="av">${c.ini}</span><span><span class="serif" style="font-size:18px;display:block">${c.name}</span><span style="font-size:12px;color:var(--gold);display:block;margin:2px 0">지분 ${c.hp} · 주사위 ${c.dice}개</span><span style="font-size:12px;line-height:1.5;display:block">${c.rule}</span></span></button>`).join('')}</div>
<div style="font-size:13px;color:var(--mute);margin-top:10px">역할은 닉네임과 별개이고, 다른 사람과 같은 역할을 골라도 됩니다. 4명보다 적으면 AI 가족이 빈자리를 채웁니다.</div></div>`;
      $('nick').value = mine.nick || '';
      let deb; $('nick').oninput = () => { clearTimeout(deb); deb = setTimeout(() => { $('lhint').textContent = ''; act('profile', { nick: $('nick').value.trim() }); }, 250); };
      $('screen').querySelectorAll('[data-ch]').forEach(b => b.onclick = () => act('profile', { ch: b.dataset.ch }));
      $('copy').onclick = () => { try { navigator.clipboard.writeText(link).then(() => { $('copy').textContent = '복사됨'; }, () => { }); } catch (e) { /* 복사 불가 환경: 링크가 화면에 보인다 */ } };
      $('ready').onclick = () => { const m = S.members.find(x => x.seat === S.you); if (S.host === S.you) act('start'); else act('ready', { ready: !m.ready }); };
    }
    $('screen').querySelectorAll('.pcard').forEach(x => x.classList.toggle('on', x.dataset.ch === mine.ch));
    $('plist').innerHTML = S.members.map(m => `<span class="chip" style="border-color:${SEAT[m.seat % 6]}"><b style="color:${SEAT[m.seat % 6]}">${esc(m.nick || '(이름 없음)')}${m.seat === S.you ? ' (나)' : ''}</b>${m.ch ? role(m.ch).name : '고르는 중…'}<span class="wait ${m.seat === S.host || m.ready ? 'ok' : ''}">${m.seat === S.host ? '방장' : m.ready ? '준비 완료' : '준비 중'}</span></span>`).join('');
    const okMe = (mine.nick || '').length >= 2 && mine.ch, others = S.members.filter(m => m.seat !== S.you);
    const b = $('ready');
    if (isHost) { b.textContent = '게임 시작'; b.disabled = !okMe || others.some(m => !m.ready); if (!$('lhint').textContent && okMe && others.some(m => !m.ready)) $('lhint').textContent = '모두 준비하면 시작할 수 있습니다.'; else if (okMe && !others.some(m => !m.ready)) $('lhint').textContent = ''; }
    else { b.textContent = mine.ready ? '준비 취소' : '준비 완료'; b.disabled = !okMe; }
  }

  /* ---------- 전투 화면 ---------- */
  const critCard = dbl => { const c = S.crit, k = dbl ? 2 : 1; return `<div class="crit"><div style="font-size:12px;color:var(--pink);letter-spacing:2px">이번 판 회장님의 기준</div><div class="serif" style="font-size:22px;margin:2px 0 6px">"${c.title}"</div><div><b style="color:var(--pink)">괘씸 +${2 * k}</b> · ${c.bad}</div><div><b style="color:var(--blue)">기특 −${k}</b> · ${c.good}</div><div><b style="color:var(--pink)">괘씸 +${3 * k}</b> · 남의 비밀을 폭로 (어느 판이든 항상)</div><div style="color:var(--gold);margin-top:4px">한 줄 요약: ${c.tip}</div></div>`; };
  function lastText(l) {
    const t = l.target != null && bySeat(l.target) ? esc(bySeat(l.target).nick) : '?';
    if (l.kind === 'void') return ['폭로당해 참여 불가', 'var(--mute)'];
    if (l.kind === 'lob') return ['지분 채우기 · 합 ' + l.value, 'var(--gold)'];
    if (l.kind === 'exp') return [`비밀 폭로 → ${t} · ${l.value}`, '#B79AE8'];
    return [`공격 → ${t} · ${l.value}${l.note ? ' ' + esc(l.note) : ''}`, 'var(--pink)'];
  }
  function render() {
    const fin = S.phase === 'final' || S.phase === 'verdict', m = me(), reveal = S.step !== 'select';
    const active = !m.mourner && m.hp > 0;
    const ph = reveal ? 'reveal' : !active ? 'watch' : m.thrown ? 'wait' : U.action ? 'roll' : 'select';
    $('app').classList.toggle('final', fin || S.phase === 'twist');
    $('top').innerHTML = `<div style="display:flex;align-items:baseline;gap:12px"><span class="serif" style="font-size:21px;color:${fin ? '#F0685C' : 'var(--gold)'}">${fin ? '마지막 한 판 · 회장님이 지켜본다' : '1막 · 상속 전쟁'}</span><span style="font-size:14px;color:var(--mute)">${fin ? '이번 판 괘씸·기특 2배' : 'ROUND ' + Math.min(reveal ? S.round - 1 : S.round, S.rounds) + ' / ' + S.rounds} · 방 ${esc(S.code)}</span></div>
<div style="display:flex;align-items:center;gap:10px"><span style="font-size:13px;color:var(--mute)">${reveal ? '판정 중' : ph === 'wait' ? '다른 사람을 기다리는 중' : '자동 진행까지'}</span><span class="serif" id="timer" style="font-size:28px;width:40px;text-align:center">${reveal ? '–' : U.count}</span></div>
<div style="font-size:13px;color:var(--mute)">금고 <b style="color:var(--gold);font-size:18px">${S.vault}</b></div>`;
    const canPick = (ph === 'select' || ph === 'roll');
    const others = S.players.filter(p => p.seat !== S.you);
    const cards = others.map(p => {
      const r = role(p.ch), nem = S.nem === p.seat && !p.mourner, twin = p.ch === m.ch && !p.mourner;
      const st = p.mourner ? '호적에서 파임 · 익명 제보 중' : [p.revealed ? '비밀 폭로됨: ' + esc(p.secret) : '비밀 숨기는 중', p.comeback ? '점 찍고 복귀' : '', nem ? '원수 +5' : '', twin ? '같은 역할 +5' : '', p.online ? '' : '해외 도피 중(AI 대행)'].filter(Boolean).join(' · ');
      const lr = p.last, lt = lr ? lastText(lr) : null;
      const rollbox = p.mourner ? '' : lr ? `<span class="rollbox ${reveal ? '' : 'old'}"><span style="font-size:12px;color:var(--mute)">${reveal ? '이번 굴림' : '지난 굴림'}</span><span style="display:flex;gap:4px;flex-wrap:wrap">${lr.dice.map(n => die(n, 'md')).join('')}</span><span style="font-size:13px;font-weight:700;color:${lt[1]}">${lt[0]}</span></span>` : '<span class="rollbox old"><span style="font-size:12px;color:var(--mute)">아직 굴리지 않음</span></span>';
      const wait = reveal || p.mourner || p.hp <= 0 ? '' : `<span class="wait ${p.thrown || p.bot ? 'ok' : ''}">${p.thrown || p.bot ? '던짐' : p.picked ? '고르는 중' : '고민 중'}</span>`;
      return `<button class="card ${U.target === p.seat ? 'sel' : ''}" data-t="${p.seat}" ${canPick && !p.mourner && p.hp > 0 ? '' : 'disabled'} style="opacity:${p.mourner ? .5 : 1}">
<span style="display:flex;align-items:center;gap:10px"><span class="av" style="border-color:${SEAT[p.seat % 6]}">${r.ini}</span><span style="min-width:0"><span style="font-size:15px;font-weight:700;display:block;color:${SEAT[p.seat % 6]}">${esc(p.nick)}</span><span style="font-size:12px;color:var(--mute)">${r.name} · 주사위 ${p.dice}개</span></span>${wait}</span>
<span style="display:flex;justify-content:space-between;font-size:13px"><span style="color:var(--mute)">지분</span><b>${p.hp}</b></span>
<span class="bar"><i style="width:${Math.min(100, p.hp / S.cap * 100)}%;background:${p.hp < 30 ? 'var(--red)' : 'var(--text)'}"></i></span>
<span style="font-size:12px;color:${p.revealed || nem ? 'var(--pink)' : 'var(--mute)'};line-height:1.4">${st}</span>${rollbox}</button>`;
    }).join('');
    const board = () => [...S.players].sort((a, b) => b.gw - a.gw).map(p => `<div style="display:flex;justify-content:space-between;gap:10px;font-size:14px;opacity:${p.mourner ? .5 : 1}"><span style="color:${SEAT[p.seat % 6]};font-weight:700">${esc(p.nick)}${p.seat === S.you ? ' (나)' : ''}</span><b style="color:${p.gw > 0 ? 'var(--pink)' : 'var(--blue)'}">${p.gw > 0 ? '+' : ''}${p.gw}</b></div>`).join('');
    const center = fin && S.crit
      ? `<div style="display:flex;gap:18px;align-items:stretch"><div style="flex:1;min-width:0">${critCard(true)}</div><div style="width:230px;flex-shrink:0;display:flex;flex-direction:column;gap:6px"><div style="font-size:12px;color:var(--mute);letter-spacing:2px">괘씸 점수 · 실시간</div>${board()}<div style="font-size:12px;color:var(--mute);margin-top:auto;line-height:1.5">낮을수록 페어플레이.<br>1위는 지분 절반 몰수.</div></div></div>
<div style="display:flex;align-items:center;gap:10px;font-size:13px;color:var(--mute)">${die(S.gold, 'gold sm')} 조항 주사위 ${S.gold} · 같은 눈이 나오면 금고에서 +${S.gold * 3} · 판결: 괘씸 1점당 −5, 최저점은 금고의 3분의 1</div>`
      : `<div style="display:flex;align-items:center;gap:24px"><div style="width:180px;flex-shrink:0"><div style="font-size:12px;color:var(--mute);letter-spacing:2px">유언 집행인</div><div class="serif" style="font-size:24px">변 변호사</div><div style="font-size:13px;color:var(--mute);line-height:1.5">${S.round >= S.rounds ? '"이번 라운드가 끝나면 마지막 조항을 개봉하지요."' : '"유언장에는 아직 읽지 않은 조항이 남아 있습니다."'}</div></div>
<div style="text-align:center">${die(S.gold, 'gold big')}<div style="font-size:12px;color:var(--gold);font-weight:700;margin-top:6px">조항 주사위</div></div>
<div style="flex:1"><div class="serif" style="font-size:20px;line-height:1.4">이번 조항 · 주사위 ${S.gold}이(가) 나온 자,<br>금고에서 +${S.gold * 3}</div><div style="font-size:14px;margin-top:8px;color:var(--mute)">금고 잔액 <b style="color:var(--gold);font-size:22px">${S.vault}</b> · 수임료 <b style="color:var(--pink)">−5</b> / 라운드</div></div></div>`;
    $('stage').innerHTML = `<div class="cards" style="--n:${Math.max(1, others.length)}">${cards}</div><div class="center">${center}<div id="banner">${esc(U.banner)}</div></div>`;
    const r = role(m.ch), tname = U.target != null && bySeat(U.target) ? esc(bySeat(U.target).nick) : '미정';
    const ml = m.last, myDice = reveal && ml ? ml.dice.map(n => die(n)).join('') : Array(m.dice).fill(0).map(() => die(6)).join('');
    const trayText = ph === 'watch' ? '호적에서 파였습니다. 익명 제보는 자동으로 들어갑니다.' : ph === 'roll' ? '<b>여기를 꾹 눌렀다 떼세요</b>' : ph === 'wait' ? '던졌습니다. 다른 사람을 기다리는 중…' : ph === 'reveal' ? (ml ? `<span style="color:${lastText(ml)[1]};font-weight:700">${lastText(ml)[0]}</span>` : '') : '① 에서 행동을 먼저 고르세요';
    const dis = canPick ? '' : 'disabled', cls = a => U.action ? (U.action === a ? 'on' : 'off') : '';
    const canExp = !m.expUsed && others.some(p => !p.revealed && !p.mourner && p.hp > 0);
    $('bottom').innerHTML = `<div style="width:210px;flex-shrink:0;display:flex;flex-direction:column;gap:5px"><div style="display:flex;align-items:center;gap:10px"><span class="av" style="width:48px;height:48px;font-size:21px;background:${SEAT[m.seat % 6]};color:#15110E;border-color:${SEAT[m.seat % 6]}">${r.ini}</span><div style="min-width:0"><div style="font-size:16px;font-weight:700;color:${SEAT[m.seat % 6]}">${esc(m.nick)} <span style="font-size:12px;color:var(--mute)">${r.name}${m.comeback ? ' · 점 찍음' : ''}</span></div><div style="font-size:12px;color:var(--mute)">지분 <b style="color:var(--text);font-size:15px">${m.hp}</b> / ${S.cap}${m.gw != null ? ` · 괘씸 <b style="color:var(--pink)">${m.gw}</b>` : ''}</div></div></div>
<div class="bar" style="height:8px"><i style="width:${m.hp / S.cap * 100}%;background:var(--gold)"></i></div><div style="font-size:12px;color:var(--mute);line-height:1.4">${r.rule}</div><div style="font-size:12px;color:${m.revealed ? 'var(--pink)' : 'var(--mute)'}">내 비밀${m.revealed ? '(폭로됨)' : ''}: ${esc(m.secret)}</div></div>
<div class="step ${ph === 'select' ? 'now' : ''}" style="flex:1.5;${ph === 'roll' ? 'opacity:.85' : ''}"><div class="slabel"><span class="n">① 행동 고르기</span>대상 <b style="color:var(--gold)">${tname}</b>${ph === 'select' ? ' · 위 카드를 눌러 바꿀 수 있어요' : ''}</div>
<div style="display:flex;gap:8px"><button class="act atk ${cls('atk')}" data-a="atk" ${dis}>공격<small>상대 지분을 뺏는다</small></button><button class="act lob ${cls('lob')}" data-a="lob" ${dis}>내 지분 채우기<small>수비 · 금고에서 가져온다</small></button><button class="act exp ${cls('exp')}" data-a="exp" ${dis} ${canExp ? '' : 'disabled'}>비밀 폭로<small>${m.expUsed ? '이미 사용함' : canExp ? '상대의 이번 턴 무효 · 1회' : '폭로할 사람이 없음'}</small></button></div>
<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center"><span style="font-size:12px;color:var(--mute)">아이템</span>${(m.items || []).map(k => `<button class="mini ${U.item === k ? 'on' : ''}" data-item="${k}" ${dis}>${ITEMS[k][0]} · ${ITEMS[k][1]}</button>`).join('') || '<span style="font-size:12px;color:var(--mute)">없음 (처음 굴린 합이 7이면 획득)</span>'}</div></div>
<div class="step ${ph !== 'select' ? 'now' : ''}" style="flex:1"><div class="slabel"><span class="n">② 주사위 던지기</span>${ph === 'roll' ? '<b style="color:var(--gold)">지금 던지세요!</b>' : ph === 'reveal' ? '결과' : ph === 'wait' ? '던짐' : '행동을 고르면 열립니다'}</div>
<button class="tray ${ph === 'roll' ? 'live' : ''}" id="tray" ${ph === 'roll' ? '' : 'disabled'} style="opacity:1">${myDice}<span>${trayText}</span></button></div>`;
    $('stage').querySelectorAll('[data-t]').forEach(b => b.onclick = () => { const t = +b.dataset.t; if (U.action === 'exp' && bySeat(t).revealed) { U.banner = '이미 폭로된 사람에게는 비밀 폭로를 쓸 수 없습니다.'; return render(); } U.target = t; U.banner = ''; sendPick(); render(); });
    $('bottom').querySelectorAll('[data-item]').forEach(b => b.onclick = () => { U.item = U.item === b.dataset.item ? null : b.dataset.item; sendPick(); render(); });
    $('bottom').querySelectorAll('[data-a]').forEach(b => b.onclick = () => choose(b.dataset.a));
    const tray = $('tray');
    tray.onpointerdown = () => { if (ph === 'roll') tray.classList.add('shake'); };
    tray.onclick = () => { if (ph !== 'roll') return; m.thrown = true; render(); act('throw'); };
  }
  function sendPick() { if (U.action) act('pick', { action: U.action, target: U.target, item: U.item }); }
  function choose(a) {
    const m = me(), live = S.players.filter(p => p.seat !== S.you && !p.mourner && p.hp > 0);
    if (a === 'exp') { const ok = live.filter(p => !p.revealed); if (m.expUsed || !ok.length) return; if (U.target == null || bySeat(U.target).revealed) U.target = ok[Math.floor(Math.random() * ok.length)].seat; }
    if (a === 'atk' && U.target == null) { if (!live.length) a = 'lob'; else U.target = live[Math.floor(Math.random() * live.length)].seat; }
    U.action = a; U.banner = ''; sendPick(); render();
  }
  function overlay(html) { const o = $('overlay'); o.hidden = false; o.innerHTML = html; o.scrollTop = 0; return o; }
  function play(evs) {
    const gap = evs.length > 9 ? 420 : 520; let i = 0; const rid = S.rid;
    const step = () => {
      if (!S || S.rid !== rid || S.step !== 'reveal') return;
      if (i < evs.length) { const e = evs[i++]; sysMsg(e.t, e.k); const b = $('banner'); U.banner = e.t; if (b) { b.textContent = e.t; b.style.color = e.k === 'good' ? 'var(--blue)' : e.k ? 'var(--pink)' : 'var(--gold)'; } return setTimeout(step, gap); }
      const big = evs.filter(e => e.k).slice(0, 3), lines = (big.length ? big : evs.slice(0, 2)).map(e => `<div>${esc(e.t)}</div>`).join('');
      const weak = S.players.filter(p => !p.mourner && p.hp > 0).sort((a, b) => a.hp - b.hp)[0];
      overlay(`<div style="font-size:13px;color:var(--mute);letter-spacing:5px">지난 줄거리</div><div class="serif" style="font-size:19px;line-height:1.7;max-width:720px">${lines}</div><div style="border:1px solid #7A2A22;background:#2A1512;border-radius:8px;padding:12px 22px"><div style="font-size:12px;color:var(--pink);letter-spacing:3px">예고편</div><div class="serif" style="font-size:20px">"다음 이 시간에… ${weak ? esc(weak.nick) + '의 지분이 사라진다' : '아무도 믿을 수 없다'}."</div></div><div style="font-size:13px;color:var(--mute)">곧 다음으로 넘어갑니다</div>`);
    };
    step();
  }
  function twist() {
    const steps = ['변호사: "그럼, 유언장의 마지막 조항을 개봉하겠습니다."', '…그때, 문이 열렸다.', '회장님: "내가 죽은 줄 알았느냐."', '회장님: "너희가 어떻게 싸우는지, 처음부터 전부 지켜봤다."'];
    const o = overlay('<div class="serif" id="tw" style="font-size:28px;line-height:1.6;min-height:60px"></div>'); let i = 0;
    const next = () => {
      if (S.phase !== 'twist') return;
      if (i < steps.length) { $('tw').textContent = steps[i]; $('tw').style.color = i >= 2 ? '#F0685C' : 'var(--text)'; i++; return setTimeout(next, 1400); }
      const rank = [...S.players].sort((a, b) => b.gw - a.gw), isHost = S.host === S.you;
      o.innerHTML = `<div class="serif" style="font-size:28px;color:#F0685C">회장님의 심사 기준 공개</div>
<div style="max-width:760px;width:100%">${critCard(false)}</div>
<div style="font-size:14px;color:var(--mute)">지난 ${S.rounds}라운드 동안 몰래 매겨진 점수입니다. 낮을수록 페어플레이입니다.</div>
<table class="tbl" style="max-width:760px;width:100%"><tr><th>닉네임 · 역할</th><th>괘씸</th><th>회장님이 본 것</th></tr>${rank.map(p => `<tr><td style="color:${SEAT[p.seat % 6]};font-weight:700;white-space:nowrap">${esc(p.nick)}${p.seat === S.you ? ' (나)' : ''} <span style="color:var(--mute);font-weight:400">${role(p.ch).name}</span></td><td><b style="color:${p.gw > 0 ? 'var(--pink)' : 'var(--blue)'}">${p.gw > 0 ? '+' : ''}${p.gw}</b></td><td style="font-size:13px;color:var(--mute)">${p.gwLog.map(g => `${g.r} ${esc(g.why)} (${g.v > 0 ? '+' : ''}${g.v})`).join(', ') || '특별히 눈에 띈 것 없음'}</td></tr>`).join('')}</table>
<div class="crit" style="max-width:760px;width:100%;border-color:var(--gold);background:#2A2219"><b style="color:var(--gold)">이제 마지막 한 판입니다.</b> 규칙은 같지만 이번 판의 괘씸과 기특은 <b>2배</b>이고, 점수가 실시간으로 공개됩니다.<br><b style="color:var(--gold)">끝나면 판결:</b> ① 괘씸 1위는 지분 절반 몰수 ② 나머지는 괘씸 1점당 지분 −5 ③ 괘씸이 가장 낮은 사람이 금고의 3분의 1을 받음 (동점이면 나눔) ④ 그 뒤 지분이 가장 많은 사람이 상속자.</div>
${isHost ? '<button class="cta" id="fin">마지막 한 판 시작</button>' : '<div style="font-size:14px;color:var(--mute)">방장이 마지막 한 판을 시작하기를 기다리는 중…</div>'}`;
      o.scrollTop = 0; if (isHost) $('fin').onclick = () => act('next');
    };
    next();
  }
  function verdict() {
    const V = S.verdict, h = V.heir, isHost = S.host === S.you;
    const title = h === S.you ? '당신이 상속자입니다' : h >= 0 ? `${esc(bySeat(h).nick)} 님이 전부 상속했습니다` : '상속자 없음. 전 재산은 뭉치에게';
    const rows = [...V.lines].sort((a, b) => b.after - a.after).map(l => { const p = bySeat(l.seat); return `<tr><td style="color:${SEAT[p.seat % 6]};font-weight:700;white-space:nowrap">${esc(p.nick)}${p.seat === S.you ? ' (나)' : ''} <span style="color:var(--mute);font-weight:400">${role(p.ch).name}</span></td><td>${l.out ? '–' : l.before}</td><td><b style="color:${l.gw > 0 ? 'var(--pink)' : 'var(--blue)'}">${l.gw > 0 ? '+' : ''}${l.gw}</b></td><td style="font-size:13px">${l.out ? '호적에서 파임' : l.notes.map(esc).join('<br>')}</td><td><b style="font-size:16px;color:${l.seat === h ? 'var(--gold)' : 'var(--text)'}">${l.out ? 0 : l.after}${l.seat === h ? ' · 상속자' : ''}</b></td></tr>`; }).join('');
    overlay(`<div style="font-size:13px;color:var(--mute);letter-spacing:5px">최종 판결</div><div class="serif" style="font-size:36px;color:var(--gold)">${title}</div>
<div style="font-size:14px;color:var(--mute)">회장님의 기준은 "${S.crit.title}"였습니다. 다음 판에는 기준이 바뀝니다.</div>
<table class="tbl" style="max-width:820px;width:100%"><tr><th>닉네임 · 역할</th><th>판결 전 지분</th><th>괘씸</th><th>판결</th><th>최종 지분</th></tr>${rows}</table>
${isHost ? '<button class="cta" id="again">대기실로 돌아가 한 판 더</button>' : '<div style="font-size:14px;color:var(--mute)">방장이 다음 판을 준비하는 중…</div>'}`);
    if (isHost) $('again').onclick = () => act('again');
  }

  /* ---------- 시작 ---------- */
  (async function boot() {
    const saved = load();
    if (saved && saved.code) { const r = await post('/api/join', saved); if (!r.error) return enter(r); }
    opening();
  })();
})();
