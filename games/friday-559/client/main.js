// 화면 전환, 서버 연결, 입력, 게임 화면 갱신.
import { ARENA, BY_PLAYERS, COLORS as C, PLAYER_COUNTS, TIME, LENGTHS, TAU } from '../shared/config.js';
const RT = TIME.ROUND % 60 ? `${Math.floor(TIME.ROUND / 60)}분 ${TIME.ROUND % 60}초` : `${TIME.ROUND / 60}분`; // 라운드 최대 길이 글자
const DAYSET = (len) => LENGTHS[len].map((a) => ST.DAYS[a - 1]).join(' · ');
import { stepPaddle, zoneCenter, createRound, step, snapshot, blockLayout } from '../shared/sim.js';
import { botThink } from '../shared/bot.js';
import * as ST from '../shared/story.js';
import { drawArena, drawBoss, drawWorker, drawBomb, drawStamp, drawCapsule, FONT_BIG } from './render.js';
import { sfx, bgm, unlock, getVolume, setVolume } from './audio.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const stage = $('stage'), cv = $('cv'), ui = $('ui'), hud = $('hud'), overlay = $('overlay'), toast = $('toast'), chatEl = $('chat');
const ctx2d = cv.getContext('2d');
const RP = ARENA.PADDLE_R;
const GX = 640, GY = 394; // 게임 화면에서 원탁의 중심

// ---------- 저장 ----------
const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* 무시 */ } } };
const tabKey = new URLSearchParams(location.search).get('p') || '';
let cid = store.get('f559.cid' + tabKey);
if (!cid) { cid = Math.random().toString(36).slice(2) + Date.now().toString(36); store.set('f559.cid' + tabKey, cid); }

const G = {
  ws: null, online: false, joined: false, canHost: false, hostName: '', host: false, seat: -1, zone: -1, chat: [], hurtUntil: 0, showMeUntil: 0, localPage: false, name: store.get('f559.name' + tabKey) || '',
  screen: '', lobby: null, ctx: null, phase: 'title', pd: null, snap: null, snapAt: 0, paused: false, resumeIn: 0, resumeAt: 0, hostGone: false, menu: false,
  fx: { particles: [], stamps: [], floats: [], shake: 0 }, flash: {}, moved: {}, grudge: new Set(), flags: [],
  bossMood: null, bossMoodUntil: 0, bossWobble: 0, line: '', lineUntil: 0, call: null, callUntil: 0, feed: [], countFrom: 0, lastCount: 0,
  my: { off: 0, in: { d: 0, tg: null }, awayUntil: 0, mondayUntil: 0, reverseUntil: 0, sizeMul: 1, sizeUntil: 0 },
  keys: { l: false, r: false }, mouseTg: null, useMouse: false, lastSent: '', lastSentAt: 0, time: 0, demo: null, panelSig: '', storyLocal: false,
};

// ---------- 화면 크기 ----------
let scale = 1;
function fit() {
  scale = Math.min(innerWidth / 1280, innerHeight / 720);
  stage.style.transform = `translate(-50%,-50%) scale(${scale})`;
  const k = Math.max(1, Math.min(2, scale * (window.devicePixelRatio || 1)));
  cv.width = Math.round(1280 * k); cv.height = Math.round(720 * k);
  ctx2d.setTransform(k, 0, 0, k, 0, 0);
}
addEventListener('resize', fit); fit();

function say(text, ms = 2200) { toast.textContent = text; toast.classList.add('on'); clearTimeout(say.t); say.t = setTimeout(() => toast.classList.remove('on'), ms); }

