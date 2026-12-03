// 방 하나: 대기실(자리, 방장, 준비, 봇)과 대전 진행(라운드, 고과, 일시정지, 재접속)을 맡는다.
import { createRound, step, snapshot, blockLayout, pressSmash, stepPaddle } from '../shared/sim.js';
import { botThink, botGhost } from '../shared/bot.js';
import { BY_PLAYERS, PLAYER_COUNTS, TIME, CHAT, LENGTHS } from '../shared/config.js';
import { BOT_NAMES, PENALTIES, TAUNTS, bossLine } from '../shared/story.js';

const LEVELS = ['easy', 'normal', 'hard'];
const cleanName = (v) => String(v ?? '').replace(/[\u0000-\u001f<>&"'`]/g, '').trim().slice(0, 8);
const cleanChat = (v) => String(v ?? '').replace(/[\u0000-\u001f]/g, '').trim().slice(0, CHAT.MAX);
const cleanText = (v) => String(v ?? '').replace(/[\u0000-\u001f<>&"'`]/g, '').trim().slice(0, 14);

export class Room {
  constructor(info) {
    this.info = info;
    this.clients = new Set();
    this.reset();
    this.last = Date.now(); this.acc = 0; this.frame = 0;
    setInterval(() => this.tick(), 1000 / 60);
  }

  reset() {
    this.phase = 'lobby'; this.timer = 0; this.paused = false; this.resumeIn = 0; this.hostGone = 0;
    this.hostCid = null; this.hostName = '';
    this.cfg = { players: 4, len: 3, pen: true, texts: [...PENALTIES] };
    this.howtoShown = false;
    this.seats = new Array(4).fill(null);
    this.match = null; this.S = null; this.ctx = null; this.phaseMsg = null; this.lineAt = 0;
  }

  // ---------- 접속 ----------
  connect(sock, local) {
    const c = { sock, local, cid: null, name: '', host: false, seat: -1, joined: false, lastActive: Date.now(), chatAt: 0 };
    this.clients.add(c);
    sock.on('message', (text) => { let msg; try { msg = JSON.parse(text); } catch { return; } if (msg && typeof msg.m === 'string') { try { this.onMsg(c, msg); } catch (e) { console.error('메시지 처리 오류:', e); } } });
    sock.on('close', () => this.drop(c));
  }

  send(c, obj) { c.sock.send(JSON.stringify(obj)); }
  broadcast(obj) { const text = JSON.stringify(obj); for (const c of this.clients) if (c.joined) c.sock.send(text); }

  findSeat(cid) {
    if (this.match) return this.match.roster.findIndex((r) => !r.bot && r.cid === cid);
    return this.seats.findIndex((s) => s && s.t === 'h' && s.cid === cid);
  }

  onMsg(c, msg) {
    const host = c.host;
    switch (msg.m) {
      case 'who': {
        c.cid = String(msg.cid || '').slice(0, 40) || null;
        const canHost = c.local && (!this.hostCid || this.hostCid === c.cid);
        this.send(c, { m: 'welcome', canHost, hostName: this.hostName, known: c.cid ? this.findSeat(c.cid) >= 0 || this.hostCid === c.cid : false, phase: this.phase });
        break;
      }
      case 'hello': this.hello(c, msg); break;
      case 'name': if (c.joined && this.phase === 'lobby' && c.seat >= 0) { const n = cleanName(msg.name); if (n) { c.name = n; this.seats[c.seat].name = n; if (host) this.hostName = n; this.sendLobby(); } } break;
      case 'seat': if (c.joined && this.phase === 'lobby') this.moveSeat(c, msg.seat | 0); break;
      case 'ready': if (c.joined && this.phase === 'lobby' && c.seat >= 0) { this.seats[c.seat].ready = !!msg.v; this.sendLobby(); } break;
      case 'cfg': if (host && this.phase === 'lobby') this.setCfg(msg); break;
      case 'bot': if (host && this.phase === 'lobby') this.botOp(msg); break;
      case 'kick': if (host && this.phase === 'lobby') this.kick(msg.seat | 0); break;
      case 'start': if (host && this.phase === 'lobby') this.startMatch(false); break;
      case 'chat': this.chat(c, cleanChat(msg.text), false); break;
      case 'taunt': if (TAUNTS[msg.i | 0]) this.chat(c, TAUNTS[msg.i | 0], true); break;
      case 'in': this.input(c, msg); break;
      case 'sm': if (this.phase === 'play' && !this.paused && c.seat >= 0 && this.S) { this.active(c); pressSmash(this.S, this.match.zone[c.seat]); } break;
      case 'smh': if (c.seat >= 0 && this.S && this.match && (this.phase === 'play' || this.phase === 'count')) { const p = this.S.players[this.match.zone[c.seat]]; if (p) p.smashHold = !!msg.v; } break;
      case 'pause': if (host && (this.phase === 'play' || this.phase === 'count') && !this.paused) { this.paused = true; this.resumeIn = 0; this.broadcast({ m: 'pause', on: true, resume: 0 }); } break;
      case 'resume': if (host && this.paused && !this.resumeIn) { this.resumeIn = TIME.RESUME; this.broadcast({ m: 'pause', on: true, resume: TIME.RESUME }); } break;
      case 'skip': if (host && (this.phase === 'story' || this.phase === 'intro' || this.phase === 'result')) this.timer = 0; break;
      case 'spin': if (host && this.phase === 'final' && this.match.final.loser >= 0) { const idx = Math.floor(Math.random() * 6); this.setPhase('penalty', 0, { idx, texts: this.cfg.texts, loser: this.match.final.loser }); } break;
      case 'respin': if (host && this.phase === 'penalty') { const idx = Math.floor(Math.random() * 6); this.setPhase('penalty', 0, { idx, texts: this.cfg.texts, loser: this.match.final.loser }); } break;
      case 'rematch': if (host && (this.phase === 'final' || this.phase === 'penalty')) this.startMatch(true); break;
      case 'tolobby': if (host && this.phase !== 'lobby') this.toLobby(); break;
      case 'leave': if (!host) this.leave(c); break;
      default: break;
    }
  }

  hello(c, msg) {
    if (!c.cid) c.cid = String(msg.cid || '').slice(0, 40) || 'x' + Math.random().toString(36).slice(2);
    c.name = cleanName(msg.name) || '사원' + Math.floor(Math.random() * 90 + 10);
    c.joined = true; c.lastActive = Date.now();
    if (c.local && (!this.hostCid || this.hostCid === c.cid)) {
      c.host = true; this.hostCid = c.cid; this.hostName = c.name;
      if (this.hostGone) { this.hostGone = 0; if (this.paused) { this.resumeIn = TIME.RESUME; this.broadcast({ m: 'pause', on: true, resume: TIME.RESUME }); } }
    }
    for (const o of this.clients) if (o !== c && o.cid === c.cid) { o.joined = false; o.seat = -1; o.sock.close(); } // 같은 기기의 예전 접속은 닫는다
    let seat = this.findSeat(c.cid);
    if (this.match) {
      if (seat >= 0) { const r = this.match.roster[seat]; r.conn = true; r.afk = false; r.name = r.name || c.name; }
    } else if (seat >= 0) { this.seats[seat].name = c.name; this.seats[seat].conn = true; }
    else {
      seat = this.seats.indexOf(null);
      if (seat < 0) seat = this.seats.findLastIndex((s) => s && s.t === 'b');
      if (seat >= 0) this.seats[seat] = { t: 'h', cid: c.cid, name: c.name, ready: false, conn: true };
    }
    c.seat = seat;
    this.send(c, { m: 'hello', cid: c.cid, host: c.host, seat, name: c.name });
    this.sendLobby();
    if (this.phase !== 'lobby') {
      if (this.ctx) this.send(c, { ...this.ctx, you: seat >= 0 ? this.match.zone[seat] : -1 });
      if (this.phaseMsg) this.send(c, { ...this.phaseMsg, late: true });
      if (this.paused) this.send(c, { m: 'pause', on: true, resume: this.resumeIn });
    }
  }

  drop(c) {
    if (!this.clients.has(c)) return;
    this.clients.delete(c);
    if (!c.joined) return;
    if (c.host) {
      this.hostGone = TIME.HOST_GRACE;
      if ((this.phase === 'play' || this.phase === 'count') && !this.paused) { this.paused = true; this.resumeIn = 0; this.broadcast({ m: 'pause', on: true, resume: 0, hostGone: true }); }
      if (c.seat >= 0 && this.match) this.match.roster[c.seat].conn = false;
      return;
    }
    if (c.seat < 0) return;
    if (this.match) this.match.roster[c.seat].conn = false;
    else { this.seats[c.seat] = null; this.sendLobby(); }
  }

  leave(c) {
    if (c.seat >= 0) { if (this.match) this.match.roster[c.seat].conn = false, this.match.roster[c.seat].cid = null; else this.seats[c.seat] = null; }
    c.seat = -1; c.joined = false;
    this.send(c, { m: 'left' });
    this.sendLobby();
  }

  // ---------- 대기실 ----------
  seatsView() {
    return this.seats.map((s) => (s ? { t: s.t, name: s.name, ready: !!s.ready, level: s.level, host: s.t === 'h' && s.cid === this.hostCid } : null));
  }
  canStart() { return true; } // 출근 도장을 안 찍은 사람이 있어도 방장은 바로 시작할 수 있다
  chat(c, text, taunt) {
    const now = Date.now();
    if (!c.joined || !text || now - c.chatAt < CHAT.GAP) return;
    c.chatAt = now;
    const zone = this.match && c.seat >= 0 && this.phase !== 'lobby' ? this.match.zone[c.seat] : -1;
    this.broadcast({ m: 'chat', id: c.seat, zone, name: c.name, text, taunt });
  }
  sendLobby() {
    const { addrs, port, pub } = this.info();
    const base = { m: 'lobby', pub: !!pub, cfg: this.cfg, seats: this.seatsView(), hostName: this.hostName, canStart: this.canStart(), addrs, port, phase: this.phase };
    for (const c of this.clients) if (c.joined) this.send(c, { ...base, seat: c.seat, host: c.host });
  }
  resync() { for (const c of this.clients) if (c.joined) c.seat = this.findSeat(c.cid); }

  moveSeat(c, to) {
    if (c.seat < 0 || to < 0 || to >= this.seats.length || this.seats[to]) return;
    this.seats[to] = this.seats[c.seat]; this.seats[c.seat] = null; c.seat = to;
    this.sendLobby();
  }
  setCfg(msg) {
    if (PLAYER_COUNTS.includes(msg.players) && msg.players !== this.cfg.players) {
      const humans = this.seats.filter((s) => s && s.t === 'h');
      if (msg.players >= humans.length) {
        const bots = this.seats.filter((s) => s && s.t === 'b');
        const next = humans.concat(bots).slice(0, msg.players);
        while (next.length < msg.players) next.push(null);
        this.seats = next; this.cfg.players = msg.players; this.resync();
      }
    }
    if (LENGTHS[msg.len]) this.cfg.len = msg.len;
    if (typeof msg.pen === 'boolean') this.cfg.pen = msg.pen;
    if (Array.isArray(msg.texts) && msg.texts.length === 6) this.cfg.texts = msg.texts.map((t, i) => cleanText(t) || PENALTIES[i]);
    this.sendLobby();
  }
  botName() { const used = new Set(this.seats.filter(Boolean).map((s) => s.name)); return BOT_NAMES.find((n) => !used.has(n)) || '봇'; }
  botOp(msg) {
    if (msg.act === 'fill') { for (let i = 0; i < this.seats.length; i++) if (!this.seats[i]) this.seats[i] = { t: 'b', name: this.botName(), level: 'normal' }; this.sendLobby(); return; }
    const i = msg.seat | 0, s = this.seats[i];
    if (i < 0 || i >= this.seats.length) return;
    if (msg.act === 'add' && !s) this.seats[i] = { t: 'b', name: this.botName(), level: 'normal' };
    else if (msg.act === 'del' && s && s.t === 'b') this.seats[i] = null;
    else if (msg.act === 'level' && s && s.t === 'b') s.level = LEVELS[(LEVELS.indexOf(s.level) + 1) % 3];
    this.sendLobby();
  }
  kick(i) {
    const s = this.seats[i];
    if (!s || s.t !== 'h' || s.cid === this.hostCid) return;
    this.seats[i] = null;
    for (const c of this.clients) if (c.cid === s.cid) { c.seat = -1; c.joined = false; this.send(c, { m: 'left', kicked: true }); }
    this.sendLobby();
  }
  toLobby() {
    this.phase = 'lobby'; this.match = null; this.S = null; this.ctx = null; this.phaseMsg = null; this.paused = false; this.resumeIn = 0;
    for (const s of this.seats) if (s && s.t === 'h') s.ready = false;
    const online = new Set([...this.clients].filter((c) => c.joined).map((c) => c.cid));
    this.seats = this.seats.map((s) => (s && s.t === 'h' && !online.has(s.cid) ? null : s));
    this.resync();
    this.broadcast({ m: 'phase', p: 'lobby' });
    this.sendLobby();
  }

  // ---------- 대전 ----------
  startMatch(rematch) {
    const prev = this.match;
    for (let i = 0; i < this.seats.length; i++) if (!this.seats[i]) this.seats[i] = { t: 'b', name: this.botName(), level: 'normal' };
    const n = this.cfg.players;
    const online = new Set([...this.clients].filter((c) => c.joined).map((c) => c.cid));
    const roster = this.seats.map((s) => ({ name: s.name, bot: s.t === 'b', level: s.level || 'normal', cid: s.cid || null, conn: s.t === 'b' || online.has(s.cid), afk: false }));
    this.match = {
      n, roster, rounds: [...LENGTHS[this.cfg.len]], ri: 0,
      vp: new Array(n).fill(0), tot: new Array(n).fill(0), ace: -1, rookie: -1, final: null, perm: null, zone: [...Array(n).keys()],
      stats: roster.map(() => ({ smash: 0, goals: 0, blocks: 0, toss: 0, grudge: 0 })), bossName: null, bossColor: -1,
    };
    if (rematch && prev && prev.final && prev.n === n) {
      const w = prev.final.order[0];
      this.match.bossName = prev.roster[w].name; this.match.bossColor = w; this.match.ace = prev.final.order[1] ?? -1;
    }
    this.resync();
    const now = Date.now();
    for (const c of this.clients) c.lastActive = now;
    this.ctx = null; this.S = null;
    // 게임 방법은 방을 연 뒤 첫 대전에만 보여준다
    if (!this.howtoShown) { this.howtoShown = true; this.setPhase('story', TIME.STORY, { rounds: this.match.rounds.length, n }); }
    else this.beginIntro();
  }

  beginIntro() {
    const M = this.match, arena = M.rounds[M.ri], n = M.n;
    // 라운드마다 자리를 다시 섞는다. perm[자리] = 사람 번호, zone[사람 번호] = 자리
    const prev = M.perm;
    let perm;
    for (let tries = 0; tries < 20; tries++) {
      perm = [...Array(n).keys()];
      for (let i = n - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [perm[i], perm[j]] = [perm[j], perm[i]]; }
      // 원탁이라 돌려서 같으면 같은 배치다. 이웃이 실제로 바뀌었는지 본다
      if (n <= 2 || !prev) break;
      const k = perm.indexOf(prev[0]);
      if (!prev.every((id, z) => perm[(k + z) % n] === id)) break;
    }
    M.perm = perm; M.zone = new Array(n); perm.forEach((id, z) => { M.zone[id] = z; });
    this.S = createRound({ n, arena, aceSeat: M.ace >= 0 ? M.zone[M.ace] : -1, rookieSeat: M.rookie >= 0 ? M.zone[M.rookie] : -1 });
    this.S.events.length = 0;
    this.ctx = {
      m: 'ctx', n, ri: M.ri, total: M.rounds.length, arena, hp: BY_PLAYERS[n].hp, layout: blockLayout(this.S),
      roster: perm.map((id) => ({ name: M.roster[id].name, bot: M.roster[id].bot, id })), names: M.roster.map((r) => ({ name: r.name, bot: r.bot })),
      vp: M.vp, tot: M.tot, ace: M.ace >= 0 ? M.zone[M.ace] : -1, rookie: M.rookie >= 0 ? M.zone[M.rookie] : -1,
      bossName: M.bossName, bossColor: M.bossColor,
    };
    for (const c of this.clients) if (c.joined) this.send(c, { ...this.ctx, you: c.seat >= 0 ? M.zone[c.seat] : -1 });
    this.setPhase('intro', TIME.INTRO, {});
  }

  setPhase(p, timer, data) {
    this.phase = p; this.timer = timer;
    this.phaseMsg = { m: 'phase', p, t: timer, ...data };
    for (const c of this.clients) if (c.joined) this.send(c, { ...this.phaseMsg, seat: c.seat, host: c.host });
  }

  input(c, msg) {
    if (c.seat < 0 || !this.S || (this.phase !== 'play' && this.phase !== 'count')) return;
    const p = this.S.players[this.match.zone[c.seat]];
    if (!p) return;
    const d = msg.d === 1 || msg.d === -1 ? msg.d : 0;
    const tg = typeof msg.tg === 'number' && Number.isFinite(msg.tg) ? Math.max(-3.2, Math.min(3.2, msg.tg)) : null;
    if (d !== p.in.d || (tg !== null && Math.abs(tg - (p.in.tg ?? 99)) > 0.004)) this.active(c);
    p.in.d = d; p.in.tg = tg;
  }
  active(c) { c.lastActive = Date.now(); const r = this.match && this.match.roster[c.seat]; if (r && r.afk) r.afk = false; }

  say(kind, name, force) {
    const now = Date.now();
    if (!force && now - this.lineAt < 2600) return null;
    this.lineAt = now;
    return { e: 'line', text: bossLine(kind, name) };
  }

  collect() {
    const S = this.S, M = this.match, out = [];
    const nameOf = (z) => (M.roster[M.perm[z]] ? M.roster[M.perm[z]].name : '');
    for (const ev of S.events) {
      out.push(ev);
      let line = null;
      if (ev.e === 'goal') { const p = S.players[ev.v]; line = ev.out ? this.say('out', nameOf(ev.v), true) : this.say(S.t - (p.prevConceded ?? -99) < 12 ? 'goal2' : 'goal', nameOf(ev.v)); p.prevConceded = S.t; }
      else if (ev.e === 'smash' && Math.random() < 0.25) line = this.say('smash', nameOf(ev.s));
      else if (ev.e === 'brk' && Math.random() < 0.08) line = this.say('block');
      else if (ev.e === 'bosshit' || ev.e === 'coffee') line = this.say('hit', '', ev.e === 'coffee');
      else if (ev.e === 'sudden') line = this.say('sudden', '', true);
      else if (ev.e === 'decree') line = this.say('decree', '', true);
      else if (ev.e === 'ghost') line = this.say('ghost', nameOf(ev.s));
      else if (ev.e === 'over' && ev.r === 'bell') line = this.say('bell', '', true);
      if (line) out.push(line);
    }
    S.events.length = 0;
    return out;
  }

  endRound() {
    const S = this.S, M = this.match, n = M.n;
    const ranking = S.ranking.map((z) => M.perm[z]); // 자리 → 사람 번호
    const gains = new Array(n).fill(0), scores = new Array(n).fill(0), hpLeft = new Array(n).fill(0), counters = new Array(n).fill(0);
    ranking.forEach((id, i) => { gains[id] = n - 1 - i; M.vp[id] += n - 1 - i; });
    S.players.forEach((p) => { const id = M.perm[p.seat]; M.tot[id] += p.score; scores[id] = p.score; hpLeft[id] = p.hp; counters[id] = p.stats.smash; for (const k of Object.keys(p.stats)) M.stats[id][k] += p.stats[k]; });
    const order = [...Array(n).keys()].sort((a, b) => M.vp[b] - M.vp[a] || M.tot[b] - M.tot[a]);
    M.ace = order[0]; M.rookie = ranking[n - 1];
    M.pendingResult = {
      ranking, gains, vp: M.vp, tot: M.tot, scores, hpLeft, counters, reason: S.reason,
      ri: M.ri, last: M.ri === M.rounds.length - 1, nextArena: M.rounds[M.ri + 1] ?? 0, ace: M.ace, rookie: M.rookie,
    };
    this.setPhase('hold', TIME.ROUND_END_HOLD, { winner: ranking[0], reason: S.reason });
  }

  afterHold() {
    const M = this.match, r = M.pendingResult;
    if (!r.last) { this.setPhase('result', TIME.RESULT, r); return; }
    const n = M.n, order = [...Array(n).keys()].sort((a, b) => M.vp[b] - M.vp[a] || M.tot[b] - M.tot[a]);
    const best = (key) => { let s = 0; for (let i = 1; i < n; i++) if (M.stats[i][key] > M.stats[s][key]) s = i; return { seat: s, v: M.stats[s][key] }; };
    const humans = order.filter((s) => !M.roster[s].bot);
    const loser = this.cfg.pen && humans.length >= 2 ? humans[humans.length - 1] : -1;
    M.final = { order, vp: M.vp, tot: M.tot, rec: { smash: best('smash'), goals: best('goals'), blocks: best('blocks'), grudge: best('grudge'), toss: best('toss') }, loser, pen: this.cfg.pen, lastRound: r };
    this.setPhase('final', 0, M.final);
  }

  tick() {
    const nowMs = Date.now();
    let dt = (nowMs - this.last) / 1000; this.last = nowMs;
    if (dt > 0.25) dt = 0.25;
    this.frame++;

    if (this.hostGone) {
      this.hostGone -= dt;
      if (this.hostGone <= 0) { this.broadcast({ m: 'bye', reason: 'host' }); for (const c of this.clients) { c.joined = false; c.seat = -1; } this.reset(); }
      return;
    }
    if (this.paused) {
      if (this.resumeIn > 0) { this.resumeIn -= dt; if (this.resumeIn <= 0) { this.resumeIn = 0; this.paused = false; this.broadcast({ m: 'pause', on: false }); } }
      return;
    }
    const S = this.S, M = this.match;
    switch (this.phase) {
      case 'story': this.timer -= dt; if (this.timer <= 0) this.beginIntro(); break;
      case 'intro': this.timer -= dt; if (this.timer <= 0) this.setPhase('count', TIME.COUNTDOWN, {}); break;
      case 'count':
        this.timer -= dt;
        for (const p of S.players) stepPaddle(p, S.n, dt, 0);
        if (this.frame % 2 === 0) this.broadcast({ m: 's', ...snapshot(S), ev: [] });
        if (this.timer <= 0) { this.setPhase('play', 0, {}); this.acc = 0; const l = this.say('start', '', true); this.broadcast({ m: 's', ...snapshot(S), ev: [l] }); }
        break;
      case 'play': {
        this.acc += dt;
        let steps = 0;
        this.evq = this.evq || [];
        while (this.acc >= 1 / 120 && steps < 8 && !S.over) {
          for (const p of S.players) {
            const r = M.roster[M.perm[p.seat]], auto = r.bot || !r.conn || r.afk;
            if (!auto) continue;
            if (p.alive) botThink(S, p, r.bot ? r.level : 'normal'); else if (r.bot) botGhost(S, p, r.level);
          }
          step(S, 1 / 120); this.acc -= 1 / 120; steps++;
          if (S.events.length) this.evq.push(...this.collect());
        }
        if (this.frame % 60 === 0) {
          for (const c of this.clients) {
            if (c.seat < 0 || !c.joined) continue;
            const r = M.roster[c.seat];
            if (!r.afk && S.players[M.zone[c.seat]].alive && nowMs - c.lastActive > TIME.AFK * 1000) { r.afk = true; const l = this.say('afk', r.name, true); if (l) this.evq.push(l); }
          }
        }
        if (this.frame % 2 === 0 || S.over) {
          const flags = M.perm.map((id) => { const r = M.roster[id]; return r.bot ? 0 : !r.conn ? 1 : r.afk ? 2 : 0; });
          this.broadcast({ m: 's', ...snapshot(S), ev: this.evq, fl: flags });
          this.evq = [];
        }
        if (S.over) this.endRound();
        break;
      }
      case 'hold': this.timer -= dt; if (this.timer <= 0) this.afterHold(); break;
      case 'result': this.timer -= dt; if (this.timer <= 0) { M.ri++; this.beginIntro(); } break;
      default: break;
    }
  }
}
