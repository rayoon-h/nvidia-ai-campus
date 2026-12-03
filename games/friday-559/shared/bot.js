// 봇. 사람과 똑같이 "목표 위치"와 "스매시 누름"만 낼 수 있다.
import { ARENA, BOT, BALL } from './config.js';
import { adiff, padHalf, maxOff, clamp, pressSmash, speedMulOf } from './sim.js';

const RP = ARENA.PADDLE_R;

// 직선으로 날아갈 때 패들 반지름에 닿는 각도와 걸리는 시간
function exitPoint(x, y, vx, vy) {
  const sp = Math.hypot(vx, vy);
  if (sp < 1) return null;
  const dx = vx / sp, dy = vy / sp, b = 2 * (x * dx + y * dy), c = x * x + y * y - RP * RP, disc = b * b - 4 * c;
  if (disc < 0) return null;
  const s = (-b + Math.sqrt(disc)) / 2;
  if (s < 0) return null;
  const ex = x + dx * s, ey = y + dy * s;
  // 서류 탑 한가운데를 지나가는 길이면 어디로 튈지 모른다
  const closest = Math.abs(x * dy - y * dx), passing = -(x * dx + y * dy) > 0 && closest < 150;
  return { ang: Math.atan2(ey, ex), time: s / sp, unsure: passing };
}

export function botThink(S, p, level) {
  const cfg = BOT[level] || BOT.normal, now = S.t, n = S.n;
  const st = p.bot || (p.bot = { nextAt: 0, tg: 0, noise: 0, aim: 0, ballId: -1, ignore: -1, willSmash: false, releaseAt: 0 });
  const half = padHalf(p, n, now), zoneHalf = Math.PI / n;

  if (p.holding) { if (!st.releaseAt) st.releaseAt = now + 0.4 + S.rnd() * 1.0; if (now >= st.releaseAt) { st.releaseAt = 0; pressSmash(S, p.seat); } }

  // 가장 급한 공 찾기
  let threat = null;
  const speedMul = speedMulOf(S);
  for (const b of S.balls) {
    if (b.held >= 0 || b.id === st.ignore) continue;
    const sp = BALL.SPEED * b.mul * speedMul;
    const e = exitPoint(b.x, b.y, b.dx * sp, b.dy * sp);
    if (!e || e.unsure) continue;
    if (Math.abs(adiff(e.ang, p.zc)) > zoneHalf) continue;
    if (!threat || e.time < threat.time) threat = { ...e, id: b.id };
  }

  if (now >= st.nextAt) {
    st.nextAt = now + cfg.delay * (0.7 + S.rnd() * 0.6);
    if (threat) {
      if (threat.id !== st.ballId) {
        st.ballId = threat.id;
        if (S.rnd() < cfg.miss) { st.ignore = threat.id; threat = null; }
        st.noise = (S.rnd() * 2 - 1) * cfg.noise;
        st.aim = (S.rnd() * 2 - 1) * 0.6;
        st.willSmash = S.rnd() < cfg.smash;
      }
    }
    if (threat) st.tg = adiff(threat.ang, p.zc) - st.aim * half * 0.7 + st.noise * half;
    else {
      // 급한 공이 없으면: 아이템을 쫓거나 함정을 피하거나 가운데로
      let goal = 0, found = false;
      for (const c of S.caps) {
        const e = exitPoint(c.x, c.y, c.vx, c.vy);
        if (!e || e.time > 4) continue;
        const d = adiff(e.ang, p.zc);
        if (Math.abs(d) > zoneHalf) continue;
        if (!c.trap && cfg.greedy) { goal = d; found = true; }
        else if (c.trap && cfg.avoid && Math.abs(d - p.off) < half + 0.12) { goal = d > 0 ? d - half * 2.4 : d + half * 2.4; found = true; break; }
      }
      st.tg = found ? goal : st.tg * 0.5;
    }
  }
  const lim = maxOff(p, n, now);
  p.in.tg = clamp(st.tg, -lim, lim) * (p.reverseUntil > now ? -1 : 1); // 봇은 좌우 반전에 금방 적응한다
  p.in.d = 0;

  if (threat && st.willSmash && threat.time < 0.12 && now >= p.smashCd && Math.abs(adiff(threat.ang, p.zc + p.off)) < half) {
    pressSmash(S, p.seat); st.willSmash = false;
  }
}

// 탈락한 봇도 가끔 복수 호출을 쏜다 (쉬움 봇은 안 쏜다)
export function botGhost(S, p, level) { if (level !== 'easy' && S.t >= p.ghostCd && S.rnd() < 0.01) pressSmash(S, p.seat); }