// ---------- 서버 연결 ----------
// 웹 체험판: 서버 없이(GitHub Pages 등) 열면, 방 진행 코드를 브라우저 안에서 그대로 돌려 혼자 봇과 대전한다
const LOCAL = location.hostname.endsWith('github.io') || new URLSearchParams(location.search).has('solo');
async function connectLocal() {
  const { Room } = await import('../server/room.js');
  const room = new Room(() => ({ addrs: [], port: 0 }));
  const handlers = {};
  room.connect({ on(ev, fn) { handlers[ev] = fn; }, send(text) { setTimeout(() => onMsg(JSON.parse(text)), 0); }, close() {} }, true);
  G.ws = { readyState: 1, send(text) { setTimeout(() => handlers.message && handlers.message(text), 0); } };
  G.online = true; send({ m: 'who', cid });
}
function send(obj) { if (G.ws && G.ws.readyState === 1) G.ws.send(JSON.stringify(obj)); }
function connect() {
  if (LOCAL) { connectLocal(); return; }
  const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}`);
  G.ws = ws;
  ws.onopen = () => { G.online = true; toast.classList.remove('on'); send({ m: 'who', cid }); };
  ws.onmessage = (e) => { let msg; try { msg = JSON.parse(e.data); } catch { return; } onMsg(msg); };
  ws.onclose = () => {
    if (G.ws !== ws) return;
    G.online = false;
    if (G.phase !== 'bye') { say('서버와 연결이 끊겼습니다. 다시 연결하는 중…', 60000); setTimeout(connect, 1500); }
  };
}

function onMsg(msg) {
  switch (msg.m) {
    case 'welcome':
      G.canHost = msg.canHost; G.hostName = msg.hostName;
      if (msg.known && G.name) send({ m: 'hello', cid, name: G.name });
      else { G.joined = false; G.phase = 'title'; showTitle(); }
      break;
    case 'hello': G.joined = true; G.host = msg.host; G.seat = msg.seat; G.name = msg.name; store.set('f559.name' + tabKey, G.name); break;
    case 'lobby': G.lobby = msg; G.seat = msg.seat; G.host = msg.host; G.hostName = msg.hostName; if (msg.phase === 'lobby') { G.phase = 'lobby'; showLobby(); } break;
    case 'chat': onChat(msg); break;
    case 'ctx': G.ctx = msg; G.zone = msg.you; G.snap = null; G.moved = {}; G.flash = {}; G.grudge = new Set(); G.fx.stamps = []; G.fx.floats = []; G.fx.particles = []; G.panelSig = ''; break;
    case 'phase': onPhase(msg); break;
    case 's': onSnap(msg); break;
    case 'pause': G.paused = msg.on; G.resumeIn = msg.resume || 0; G.resumeAt = performance.now(); G.hostGone = !!msg.hostGone; G.menu = false; G.lastCount = 0; renderOverlay(); break;
    case 'left': G.joined = false; G.seat = -1; G.phase = 'title'; G.menu = false; renderOverlay(); showTitle(); if (msg.kicked) say('방장이 내보냈습니다.'); break;
    case 'bye': G.phase = 'bye'; G.paused = false; hud.innerHTML = ''; ui.innerHTML = ''; overlay.classList.add('on'); overlay.innerHTML = `<div class="dim"></div><div class="modal"><h1 class="big">연결 종료</h1><p class="sub">방장과의 연결이 끊겼습니다.</p><button class="btn" data-act="reload">처음으로</button></div>`; bgm(null); break;
    default: break;
  }
}

function onPhase(msg) {
  G.phase = msg.p; G.pd = msg;
  if (msg.seat != null) G.seat = msg.seat;
  if (msg.host != null) G.host = msg.host;
  G.paused = false; G.menu = false; renderOverlay();
  const keepHud = (msg.p === 'play' || msg.p === 'hold') && G.screen === 'game' && $('topbar');
  if (!keepHud) { hud.innerHTML = ''; G.panelSig = ''; }
  if (msg.p === 'lobby') { bgm('calm'); return; }
  if (msg.p === 'story') { G.localPage = false; showHowto(msg); bgm('calm'); }
  else if (msg.p === 'intro') { showIntro(); bgm('tense'); sfx.stamp(); }
  else if (msg.p === 'count') { ui.innerHTML = ''; G.screen = 'game'; buildHud(); G.countFrom = performance.now(); G.lastCount = 0; G.showMeUntil = G.time + 7; bgm('tense'); }
  else if (msg.p === 'play') { ui.innerHTML = ''; G.screen = 'game'; if (!keepHud) buildHud(); sfx.go(); bgm('tense', !!(G.snap && G.snap.sd)); }
  else if (msg.p === 'hold') {
    const w = G.ctx ? G.ctx.names[msg.winner] : null;
    G.call = msg.reason === 'bell' ? '6시 정각! 퇴근!' : w ? `${w.name} 칼퇴!` : '끝!'; G.callUntil = G.time + 3;
    if (msg.winner === G.seat) sfx.win(); else sfx.bell();
  }
  else if (msg.p === 'result') { showResult(msg); bgm('calm'); }
  else if (msg.p === 'final') { showFinal(msg); bgm('calm'); if (msg.order[0] === G.seat) sfx.win(); else sfx.lose(); }
  else if (msg.p === 'penalty') { showPenalty(msg); }
}

// ---------- 공통 조각 ----------
const badge = (seat, size = 30) => `<span class="badge" style="background:${C.players[seat]};width:${size}px;height:${size}px;font-size:${Math.round(size * 0.56)}px;border-radius:${Math.round(size * 0.3)}px">${seat + 1}</span>`;
const pips = (hp, max) => `<span class="pips">${Array.from({ length: max }, (_, i) => `<i class="${i < hp ? 'on' : ''}"></i>`).join('')}</span>`;
function figure(draw, w, h) { const id = 'fg' + Math.random().toString(36).slice(2); queueMicrotask(() => { const c = $(id); if (!c) return; const k = 2; c.width = w * k; c.height = h * k; const x = c.getContext('2d'); x.scale(k, k); draw(x); }); return `<canvas id="${id}" style="width:${w}px;height:${h}px;flex:none"></canvas>`; }
const workerFig = (seat, size = 56, sleep = false, ace = false) => figure((x) => drawWorker(x, size / 2, size * 0.56, size / 68, C.players[seat], sleep, ace), size, size);
const bossFig = (size, mood = 'calm', tie = C.red) => figure((x) => drawBoss(x, size / 2, size * 0.55, size / 112, mood, tie), size, Math.round(size * 1.1));

// ---------- 타이틀 ----------
function showTitle() {
  G.screen = 'title'; hud.innerHTML = '';
  const hostMode = G.canHost;
  ui.innerHTML = `<div class="title-left">
    <div class="row"><span class="tag r" style="font-size:14px;padding:4px 10px">${esc(ST.TITLE.company)}</span><span class="sub" style="font-size:14px;font-weight:700">2 · 4 · 6 · 8 · 10인 배틀</span></div>
    <h1 class="big t-main">${esc(ST.TITLE.main)}</h1>
    <div class="clock" id="tclockbox"><span class="clock-day">금요일</span><span class="clock-time" id="tclock">5:57</span></div>
    <p>부장님이 던진 업무 폭탄.<br><b class="yel">받는 사람이 야근이다.</b> 그러니까, 넘겨.</p>
    <div class="joinbox">
      <div class="sub" style="font-size:14px;font-weight:700">${LOCAL ? '웹 체험판 · 혼자서 봇과 대전합니다 · 닉네임 (최대 8자)' : hostMode ? (location.hostname === 'localhost' || location.hostname === '127.0.0.1' ? '이 PC가 방장입니다' : '먼저 들어온 사람이 방장입니다') + ' · 닉네임 (최대 8자)' : G.hostName ? `${esc(G.hostName)}의 방에 참가합니다 · 닉네임 (최대 8자)` : '아직 방이 열리지 않았습니다 · 닉네임 (최대 8자)'}</div>
      <div class="row"><input type="text" id="nick" maxlength="8" value="${esc(G.name)}" placeholder="닉네임" autocomplete="off">
      <button class="btn" data-act="join" style="font-size:28px;min-height:58px;flex:none">${LOCAL ? '혼자 시작하기' : hostMode ? '방 만들기' : '참가하기'}</button></div>
      <div class="row"><button class="btn ghost small" data-act="howto">게임 방법</button><button class="btn ghost small" data-act="story">인트로 보기</button><span class="sub" style="font-size:13px">${LOCAL ? '친구들과 같이 하려면 GitHub에서 내려받아 실행하세요' : esc(location.host)}</span></div>
    </div></div>`;
  bgm('calm');
}

// ---------- 인트로 ----------
function showStory() {
  G.screen = 'story';
  const scenes = [
    (x) => { x.fillStyle = '#2F3350'; x.fillRect(0, 0, 324, 210); x.beginPath(); x.arc(162, 74, 46, 0, TAU); x.fillStyle = '#fff'; x.fill(); x.strokeStyle = C.dk; x.lineWidth = 4; x.stroke(); x.lineWidth = 5; x.lineCap = 'round'; x.beginPath(); x.moveTo(162, 74); x.lineTo(163, 100); x.moveTo(162, 74); x.lineTo(151, 42); x.stroke(); x.font = `700 22px ${FONT_BIG}`; x.fillStyle = C.yel; x.textAlign = 'center'; x.fillText('PM 5:57', 162, 150); drawWorker(x, 70, 176, 1.05, C.players[0]); drawWorker(x, 162, 180, 1.05, C.players[1]); drawWorker(x, 254, 176, 1.05, C.players[2]); },
    (x) => { x.fillStyle = '#3B1D2B'; x.fillRect(0, 0, 324, 210); drawBoss(x, 92, 108, 1.25, 'smug'); drawBomb(x, 236, 150, 24, '#fff'); x.fillStyle = '#fff'; x.beginPath(); x.roundRect(158, 30, 152, 62, 12); x.fill(); x.font = `700 17px ${FONT_BIG}`; x.fillStyle = C.dk; x.textAlign = 'center'; x.fillText('아 맞다, 이거', 234, 56); x.fillText('월요일 아침까지.', 234, 80); },
    (x) => { x.fillStyle = '#1F3A3A'; x.fillRect(0, 0, 324, 210); x.globalAlpha = 0.7; x.fillStyle = C.players[0]; x.beginPath(); x.moveTo(96, 118); x.lineTo(216, 78); x.lineTo(222, 96); x.fill(); x.globalAlpha = 1; drawBomb(x, 222, 86, 16, C.players[0]); drawWorker(x, 72, 150, 1.2, C.players[0]); drawWorker(x, 252, 158, 1.2, C.players[1], true); drawStamp(x, 236, 44, '야근 +1', 22, 8); },
  ];
  const cards = ST.STORY.map((t, i) => `<div class="card" style="width:372px;display:flex;flex-direction:column;gap:14px">${figure(scenes[i], 324, 210)}<div class="row" style="align-items:flex-start;gap:12px"><span class="big yel" style="font-size:34px;line-height:1">${i + 1}</span><p style="font-size:17px;line-height:1.6">${esc(t)}</p></div></div>`).join('');
  const btns = `<button class="btn" data-act="closestory">닫기</button>`;
  ui.innerHTML = `<div class="head" style="top:40px"><h1 class="big" style="font-size:52px">금요일, 오후 5시 57분.</h1></div>
    <div class="abs row" style="left:56px;top:128px;gap:26px;align-items:stretch">${cards}</div>
    <div class="abs row" style="left:56px;right:56px;bottom:40px;justify-content:space-between"><p style="font-size:17px;line-height:1.6">6시 정각까지 멘탈을 지키면 <b class="yel">칼퇴</b>.<br>한 주의 고과 1등은… 다음 판의 부장님이 된다.</p>${btns}</div>`;
}

// ---------- 게임 방법 (한 장) ----------
function showHowto(msg) {
  G.screen = 'howto';
  const arc = (x) => { x.strokeStyle = C.line; x.lineWidth = 10; x.lineCap = 'round'; x.beginPath(); x.arc(116, -130, 240, Math.PI * 0.32, Math.PI * 0.68); x.stroke(); };
  const pad = (x, px) => { x.strokeStyle = '#fff'; x.lineWidth = 22; x.lineCap = 'round'; x.beginPath(); x.moveTo(px - 30, 92); x.lineTo(px + 30, 92); x.stroke(); x.strokeStyle = C.players[0]; x.lineWidth = 15; x.beginPath(); x.moveTo(px - 30, 92); x.lineTo(px + 30, 92); x.stroke(); };
  const txt = (x, t, px, py, c = C.txt, sz = 15) => { x.font = `700 ${sz}px ${FONT_BIG}`; x.textAlign = 'center'; x.fillStyle = c; x.fillText(t, px, py); };
  const pics = [
    (x) => { arc(x); pad(x, 116); drawBomb(x, 116, 40, 10, '#fff'); txt(x, '←', 50, 98, C.yel, 26); txt(x, '→', 182, 98, C.yel, 26); },
    (x) => { arc(x); pad(x, 70); drawBomb(x, 170, 100, 10, C.players[1]); drawStamp(x, 150, 40, '야근 +1', 20, -8); },
    (x) => { drawCapsule(x, 62, 52, false, 0.3); txt(x, '먹어!', 62, 104, '#7CF0C0', 18); drawCapsule(x, 170, 52, true, 0.2); txt(x, '피해!', 170, 104, C.red, 18); },
    (x) => { arc(x); pad(x, 116); x.globalAlpha = 0.7; x.fillStyle = C.players[0]; x.beginPath(); x.moveTo(106, 76); x.lineTo(196, 8); x.lineTo(126, 76); x.fill(); x.globalAlpha = 1; drawBomb(x, 190, 14, 10, C.players[0]); x.fillStyle = C.surf; x.strokeStyle = C.line2; x.lineWidth = 2; x.beginPath(); x.roundRect(16, 14, 84, 30, 6); x.fill(); x.stroke(); txt(x, '스페이스', 58, 34, C.txt, 14); },
  ];
  const cards = [
    ['내 자리는 항상 아래', '← → 키나 마우스로 움직여서 날아오는 폭탄을 받아치세요.'],
    ['놓치면 멘탈 -1', '폭탄이 내 뒤로 빠지면 “야근 +1”. 멘탈이 0이 되면 탈락입니다.'],
    ['초록 먹고, 빨강 피하고', '초록 + 는 좋은 아이템. 빨간 가시 ! 는 벌칙이라 피하거나 폭탄으로 쳐서 남에게 보내세요.'],
    ['스페이스 = 책임 전가', '스페이스(또는 W, ↑)를 누르고 있으면 폭탄이 닿을 때 세게 날아갑니다. 1.5초마다 쓸 수 있어요.'],
  ].map(([t, d], i) => `<div class="hcard">${figure(pics[i], 232, 120)}<div class="row" style="gap:10px;align-items:baseline"><span class="no">${i + 1}</span><h2>${t}</h2></div><p>${d}</p></div>`).join('');
  const info = msg.rounds ? `이번 대전은 <b class="yel">총 ${msg.rounds}라운드</b> (${DAYSET(msg.rounds)}) · 라운드당 최대 ${RT} · <b class="yel">라운드마다 자리가 바뀝니다</b><br><span class="sub">라운드 순위로 고과를 받고, 고과 합계 1등이 승진(우승)합니다. 꼴찌는 벌칙 룰렛!</span>` : `한 판은 1 · 3 · 5라운드 중에서 고르고, 라운드당 최대 ${RT}입니다.<br>` + '<span class="sub">라운드 순위로 고과를 받고, 고과 합계 1등이 승진(우승)합니다.</span>';
  const btn = G.localPage ? '<button class="btn" data-act="closestory">닫기</button>' : G.host ? '<button class="btn" data-act="skip">알겠어요, 바로 시작 (스페이스)</button>' : '<span class="sub" style="font-weight:700">방장이 시작하면 바로 넘어갑니다…</span>';
  ui.innerHTML = `<div class="head" style="top:34px"><h1 class="big" style="font-size:48px">게임 방법 <span class="sub" style="font-size:20px">딱 네 가지만 기억하세요</span></h1></div>
    <div class="abs row" style="left:48px;right:48px;top:118px;gap:18px;align-items:stretch">${cards}</div>
    <div class="abs row" style="left:48px;right:48px;bottom:36px;justify-content:space-between;gap:20px"><p style="font-size:17px;line-height:1.7">${info}</p>${btn}</div>`;
}

// ---------- 대기실 ----------
function showLobby() {
  const L = G.lobby; if (!L) return;
  G.screen = 'lobby'; hud.innerHTML = '';
  const n = L.cfg.players, cols = n <= 4 ? n : n / 2;
  const humans = L.seats.filter((s) => s && s.t === 'h').length;
  const cc = n > 4 ? 'c' : '', bs = n > 4 ? 24 : 30;
  const seats = L.seats.map((s, i) => {
    if (!s) return `<div class="seat empty ${cc}"><div class="row" style="gap:6px">${badge(i, bs)}<span class="sub" style="font-size:13px;font-weight:700">빈 자리</span></div><div class="grow"></div><div class="row" style="gap:6px">${G.host ? `<button class="mini" data-act="botadd" data-seat="${i}">+ 봇</button>` : ''}${G.seat >= 0 && G.seat !== i ? `<button class="mini" data-act="sit" data-seat="${i}">앉기</button>` : ''}</div></div>`;
    const me = i === G.seat;
    const tags = `${s.host ? '<span class="tag y">방장</span>' : ''}${me ? '<span class="tag w">나</span>' : ''}${s.t === 'b' ? '<span class="tag">봇</span>' : ''}`;
    const kick = G.host && s.t === 'h' && !s.host ? `<button class="mini x" data-act="kick" data-seat="${i}" aria-label="내보내기" title="내보내기">✕</button>` : '';
    let foot = '';
    if (s.t === 'b') foot = G.host ? `<button class="mini" data-act="botlevel" data-seat="${i}">${cc ? '' : '난이도: '}${ST.BOT_LEVEL_NAMES[s.level]}</button><button class="mini x" data-act="botdel" data-seat="${i}" aria-label="봇 삭제" title="봇 삭제">✕</button>` : `<span class="tag">난이도: ${ST.BOT_LEVEL_NAMES[s.level]}</span>`;
    else if (s.host) foot = cc ? '' : '<span class="tag">시작 권한 있음</span>';
    else foot = s.ready ? `<span class="stamp" style="font-size:${cc ? 13 : 16}px;border-width:3px;padding:0 8px;transform:rotate(-4deg)">출근 완료</span>` : '<span class="tag">도장 전</span>';
    if (cc) return `<div class="seat c" style="box-shadow:0 5px 0 ${C.players[i]}"><div class="row" style="gap:6px;min-width:0">${badge(i, bs)}<span class="nm">${esc(s.name)}</span><span class="grow"></span>${kick}</div><div class="grow"></div><div class="row" style="gap:5px">${tags}${foot}</div></div>`;
    return `<div class="seat" style="box-shadow:0 6px 0 ${C.players[i]}"><div class="row" style="gap:6px">${badge(i)}${tags}<span class="grow"></span>${kick}</div><div class="row" style="gap:6px;min-width:0">${workerFig(i, 40)}<span class="nm">${esc(s.name)}</span></div><div class="grow"></div><div class="row" style="gap:6px">${foot}</div></div>`;
  }).join('');
  const addr = L.pub ? [location.host] : L.addrs.length ? L.addrs.map((a) => `${a}:${L.port}`) : [`localhost:${L.port}`];
  const dis = G.host ? '' : 'disabled';
  const seg = (act, opts, cur) => opts.map(([v, label, off]) => `<button class="seg ${v === cur ? 'on' : ''}" data-act="${act}" data-v="${v}" ${dis || (off ? 'disabled' : '')}>${label}</button>`).join('');
  const mySeat = L.seats[G.seat];
  const waiting = L.seats.filter((s) => s && s.t === 'h' && !s.host && !s.ready).map((s) => s.name);
  const startArea = G.host
    ? `<div style="font-size:15px;line-height:1.6">${waiting.length ? `<b class="yel">바로 시작할 수 있어요.</b> <span class="sub">(${esc(waiting.join(', '))} 님은 아직 도장 전)</span>` : '<b class="yel">바로 시작할 수 있어요.</b> 빈 자리는 봇이 채웁니다'}<br><span class="sub">총 ${L.cfg.len}라운드 · ${n}P · 멘탈 ${BY_PLAYERS[n].hp}칸 · 라운드당 최대 ${RT}</span></div><button class="btn" data-act="start" style="font-size:28px;padding:10px 40px">대전 시작</button>`
    : G.seat >= 0
      ? `<div style="font-size:15px;line-height:1.6">${mySeat && mySeat.ready ? '출근 완료! <span class="sub">방장이 시작하기를 기다리는 중…</span>' : '준비됐다면 <b class="yel">출근 도장</b>을 찍어 알려 주세요 <span class="sub">(안 찍어도 방장이 시작할 수 있어요)</span>'}<br><span class="sub">총 ${L.cfg.len}라운드 · ${n}P · 멘탈 ${BY_PLAYERS[n].hp}칸 · 라운드당 최대 ${RT}</span></div><div class="row"><button class="btn ghost small" data-act="leave">나가기</button><button class="btn" data-act="ready" style="font-size:28px">${mySeat && mySeat.ready ? '도장 취소' : '출근 도장'}</button></div>`
      : `<div style="font-size:15px">자리가 가득 찼습니다. <span class="sub">관전합니다.</span></div><button class="btn ghost small" data-act="leave">나가기</button>`;
  ui.innerHTML = `<div class="head"><h1 class="big">출근부 <span class="sub" style="font-size:20px">대기실</span></h1><div class="sub" style="font-size:16px;font-weight:700">${esc(L.hostName)}의 방 · ${n}P 대전 · 사람 ${humans}명 입장</div></div>
    <div class="abs col" style="left:48px;top:104px;width:372px;gap:16px">
      ${LOCAL ? `<div class="card col" style="gap:10px"><div class="sub" style="font-size:15px;font-weight:700">웹 체험판</div><div class="addr" style="font-size:26px">혼자서 봇과 대전</div><div class="sub" style="font-size:14px;line-height:1.6">같은 와이파이의 친구들과 같이 하려면 GitHub에서 내려받아 <b>node server/index.js</b> 로 실행하세요.</div></div>` : `<div class="card col" style="gap:12px"><div class="sub" style="font-size:15px;font-weight:700">${L.pub ? '친구에게 이 주소를 보내세요' : '같은 와이파이에서 이 주소로 들어오세요'}</div>${addr.map((a) => `<div class="addr" style="${a.length > 20 ? 'font-size:20px' : ''}">${esc(a)}</div>`).join('')}
        <div class="row"><button class="btn small" data-act="copy" data-v="${L.pub ? esc(location.origin) : 'http://' + esc(addr[0])}">주소 복사</button><span class="sub" style="font-size:13px">브라우저 주소창에 입력</span></div></div>`}
    </div>
    <div class="seats" style="grid-template-columns:repeat(${cols},minmax(0,1fr));grid-auto-rows:${n <= 4 ? 168 : 92}px">${seats}</div>
    <div class="abs card col" style="left:452px;top:${n <= 4 ? 298 : 314}px;width:780px;padding:${n <= 4 ? 18 : 12}px 22px;gap:${n <= 4 ? 10 : 6}px">
      <div class="setrow"><span>인원</span>${seg('cfgplayers', PLAYER_COUNTS.map((v) => [v, v + 'P', v < humans]), n)}<span class="sub" style="font-size:13px">빈 자리는 봇이 채워요</span></div>
      <div class="setrow"><span>대전 길이</span>${seg('cfglen', [[1, '단판 · 금 · 약 2분'], [3, '짧게 · 월수금 · 약 5분'], [5, '길게 · 월~금 · 약 9분']], L.cfg.len)}</div>
      <div class="setrow"><span>회식 벌칙 룰렛</span>${seg('cfgpen', [[1, '켜짐'], [0, '꺼짐']], L.cfg.pen ? 1 : 0)}${G.host ? '<button class="mini" data-act="pentexts">벌칙 문구 편집</button><button class="mini" data-act="botfill">봇으로 가득 채우기</button>' : ''}</div>
    </div>
    <div class="abs row" style="left:452px;top:${n <= 4 ? 510 : 520}px;width:780px;justify-content:space-between;gap:16px;background:var(--surf);border:2px solid var(--yel);border-radius:18px;padding:16px 22px;box-shadow:0 6px 0 var(--dk)">${startArea}</div>
    <div class="abs sub" style="left:452px;top:640px;width:780px;font-size:14px">${G.host ? '인원 · 길이 · 벌칙은 방장만 바꿀 수 있습니다.' : '인원 · 길이 · 벌칙은 방장이 정합니다.'}${LOCAL ? '' : ' 한 컴퓨터에서 창을 여러 개 띄워 시험하려면 주소 뒤에 <b>?p=2</b> 를 붙이세요.'}</div>`;
  bgm('calm');
}

function penaltyEditor() {
  const L = G.lobby;
  overlay.classList.add('on');
  overlay.innerHTML = `<div class="dim"></div><div class="modal" style="top:70px"><h1 class="big" style="font-size:36px">회식 벌칙 문구</h1>${L.cfg.texts.map((t, i) => `<input type="text" class="pt" maxlength="14" value="${esc(t)}" aria-label="벌칙 ${i + 1}" style="font-size:18px;padding:9px 14px">`).join('')}<div class="row" style="justify-content:flex-end"><button class="btn ghost small" data-act="closeov">취소</button><button class="btn small" data-act="savetexts">저장</button></div></div>`;
}

// ---------- 라운드 소개 ----------
function showIntro() {
  const X = G.ctx; if (!X) return;
  G.screen = 'intro';
  const A = ST.ARENAS[X.arena - 1], used = LENGTHS[X.total].map((a) => a - 1);
  const days = ST.DAYS.map((d, i) => `<span class="daybox ${i === X.arena - 1 ? 'on' : !used.includes(i) ? 'skip' : i < X.arena - 1 ? 'done' : ''}">${d}</span>`).join('');
  const infos = [];
  if (A.fresh) infos.push(`<div class="info"><span class="ic" style="background:${C.block[A.fresh.type]}">!</span><div><b>새로 등장: ${esc(A.fresh.title)}</b><div class="sub" style="font-size:14px">${esc(A.fresh.desc)}</div></div></div>`);
  if (X.ace >= 0) infos.push(`<div class="info"><span class="ic" style="background:${C.yel}">★</span><div><b>에이스: ${esc(X.roster[X.ace].name)}</b><div class="sub" style="font-size:14px">일 잘하면 일이 몰린다. 에이스를 야근시키면 점수 2배!</div></div></div>`);
  if (X.rookie >= 0) infos.push(`<div class="info"><span class="ic" style="background:${C.players[1]}">칼</span><div><b>신입 배려: ${esc(X.roster[X.rookie].name)}</b><div class="sub" style="font-size:14px">어제 꼴찌는 칼퇴권 1장을 가지고 시작합니다</div></div></div>`);
  if (!infos.length) infos.push(`<div class="info"><span class="ic" style="background:${C.block.n}">!</span><div><b>업무 폭탄을 받으면 야근 +1</b><div class="sub" style="font-size:14px">패들로 받아쳐서 남의 자리로 넘기세요. 스페이스바로 책임 전가!</div></div></div>`);
  const tie = X.bossColor >= 0 ? C.players[X.bossColor] : C.red;
  const bossName = X.bossName ? `${esc(X.bossName)} 부장` : '부장님';
  const n = X.n, me = G.zone, nb = (z) => `${badge(X.roster[z].id, 22)} <b>${esc(X.roster[z].name)}</b>`;
  const seatText = me < 0 ? '<span class="sub">관전 중입니다.</span>' : n === 2 ? `맞은편: ${nb((me + 1) % n)}` : `왼쪽 이웃: ${nb((me + 1) % n)}<br>오른쪽 이웃: ${nb((me - 1 + n) % n)}<br>맞은편 동기: ${nb((me + n / 2) % n)}`;
  const seatMap = figure((x) => { x.translate(75, 75); const vr = me >= 0 ? -(me * TAU) / n : 0; for (let z = 0; z < n; z++) { const c = zoneCenter(z, n) + vr, h = Math.PI / n - 0.06; x.beginPath(); x.arc(0, 0, 58, c - h, c + h); x.strokeStyle = C.players[X.roster[z].id]; x.lineWidth = z === me ? 20 : 12; x.lineCap = 'round'; x.stroke(); } x.fillStyle = C.txt; x.font = `700 15px ${FONT_BIG}`; x.textAlign = 'center'; x.textBaseline = 'middle'; if (me >= 0) { x.fillText('나', 0, 58); x.fillStyle = C.yel; x.fillText('▼', 0, 30); } drawBoss(x, 0, -4, 0.3, 'calm'); }, 150, 150);
  ui.innerHTML = `<div class="abs col" style="left:64px;top:72px;width:440px;align-items:center;gap:10px"><div class="bubble" style="align-self:flex-end;font-size:26px;transform:rotate(2deg)">“${esc(A.line)}”</div>${bossFig(200, 'smug', tie)}<div class="sub" style="font-weight:700">${bossName}</div>
      <div class="card row" style="width:440px;padding:12px 16px;gap:14px;border-color:var(--yel)">${seatMap}<div style="font-size:15px;line-height:1.9"><b class="yel">이번 라운드 내 자리</b> <span class="sub" style="font-size:12px">(매 라운드 바뀝니다)</span><br>${seatText}</div></div></div>
    <div class="abs col" style="left:560px;top:64px;width:648px;gap:18px">
      <div class="row" style="gap:8px">${days}<span class="sub" style="margin-left:8px;font-size:16px;font-weight:700">총 ${X.total}라운드 중 ${X.ri + 1}번째</span></div>
      <div><div class="yel" style="font-size:18px;font-weight:700">${A.day}요일 · 오늘의 업무</div><h1 class="big" style="font-size:92px;line-height:1.05">${esc(A.name)}</h1></div>
      <div class="card col" style="gap:14px">${infos.join('')}</div>
      <div class="row" style="justify-content:flex-end">${G.host ? '<button class="btn small" data-act="skip">건너뛰기 (스페이스)</button>' : '<span class="sub" style="font-size:13px;font-weight:700">곧 시작합니다…</span>'}</div>
      <div class="col" style="gap:8px"><div class="sub" style="font-size:14px;font-weight:700">오늘은 언제 끝나나요? — 한 명만 남거나, 6시 정각이 되면 끝 (최대 ${RT})</div><div class="tl"><i></i><i></i></div>
      <div class="row" style="justify-content:space-between"><div style="width:382px"><b class="big" style="font-size:24px">PM 5:57</b><div class="sub" style="font-size:13px;font-weight:700">시작</div></div><div class="grow"><b class="big red" style="font-size:24px">5:59</b><div class="sub" style="font-size:13px;font-weight:700">긴급 회의 소집</div></div><div style="text-align:right"><b class="big yel" style="font-size:24px">6:00</b><div class="sub" style="font-size:13px;font-weight:700">퇴근 · 끝</div></div></div></div>
    </div>`;
}

// ---------- 게임 HUD ----------
function buildHud() {
  const X = G.ctx; if (!X) return;
  const A = ST.ARENAS[X.arena - 1];
  hud.innerHTML = `<div class="topbar" id="topbar"><div><span class="daychip">${A.day}</span><span class="big" style="font-size:20px;white-space:nowrap">ROUND ${X.ri + 1} / ${X.total}</span><span class="sub" style="font-size:14px;font-weight:700;white-space:nowrap">${esc(A.name)}</span>
    <span class="gclock" id="gclock">PM 5:57:00</span><span class="col" style="gap:3px"><span class="sub" style="font-size:12px;font-weight:700;white-space:nowrap" id="gleft">퇴근까지 3:00</span><span class="tbar"><i id="gbar" style="width:0"></i><b></b></span></span>
    <span class="bossline" id="bossline">${esc(A.line)}</span></div></div>
    <button class="menubtn" data-act="menu" aria-label="메뉴">Ⅱ</button>
    <div class="panels l compact ${X.n >= 8 ? 'tiny' : ''}" id="pl"></div>
    <div class="hint"><span class="key">←</span><span class="key">→</span>이동<span class="key">스페이스</span>책임 전가<span class="key">1~4</span>도발<span class="key">Enter</span>채팅</div>
    <div class="myhp" id="myhp"></div>
    <div class="smashstat row" id="legend" style="right:20px;bottom:14px;gap:6px;font-size:13px;font-weight:700;color:var(--sub)"><span class="lg g">+</span>먹기<span class="lg r">!</span>피하기<span id="smashstat" style="margin-left:6px"></span></div><div id="callbox"></div><div id="fogbox"></div>`;
  G.panelSig = ''; G.line = A.line; G.lineUntil = G.time + 4;
  renderChat(); updatePanels();
}

const FX_LABEL = { accel: '급한 건', size: null, shield: '칼퇴권', vacation: '연차', reverse: '회식 통보', fog: '메신저 폭탄', monday: '월요병' };
function updatePanels() {
  const X = G.ctx, S = G.snap; if (!X || !$('pl')) return;
  const n = X.n, order = [];
  // 내 패널을 맨 위에, 나머지는 자리 순서대로
  const start = G.zone >= 0 ? G.zone : 0;
  for (let i = 0; i < n; i++) order.push((start + i) % n);
  const one = (k) => {
    const p = S ? S.p[k] : { h: X.hp, a: 1, sc: 0, fx: {}, sm: 1 }, r = X.roster[k], me = k === G.zone, col = C.players[r.id];
    const tags = [];
    if (me) tags.push('<span class="tag w">나</span>');
    if (X.ace === k) tags.push('<span class="tag y">에이스</span>');
    if (G.zone >= 0 && k === (G.zone + n / 2) % n) tags.push('<span class="tag">동기</span>');
    if (G.grudge.has(k)) tags.push('<span class="tag r">뒤끝</span>');
    if (r.bot) tags.push('<span class="tag">봇</span>');
    else if (G.flags[k] === 1) tags.push('<span class="tag">연결 끊김</span>'); else if (G.flags[k] === 2) tags.push('<span class="tag">자리 비움</span>');
    const chips = [];
    for (const key of Object.keys(FX_LABEL)) {
      const v = p.fx[key]; if (!v) continue;
      if (key === 'size') chips.push(`<span class="tag ${p.sm > 1 ? 'y' : 'r'}">${p.sm > 1 ? '인턴 지원' : '예산 삭감'} ${v}초</span>`);
      else chips.push(`<span class="tag ${key === 'reverse' || key === 'fog' || key === 'monday' ? 'r' : 'y'}">${FX_LABEL[key]} ${v}초</span>`);
    }
    if (p.fx.magnet) chips.push('<span class="tag y">검토 중</span>');
    if (p.fx.shred) chips.push('<span class="tag y">분쇄기</span>');
    if (p.aw) chips.push('<span class="tag r">호출당함</span>');
    const state = p.a ? pips(p.h, X.hp) : '<span class="stamp" style="font-size:13px;border-width:3px;padding:0 6px;transform:rotate(-3deg)">주말 출근</span>';
    return `<div class="panel ${me ? 'me' : ''} ${p.a ? '' : 'out'}" style="box-shadow:0 5px 0 ${p.a ? col : C.line}"><div class="row" style="gap:6px;min-width:0">${badge(r.id, 22)}<span class="nm">${esc(r.name)}</span>${tags.join('')}</div>
      <div class="st">${state}<span class="chips1">${chips.slice(0, 2).join('')}</span><span style="white-space:nowrap">고과 <b>${X.vp[r.id]}</b></span></div></div>`;
  };
  const sig = JSON.stringify([S ? S.p.map((p) => [p.h, p.a, p.sc, p.fx, p.aw, p.sm]) : 0, [...G.grudge], G.flags, G.zone]);
  if (sig === G.panelSig) return;
  G.panelSig = sig;
  $('pl').innerHTML = order.map(one).join(''); // 모두 왼쪽에 작게. 오른쪽은 채팅만
  // 내 멘탈을 크게
  const mh = $('myhp');
  if (mh) {
    if (G.zone < 0) mh.style.display = 'none';
    else {
      const me = S ? S.p[G.zone] : { h: X.hp, a: 1 };
      mh.className = 'myhp' + (me.a && me.h <= 1 ? ' danger' : '');
      mh.innerHTML = me.a
        ? `<span class="lab"><span>내 멘탈${me.h <= 1 ? ' · <b style="font-size:13px">위험! 한 번 더 놓치면 탈락</b>' : ''}</span><b>${me.h} / ${X.hp}</b></span><span class="bp">${Array.from({ length: X.hp }, (_, i) => `<i class="${i < me.h ? 'on' : ''}"></i>`).join('')}</span>`
        : '<span class="lab"><span>주말 출근 확정</span></span><span style="font-size:14px;line-height:1.5"><b class="yel">스페이스</b>를 누르면 나를 보낸 사람에게<br><b class="red">복수 호출</b>을 쏩니다 (5초마다)</span>';
    }
  }
}

// ---------- 채팅(사내 메신저) ----------
chatEl.innerHTML = '<div class="ct"><span>채팅</span><span>Enter 로 입력</span></div><div id="chatlog"></div><input type="text" id="chatin" maxlength="40" placeholder="메시지를 입력하고 Enter" autocomplete="off">';
function renderChat() { const lim = G.screen === 'lobby' ? 10 : G.screen === 'game' ? 22 : 3; $('chatlog').innerHTML = G.chat.slice(-lim).map((t) => `<div>${t}</div>`).join(''); }
function feed(html) { G.chat.push(html); if (G.chat.length > 40) G.chat.shift(); renderChat(); }
function onChat(msg) {
  feed(`${msg.id >= 0 ? badge(msg.id, 18) : ''} <b>${esc(msg.name)}</b> ${esc(msg.text)}`);
  if (G.screen === 'game' && msg.zone >= 0 && G.ctx) float(msg.zone, msg.text.slice(0, 16), '#fff', msg.taunt ? 22 : 17);
  sfx.click();
}
const who = (k) => (k >= 0 && G.ctx ? `${badge(G.ctx.roster[k].id, 18)} ${esc(G.ctx.roster[k].name)}` : '부장님');
const colOf = (k) => (k >= 0 && G.ctx ? C.players[G.ctx.roster[k].id] : '#fff');

// ---------- 상태 수신 ----------
function seatPos(k, r, off = 0) { const a = zoneCenter(k, G.ctx.n) + off; return [Math.cos(a) * r, Math.sin(a) * r]; }
function burst(x, y, color, count = 10, speed = 140) { for (let i = 0; i < count; i++) { const a = Math.random() * TAU, v = speed * (0.4 + Math.random()); G.fx.particles.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 0.5, max: 0.5, color, size: 5 + Math.random() * 5, rot: a }); } }
function float(k, text, color = C.yel, size = 22) { if (!G.ctx || k < 0) return; const off = G.snap ? G.snap.p[k].o : 0; const [x, y] = seatPos(k, RP - 44, off); G.fx.floats.push({ x, y, text, color, size, life: 1.3, max: 1.3 }); }
let tickAt = 0;

function onSnap(msg) {
  G.snap = msg; G.snapAt = performance.now();
  if (msg.fl) G.flags = msg.fl;
  G.moved = {}; for (const [id, a] of msg.mv) G.moved[id] = a;
  if (G.screen !== 'game' && (G.phase === 'play' || G.phase === 'count')) { ui.innerHTML = ''; G.screen = 'game'; buildHud(); }
  for (const ev of msg.ev || []) if (ev) onEvent(ev);
  updatePanels();
}

function onEvent(ev) {
  const X = G.ctx, n = X.n;
  switch (ev.e) {
    case 'line': G.line = ev.text; G.lineUntil = G.time + 3.2; { const b = $('bossline'); if (b) b.textContent = ev.text; } break;
    case 'tick': if (G.time - tickAt > 0.05) { tickAt = G.time; sfx.tick(); } break;
    case 'pad': sfx.pad(ev.s); break;
    case 'swing': if (ev.s === G.zone) sfx.swing(); break;
    case 'smash': sfx.smash(ev.c); float(ev.s, ev.c ? '참조 걸어서 반송!' : '책임 전가!', ev.c ? C.yel : '#fff', ev.c ? 26 : 22); G.fx.shake = Math.max(G.fx.shake, ev.c ? 9 : 5); break;
    case 'brk': sfx.brk(); burst(ev.x, ev.y, colOf(ev.by), 9); burst(ev.x, ev.y, C.block[ev.ty], 5, 90); break;
    case 'crack': sfx.crack(); G.flash[ev.id] = G.time + 0.09; break;
    case 'regen': G.flash[ev.id] = G.time + 0.18; break;
    case 'boom': burst(ev.x, ev.y, C.red, 24, 240); G.fx.shake = Math.max(G.fx.shake, 8); break;
    case 'bosshit': sfx.boss(); G.bossMood = 'hit'; G.bossMoodUntil = G.time + 0.45; G.bossWobble = 1; break;
    case 'coffee': sfx.coffee(); G.bossMood = 'hit'; G.bossMoodUntil = G.time + 0.8; G.bossWobble = 1.5; burst(0, 0, '#8B5A2B', 26, 220); break;
    case 'sudden': sfx.sudden(); G.call = '긴급 회의 소집!'; G.callRed = true; G.callUntil = G.time + 2.4; bgm('tense', true); break;
    case 'item': if (ev.s === G.zone) sfx.item(); float(ev.s, ST.ITEM_NAMES[ev.k], C.yel, 20); break;
    case 'trap': sfx.trap(); float(ev.s, ST.TRAP_NAMES[ev.k] + '!', C.red, 22); break;
    case 'shield': sfx.shield(); float(ev.s, '칼퇴!', C.yel, 26); break;
    case 'hold': float(ev.s, '검토 중…', '#fff', 20); break;
    case 'shot': sfx.shot(); break;
    case 'ghost': break;
    case 'decree': sfx.sudden(); G.call = ST.DECREES[ev.k]; G.callRed = true; G.callUntil = G.time + 2.6; G.fx.shake = Math.max(G.fx.shake, 10); break;
    case 'called': sfx.called(); float(ev.s, '잠깐 와봐!', C.red, 22); break;
    case 'goal': {
      const [x, y] = seatPos(ev.v, 196);
      G.fx.shake = Math.max(G.fx.shake, ev.out ? 16 : 10);
      if (ev.out) { sfx.out(); sfx.stamp(); G.fx.stamps.push({ x, y, text: '주말 출근 확정', size: n > 6 ? 18 : 24, rot: -8, life: 3, max: 3 }); }
      else { sfx.goal(); sfx.stamp(); G.fx.stamps.push({ x, y, text: ev.dmg > 1 ? '야근 +2' : '야근 +1', size: 24, rot: -9 + Math.random() * 6, life: 1.6, max: 1.6 }); }
      if (ev.v === G.zone) { G.hurtUntil = G.time + 0.7; float(ev.v, ev.out ? '탈락…' : `멘탈 -${ev.dmg || 1}`, C.red, 34); }
      if (ev.by >= 0) {
        if (ev.v === G.zone) G.grudge.add(ev.by);
        if (ev.by === G.zone) G.grudge.delete(ev.v);
        if (ev.grudge) { float(ev.by, '뒤끝 작렬!', C.red, 28); }
        if (ev.streak >= 2) { sfx.streak(); G.call = ST.STREAK_CALLS[Math.min(4, ev.streak)]; G.callRed = false; G.callUntil = G.time + 1.8; }
        if (ev.pts) float(ev.by, '+' + ev.pts, '#fff', 20);
      }
      break;
    }
    default: break;
  }
}

// ---------- 결과 화면 ----------
function showResult(R) {
  const X = G.ctx; G.screen = 'result';
  const n = X.n, w = R.ranking[0], next = R.nextArena ? ST.ARENAS[R.nextArena - 1] : null, A = ST.ARENAS[X.arena - 1];
  const maxVp = Math.max(1, ...R.vp);
  const rows = R.ranking.map((k, i) => {
    const st = i === 0 ? '<span class="stamp" style="font-size:18px;transform:rotate(-5deg)">칼퇴</span>' : i === n - 1 ? '<span class="stamp" style="font-size:18px;transform:rotate(-5deg)">야근 확정</span>' : '';
    const ex = (R.ace === k ? '<span class="tag y">내일 에이스</span>' : '') + (R.rookie === k && !R.last ? '<span class="tag" style="background:#4DA3FF;color:#0F1017">신입 배려: 칼퇴권</span>' : '');
    return `<div class="rrow ${k === G.seat ? 'me' : ''}" style="box-shadow:0 5px 0 ${C.players[k]};${n > 6 ? 'padding:3px 16px' : ''}"><span class="rk ${i === 0 ? 'yel' : ''}">${i + 1}등</span>${n > 6 ? badge(k, 26) : workerFig(k, n > 4 ? 38 : 50, i === n - 1)}<span class="nm">${esc(X.names[k].name)}</span>${k === G.seat ? '<span class="tag w">나</span>' : ''}${X.names[k].bot ? '<span class="tag">봇</span>' : ''}${ex}<span class="grow"></span>${st}<span class="sub" style="width:44px;text-align:right;font-weight:700">+${R.gains[k]}</span><span class="vpbar"><i style="width:${(R.vp[k] / maxVp) * 100}%;background:${C.players[k]}"></i></span><span class="big" style="font-size:24px;width:40px;text-align:right">${R.vp[k]}</span></div>`;
  }).join('');
  ui.innerHTML = `<div class="abs col" style="left:56px;top:0;width:400px;height:720px;justify-content:center;gap:16px">
      <div class="yel" style="font-weight:700">${A.day}요일 · ROUND ${R.ri + 1} · 오늘의 퇴근 현황</div>
      <h1 class="big" style="font-size:${X.names[w].name.length > 5 ? 64 : 84}px;line-height:1.05">${esc(X.names[w].name)}<br><span class="yel">칼퇴!</span></h1>
      <p style="font-size:16px;line-height:1.7">${R.reason === 'bell' ? '6시 정각, 퇴근 종이 울렸습니다.' : '혼자 살아남아 먼저 나갔습니다.'}<br><span class="sub">남은 멘탈 ${R.hpLeft[w]}칸 · 책임 전가 ${R.counters[w]}회 · 이번 라운드 ${R.scores[w]}점</span></p>
      <div class="bubble" style="align-self:flex-start;font-size:20px;padding:10px 16px">“${esc(X.names[w].name)} 씨는 일찍 가네?”</div></div>
    <div class="abs col" style="left:500px;top:${n > 6 ? 40 : 80}px;width:724px;gap:${n > 6 ? 6 : 12}px">
      <div class="row sub" style="justify-content:flex-end;gap:16px;font-size:13px;font-weight:700;padding-right:18px"><span>오늘 고과</span><span style="width:160px;text-align:right">누적 고과</span></div>${rows}
      <div class="row" style="justify-content:space-between;margin-top:8px"><div style="font-size:16px">${next ? `내일은 <b class="yel">${next.day}요일 · ${esc(next.name)}</b> — 남은 라운드 ${X.total - R.ri - 1}개 · 자리가 다시 섞입니다` : ''}</div>${G.host ? '<button class="btn small" data-act="skip">바로 넘기기 (스페이스)</button>' : ''}</div></div>`;
}

function showFinal(F) {
  const X = G.ctx; G.screen = 'final';
  const n = X.n, w = F.order[0], iWon = w === G.seat, myRank = F.order.indexOf(G.seat);
  const rows = F.order.map((k, i) => `<div class="rrow ${k === G.seat ? 'me' : ''}" style="box-shadow:0 4px 0 ${C.players[k]};padding:${n > 6 ? 3 : 7}px 16px"><span class="rk ${i === 0 ? 'yel' : ''}" style="font-size:22px;width:50px">${i + 1}등</span>${badge(k, n > 6 ? 24 : 30)}<span class="nm" style="font-size:${n > 6 ? 18 : 21}px">${esc(X.names[k].name)}</span><span class="tag ${i === 0 ? 'y' : i === n - 1 ? 'r' : ''}">${ST.titleFor(i, n)}</span><span class="grow"></span><span class="sub" style="font-size:14px">고과 <b style="color:var(--txt);font-size:17px">${F.vp[k]}</b></span><span class="sub" style="font-size:14px;width:104px;text-align:right">점수 <b style="color:var(--txt);font-size:17px">${F.tot[k].toLocaleString()}</b></span></div>`).join('');
  const rec = (label, r, unit) => (r.v > 0 ? `<div class="rec"><span class="sub" style="font-size:12px;font-weight:700">${label}</span><b>${esc(X.names[r.seat].name)}</b><span class="yel" style="font-size:13px;font-weight:700">${r.v}${unit}</span></div>` : '');
  const head = iWon ? `<div class="yel" style="font-weight:700">인사 발령 · VICTORY</div><div class="row" style="gap:20px"><h1 class="big" style="font-size:120px;line-height:1">승진!</h1><span class="stamp" style="font-size:34px;transform:rotate(-8deg)">부장 발령</span></div>`
    : `<div class="red" style="font-weight:700">인사 발령 · GAME OVER</div><div class="row" style="gap:20px"><h1 class="big" style="font-size:86px;line-height:1">GAME OVER</h1></div>${myRank >= 0 ? `<p style="font-size:20px">나는 <b class="yel">${myRank + 1}등 · ${ST.titleFor(myRank, n)}</b></p>` : ''}`;
  const btns = G.host ? `<button class="btn ghost small" data-act="tolobby">대기실로</button><button class="btn ghost small" data-act="rematch">다시 하기</button>${F.loser >= 0 ? '<button class="btn" data-act="spin">회식 벌칙 룰렛</button>' : ''}` : '<span class="sub" style="font-weight:700">방장이 다음을 고르는 중…</span><button class="btn ghost small" data-act="leave">나가기</button>';
  ui.innerHTML = `<div class="abs col" style="left:60px;top:54px;width:520px;gap:10px">${head}<p style="font-size:20px"><b class="yel">${esc(X.names[w].name)}</b> 님이 한 주 고과 1등으로 승진했습니다.</p></div>
    <div class="abs card row" style="left:60px;top:330px;width:500px;border-color:var(--yel);gap:16px;padding:18px 20px">${bossFig(120, 'smug', C.players[w])}<div class="col" style="gap:6px"><span class="sub" style="font-size:15px">그런데… 부장이 되자 사람이 변했다.</span><span class="big" style="font-size:28px;line-height:1.2">다음 판의 부장님은<br><span style="color:${C.players[w]}">“${esc(X.names[w].name)} 부장”</span></span></div></div>
    <div class="abs bubble" style="left:150px;top:498px;font-size:22px;transform:rotate(-2deg)">“자네들, 이거 금방 하지?”</div>
    <div class="abs col" style="left:620px;top:${n > 6 ? 30 : 84}px;width:604px;gap:${n > 6 ? 5 : 10}px">${rows}
      <div class="row" style="gap:8px;margin-top:6px">${rec('책임 전가 왕', F.rec.smash, '회')}${rec('야근 제조기', F.rec.goals, '명')}${rec('서류 파쇄왕', F.rec.blocks, '장')}${rec('뒤끝 왕', F.rec.grudge, '회')}${rec('토스 장인', F.rec.toss, '회')}</div>
      <div class="row" style="justify-content:flex-end;margin-top:12px">${btns}</div></div>`;
}

function showPenalty(P) {
  const X = G.ctx; G.screen = 'penalty';
  const cols = [C.players[3], C.players[1], C.players[2], C.players[4], C.players[5], C.players[8]];
  let svg = '<circle r="216" fill="#fff"/>';
  for (let i = 0; i < 6; i++) {
    const a0 = ((-120 + i * 60) * Math.PI) / 180, a1 = a0 + Math.PI / 3;
    svg += `<path d="M0 0L${(200 * Math.cos(a0)).toFixed(1)} ${(200 * Math.sin(a0)).toFixed(1)}A200 200 0 0 1 ${(200 * Math.cos(a1)).toFixed(1)} ${(200 * Math.sin(a1)).toFixed(1)}Z" fill="${cols[i]}" stroke="${C.dk}" stroke-width="4" stroke-linejoin="round"/>`;
    const ta = -90 + i * 60, flip = Math.cos((ta * Math.PI) / 180) < -0.01;
    svg += `<text transform="rotate(${flip ? ta + 180 : ta})" x="${flip ? -74 : 74}" y="7" ${flip ? 'text-anchor="end"' : ''} font-family="${FONT_BIG.replace(/"/g, "'")}" font-weight="900" font-size="${P.texts[i].length > 7 ? 16 : 21}" fill="${C.dk}">${esc(P.texts[i])}</text>`;
  }
  svg += `<circle r="50" fill="${C.surf}" stroke="${C.dk}" stroke-width="4"/>`;
  const loser = X.names[P.loser];
  ui.innerHTML = `<h1 class="big abs" style="left:64px;top:30px;font-size:56px">회식 벌칙 룰렛</h1>
    <div class="wheelwrap"><svg class="wheel" id="wheel" viewBox="-220 -220 440 440">${svg}</svg><div class="pointer"></div></div>
    <div class="abs col" style="left:632px;top:84px;width:584px;gap:20px">
      <div class="bubble" style="align-self:flex-start;transform:rotate(-2deg)">“꼴찌가 한마디 해야지?”</div>
      <div class="card col" style="gap:14px;box-shadow:0 6px 0 ${C.players[P.loser]}"><div class="row" style="gap:14px">${workerFig(P.loser, 80, true)}<div><div class="sub" style="font-size:15px;font-weight:700">최종 꼴찌 · 인턴 강등</div><div class="big" style="font-size:36px;line-height:1.1">${esc(loser.name)}</div></div></div>
        <div class="row" style="gap:18px;min-height:140px"><span class="big yel" id="penres" style="font-size:60px;line-height:1.05">두구두구…</span></div></div>
      <div class="row">${G.host ? '<button class="btn ghost small" data-act="respin">한 번 더 돌리기</button><button class="btn ghost small" data-act="tolobby">대기실로</button><button class="btn" data-act="rematch">다시 하기</button>' : '<span class="sub" style="font-weight:700">방장이 다음을 고르는 중…</span>'}</div></div>`;
  const wheel = $('wheel');
  requestAnimationFrame(() => requestAnimationFrame(() => { wheel.style.transform = `rotate(${360 * 5 - P.idx * 60}deg)`; }));
  let ticks = 0; const iv = setInterval(() => { sfx.spin(); if (++ticks > 34) clearInterval(iv); }, 120);
  setTimeout(() => { const el = $('penres'); if (el && G.screen === 'penalty') { el.innerHTML = `${esc(P.texts[P.idx])}!`; if (P.texts[P.idx].length > 6) el.style.fontSize = '42px'; el.insertAdjacentHTML('afterend', '<span class="stamp" style="font-size:34px;transform:rotate(10deg)">당첨</span>'); sfx.stamp(); sfx.streak(); } }, 4400);
}

// ---------- 오버레이 (메뉴 / 일시정지) ----------
function renderOverlay() {
  if (G.phase === 'bye') return;
  const vol = `<label class="col" style="gap:4px;font-weight:700;font-size:15px">볼륨 (내 기기만)<input type="range" id="vol" min="0" max="100" value="${Math.round(getVolume() * 100)}"></label>`;
  if (G.paused) {
    overlay.classList.add('on');
    if (G.resumeIn > 0) { overlay.innerHTML = `<div class="dim light"></div><div class="countnum" id="resnum">${Math.ceil(G.resumeIn)}</div>`; return; }
    overlay.innerHTML = `<div class="dim"></div><div class="modal"><div class="row" style="gap:14px">${bossFig(76)}<div><h1 class="big">부장님 통화 중</h1><div class="sub" style="font-size:14px">${G.hostGone ? '방장의 연결을 기다리는 중…' : '방장이 일시정지했습니다. 시계도 멈춰 있어요.'}</div></div></div>${vol}
      ${G.host ? '<button class="btn" data-act="resume">이어하기</button><button class="btn ghost" data-act="tolobby">대기실로</button>' : '<button class="btn ghost" data-act="leave">나가기</button>'}
      <div class="sub" style="font-size:13px;line-height:1.6">${G.host ? '이어하기를 누르면 모두의 화면에서 3초 카운트다운 후 다시 시작합니다.' : '방장이 이어하기를 누르면 3초 카운트다운 후 다시 시작합니다.'}</div></div>`;
    return;
  }
  if (G.menu) {
    overlay.classList.add('on');
    const inMatch = G.phase !== 'lobby' && G.phase !== 'title';
    overlay.innerHTML = `<div class="dim light"></div><div class="modal"><h1 class="big">메뉴</h1><div class="sub" style="font-size:14px">${G.host ? '' : '게임은 멈추지 않습니다.'}</div>${vol}<button class="btn" data-act="closeov">닫기</button>
      ${G.host ? (inMatch ? '<button class="btn ghost" data-act="tolobby">대기실로 (대전 중단)</button>' : '') : G.joined ? '<button class="btn ghost" data-act="leave">나가기</button>' : ''}</div>`;
    return;
  }
  overlay.classList.remove('on'); overlay.innerHTML = '';
}

function toggleMenu() {
  if (G.phase === 'bye' || overlay.querySelector('.pt')) return;
  if (G.paused) return;
  if (G.host && (G.phase === 'play' || G.phase === 'count')) { send({ m: 'pause' }); return; }
  G.menu = !G.menu; renderOverlay();
}

// ---------- 버튼 ----------
document.addEventListener('click', (e) => {
  unlock();
  const t = e.target.closest('[data-act]');
  if (!t) return;
  const a = t.dataset.act, seat = +t.dataset.seat, v = t.dataset.v;
  sfx.click();
  switch (a) {
    case 'join': { const name = ($('nick').value || '').trim().slice(0, 8); if (!name) { say('닉네임을 입력해 주세요.'); $('nick').focus(); return; } if (!G.online) { say('서버에 연결하는 중입니다…'); return; } G.name = name; store.set('f559.name' + tabKey, name); send({ m: 'hello', cid, name }); break; }
    case 'story': showStory(); break;
    case 'howto': G.localPage = true; showHowto({ rounds: 0 }); break;
    case 'closestory': showTitle(); break;
    case 'skip': send({ m: 'skip' }); break;
    case 'copy': if (navigator.clipboard) navigator.clipboard.writeText(v).then(() => say('주소를 복사했습니다.'), () => say(v)); else say(v, 6000); break;
    case 'botadd': send({ m: 'bot', act: 'add', seat }); break;
    case 'botdel': send({ m: 'bot', act: 'del', seat }); break;
    case 'botlevel': send({ m: 'bot', act: 'level', seat }); break;
    case 'botfill': send({ m: 'bot', act: 'fill' }); break;
    case 'kick': send({ m: 'kick', seat }); break;
    case 'sit': send({ m: 'seat', seat }); break;
    case 'ready': { const s = G.lobby.seats[G.seat]; send({ m: 'ready', v: !(s && s.ready) }); sfx.stamp(); break; }
    case 'cfgplayers': send({ m: 'cfg', players: +v }); break;
    case 'cfglen': send({ m: 'cfg', len: +v }); break;
    case 'cfgpen': send({ m: 'cfg', pen: v === '1' }); break;
    case 'pentexts': penaltyEditor(); break;
    case 'savetexts': send({ m: 'cfg', texts: [...overlay.querySelectorAll('.pt')].map((i) => i.value) }); overlay.classList.remove('on'); overlay.innerHTML = ''; break;
    case 'closeov': G.menu = false; overlay.classList.remove('on'); overlay.innerHTML = ''; break;
    case 'start': send({ m: 'start' }); break;
    case 'menu': toggleMenu(); break;
    case 'resume': send({ m: 'resume' }); break;
    case 'tolobby': send({ m: 'tolobby' }); G.menu = false; break;
    case 'leave': send({ m: 'leave' }); G.menu = false; break;
    case 'spin': send({ m: 'spin' }); break;
    case 'respin': send({ m: 'respin' }); break;
    case 'rematch': send({ m: 'rematch' }); break;
    case 'reload': location.reload(); break;
    default: break;
  }
});
document.addEventListener('input', (e) => { if (e.target.id === 'vol') { unlock(); setVolume(e.target.value / 100); } });

// ---------- 입력 ----------
const typing = () => document.activeElement && document.activeElement.tagName === 'INPUT' && document.activeElement.type === 'text';
addEventListener('keydown', (e) => {
  unlock();
  if (e.key === 'Escape') { if (typing()) document.activeElement.blur(); else toggleMenu(); return; }
  if (typing()) {
    const el = document.activeElement;
    if (e.key === 'Enter' && el.id === 'nick') document.querySelector('[data-act=join]').click();
    else if (e.key === 'Enter' && el.id === 'chatin') { const text = el.value.trim(); if (text) send({ m: 'chat', text }); el.value = ''; if (G.screen === 'game') el.blur(); }
    return;
  }
  if (G.host && (e.code === 'Space' || e.key === 'Enter') && (G.phase === 'story' || G.phase === 'intro' || G.phase === 'result') && !G.localPage) { e.preventDefault(); send({ m: 'skip' }); return; }
  if (e.key === 'Enter' && G.joined && getComputedStyle(chatEl).display !== 'none') { e.preventDefault(); $('chatin').focus(); return; }
  if (G.screen === 'game' && /^Digit[1-4]$/.test(e.code) && !e.repeat) { send({ m: 'taunt', i: +e.code.slice(5) - 1 }); return; }
  if (e.code === 'ArrowLeft' || e.code === 'KeyA') { G.keys.l = true; G.useMouse = false; e.preventDefault(); }
  else if (e.code === 'ArrowRight' || e.code === 'KeyD') { G.keys.r = true; G.useMouse = false; e.preventDefault(); }
  else if (e.code === 'Space' || e.code === 'KeyW' || e.code === 'ArrowUp') { e.preventDefault(); if (!e.repeat) smash(true); }
});
addEventListener('keyup', (e) => { if (e.code === 'ArrowLeft' || e.code === 'KeyA') G.keys.l = false; else if (e.code === 'ArrowRight' || e.code === 'KeyD') G.keys.r = false; else if (e.code === 'Space' || e.code === 'KeyW' || e.code === 'ArrowUp') smashHold(false); });
addEventListener('blur', () => { G.keys.l = G.keys.r = false; smashHold(false); });
addEventListener('mouseup', () => smashHold(false));

function pointerTarget(clientX) {
  const rect = stage.getBoundingClientRect();
  const x = (clientX - rect.left) / scale - GX;
  return -Math.asin(Math.max(-1, Math.min(1, x / RP)));
}
const inGame = () => G.screen === 'game' && G.zone >= 0 && (G.phase === 'play' || G.phase === 'count');
// 누르는 순간 한 번 알리고, 누르고 있는 동안은 '누르는 중'으로 표시해 둔다 (닿는 순간 자동 발동)
let holding = false;
function smashHold(v) { if (holding === v) return; holding = v; if (G.joined) send({ m: 'smh', v: v ? 1 : 0 }); }
function smash(hold) { if (inGame() && G.phase === 'play' && !G.paused) { send({ m: 'sm' }); if (hold) smashHold(true); } }
stage.addEventListener('mousemove', (e) => { if (!inGame()) return; G.mouseTg = pointerTarget(e.clientX); G.useMouse = true; });
stage.addEventListener('mousedown', (e) => { unlock(); if (inGame() && !e.target.closest('button,input')) smash(true); });
let moveTouch = null;
stage.addEventListener('touchstart', (e) => {
  unlock();
  if (!inGame() || e.target.closest('button,input')) return;
  e.preventDefault();
  for (const t of e.changedTouches) { if (moveTouch === null) { moveTouch = t.identifier; G.mouseTg = pointerTarget(t.clientX); G.useMouse = true; } else smash(); }
}, { passive: false });
stage.addEventListener('touchmove', (e) => { for (const t of e.changedTouches) if (t.identifier === moveTouch) { G.mouseTg = pointerTarget(t.clientX); e.preventDefault(); } }, { passive: false });
const endTouch = (e) => { for (const t of e.changedTouches) if (t.identifier === moveTouch) moveTouch = null; };
stage.addEventListener('touchend', endTouch); stage.addEventListener('touchcancel', endTouch);

function sendInput(now) {
  const d = G.useMouse ? 0 : (G.keys.l ? 1 : 0) - (G.keys.r ? 1 : 0); // 화면 왼쪽 = 각도가 커지는 쪽
  const tg = G.useMouse && G.mouseTg != null ? Math.round(G.mouseTg * 1000) / 1000 : null;
  G.my.in.d = d; G.my.in.tg = tg;
  const sig = d + '|' + tg;
  if (sig !== G.lastSent || now - G.lastSentAt > 400) { if (sig !== G.lastSent || tg != null || d) send({ m: 'in', d, tg }); G.lastSent = sig; G.lastSentAt = now; }
}

// ---------- 타이틀 배경용 시연 ----------
function demoStep(dt) {
  if (!G.demo || G.demo.over) { G.demo = createRound({ n: 4, arena: 5 }); G.demoLayout = blockLayout(G.demo); }
  const S = G.demo;
  let acc = Math.min(dt, 0.05);
  while (acc > 0) { for (const p of S.players) if (p.alive) botThink(S, p, 'hard'); step(S, 1 / 120); acc -= 1 / 120; }
  S.events.length = 0;
}

// ---------- 매 프레임 ----------
let lastT = performance.now(), clockT = 0;
function frame(nowMs) {
  const dt = Math.min(0.05, (nowMs - lastT) / 1000); lastT = nowMs; G.time += dt;
  ctx2d.clearRect(0, 0, 1280, 720);

  // 효과 갱신
  const fx = G.fx;
  fx.shake = Math.max(0, fx.shake - dt * 40);
  for (const q of fx.particles) { q.x += q.vx * dt; q.y += q.vy * dt; q.vx *= 0.96; q.vy *= 0.96; q.life -= dt; q.rot += dt * 6; }
  fx.particles = fx.particles.filter((q) => q.life > 0);
  for (const s of fx.stamps) s.life -= dt; fx.stamps = fx.stamps.filter((s) => s.life > 0);
  for (const f of fx.floats) f.life -= dt; fx.floats = fx.floats.filter((f) => f.life > 0);
  G.bossWobble = Math.max(0, G.bossWobble - dt * 4);

  if (G.screen === 'title') {
    demoStep(dt);
    const snap = snapshot(G.demo); snap.sd = 0;
    drawArena(ctx2d, 950, 360, { n: 4, me: -1, snap, layout: G.demoLayout, moved: Object.fromEntries(snap.mv), time: G.time, ext: 0, hideLabels: true, bossMood: 'smug', ace: -1 });
    // 제목 시계: 5:57 → 5:58 → 5:59 (빨갛게)
    clockT = (clockT + dt) % 5.2;
    const el = $('tclock'), box = $('tclockbox');
    if (el) { const v = clockT < 1.3 ? '5:57' : clockT < 2.6 ? '5:58' : '5:59'; if (el.textContent !== v) { el.textContent = v; if (v === '5:59') sfx.tick(); } box.classList.toggle('hot', v === '5:59'); }
  } else if (G.screen === 'game' && G.ctx) {
    const X = G.ctx, S = G.snap, n = X.n;
    const running = G.phase === 'play' && !G.paused;
    if (S && G.zone >= 0 && S.p[G.zone].a && !G.paused && (G.phase === 'play' || G.phase === 'count')) {
      sendInput(nowMs);
      const sp = S.p[G.zone], my = G.my;
      my.awayUntil = sp.aw ? 2 : 0; my.mondayUntil = sp.fx.monday ? 2 : 0; my.reverseUntil = sp.fx.reverse ? 2 : 0; my.sizeMul = sp.sm; my.sizeUntil = 2;
      stepPaddle(my, n, dt, 1);
      const err = sp.o - my.off;
      if (Math.abs(err) > 0.3) my.off = sp.o; else if (!my.in.d && my.in.tg == null) my.off += err * Math.min(1, dt * 8); else my.off += err * Math.min(1, dt * 1.5);
    } else if (S && G.zone >= 0) G.my.off = S.p[G.zone].o;
    const mood = G.time < G.bossMoodUntil ? G.bossMood : null;
    drawArena(ctx2d, GX, GY, {
      n, me: G.zone, snap: S, layout: X.layout, moved: G.moved, roster: X.roster, time: G.time, ext: running ? (nowMs - G.snapAt) / 1000 : 0,
      myOff: S && G.zone >= 0 && S.p[G.zone].a ? G.my.off : null, ace: X.ace, fx, flash: G.flash, grudge: G.grudge, bossMood: mood, bossWobble: G.bossWobble,
      bossTie: X.bossColor >= 0 ? C.players[X.bossColor] : C.red, colors: X.roster.map((r) => C.players[r.id]),
      showMe: G.phase === 'count' || G.time < G.showMeUntil,
    });
    // 멘탈을 잃었거나 1칸 남았으면 화면 가장자리가 붉어진다
    const myP = S && G.zone >= 0 ? S.p[G.zone] : null, hurt = G.time < G.hurtUntil ? (G.hurtUntil - G.time) / 0.7 : 0, low = myP && myP.a && myP.h <= 1 ? 0.22 + 0.12 * Math.sin(G.time * 6) : 0;
    if (hurt || low) { const g = ctx2d.createRadialGradient(640, 360, 260, 640, 360, 760); g.addColorStop(0, 'rgba(255,77,94,0)'); g.addColorStop(1, `rgba(255,77,94,${Math.max(hurt * 0.75, low)})`); ctx2d.fillStyle = g; ctx2d.fillRect(0, 0, 1280, 720); }
    // 상단 시계
    if (S && $('gclock')) {
      const t = S.t, left = Math.max(0, TIME.ROUND - t);
      $('gclock').textContent = ST.officeClock((t * 180) / TIME.ROUND);
      $('gleft').textContent = `퇴근까지 ${Math.floor(left / 60)}:${String(Math.floor(left % 60)).padStart(2, '0')}`;
      $('gbar').style.width = Math.min(120, (t / TIME.ROUND) * 120) + 'px';
      $('topbar').classList.toggle('hot', !!S.sd);
      const st = $('smashstat');
      if (G.zone >= 0 && S.p[G.zone].a) { const cd = S.p[G.zone].cd; const txt = cd > 0 ? `<span class="tag">책임 전가 ${cd.toFixed(1)}초 후</span>` : '<span class="tag y">책임 전가 준비 완료 (스페이스 꾹)</span>'; if (st.dataset.v !== txt) { st.dataset.v = txt; st.innerHTML = txt; } }
      else if (G.zone >= 0) { const g = S.p[G.zone].g; const txt = g > 0 ? `<span class="tag">복수 호출 ${g.toFixed(1)}초 후</span>` : '<span class="tag r">복수 호출 준비 (스페이스)</span>'; if (st.dataset.v !== txt) { st.dataset.v = txt; st.innerHTML = txt; } }
      // 메신저 폭탄(안개): 내 화면에만
      const fog = $('fogbox'), fogOn = G.zone >= 0 && S.p[G.zone].fx.fog > 0;
      if (fogOn && !fog.dataset.on) { fog.dataset.on = '1'; fog.innerHTML = Array.from({ length: 9 }, (_, i) => `<div class="fogpop" style="left:${470 + ((i * 97) % 300)}px;top:${520 + ((i * 53) % 110)}px;transform:rotate(${(i * 37) % 14 - 7}deg)">${esc(ST.FOG_POPUPS[i % ST.FOG_POPUPS.length])}</div>`).join(''); }
      else if (!fogOn && fog.dataset.on) { delete fog.dataset.on; fog.innerHTML = ''; }
    }
    // 큰 외침
    const cb = $('callbox');
    if (cb) { const on = G.call && G.time < G.callUntil; const html = on ? `<div class="call ${G.callRed ? 'r' : ''}">${esc(G.call)}</div>` : ''; if (cb.dataset.v !== html) { cb.dataset.v = html; cb.innerHTML = html; } }
    // 시작 카운트다운
    if (G.phase === 'count' && !G.paused) {
      const leftN = Math.ceil(TIME.COUNTDOWN - (nowMs - G.countFrom) / 1000);
      if (leftN !== G.lastCount && leftN > 0) { G.lastCount = leftN; sfx.count(); overlay.classList.add('on'); overlay.innerHTML = `<div class="countnum">${leftN}</div>`; overlay.style.pointerEvents = 'none'; }
    } else if (overlay.style.pointerEvents === 'none') { overlay.style.pointerEvents = ''; if (!G.paused && !G.menu) { overlay.classList.remove('on'); overlay.innerHTML = ''; } }
  }
  // 다시 시작 카운트다운
  if (G.paused && G.resumeIn > 0) {
    const leftN = Math.ceil(G.resumeIn - (nowMs - G.resumeAt) / 1000), el = $('resnum');
    if (el && leftN > 0 && leftN !== G.lastCount) { G.lastCount = leftN; el.textContent = leftN; sfx.count(); }
  }
  if (stage.dataset.screen !== G.screen) { stage.dataset.screen = G.screen; renderChat(); }
  requestAnimationFrame(frame);
}

showTitle();
connect();
requestAnimationFrame(frame);
