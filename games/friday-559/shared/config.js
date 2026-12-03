// 조정 가능한 모든 수치. PRD의 (제안) 값은 전부 여기에 있다.
export const TAU = Math.PI * 2;

export const ARENA = {
  R: 266,            // 원탁 반지름
  PADDLE_R: 236,     // 패들이 움직이는 반지름
  PADDLE_THICK: 17,
  BALL_R: 9,
  BOSS_R: 42,
  POST_R: 9,
  SPAWN_R: 190,      // 새 공이 나오는 반지름 (서류 탑 바깥)
  RINGS: [[56, 92], [98, 134], [140, 176]],
};

// 인원수별 설정 (PRD [인원수별 설정] 표와 일치시킬 것)
export const BY_PLAYERS = {
  2: { paddleDeg: 56, hp: 4, balls: 2, maxBalls: 6, speedMul: 1.7 }, // 2P는 자리가 넓어서 패들이 더 빠르다
  4: { paddleDeg: 28, hp: 3, balls: 3, maxBalls: 6 },
  6: { paddleDeg: 21, hp: 3, balls: 4, maxBalls: 8 },
  8: { paddleDeg: 17, hp: 2, balls: 5, maxBalls: 8 },
  10: { paddleDeg: 14, hp: 2, balls: 6, maxBalls: 10 },
};
export const PLAYER_COUNTS = [2, 4, 6, 8, 10];
export const LENGTHS = { 1: [5], 3: [1, 3, 5], 5: [1, 2, 3, 4, 5] }; // 대전 길이(라운드 수) → 쓰는 아레나

export const TIME = {
  ROUND: 90,           // 라운드 최대 길이(초). 게임 속 시계는 이 시간 동안 5:57 → 6:00 으로 흐른다
  SUDDEN: 60,          // 긴급 회의 시작(초) = 게임 속 5:59
  STORY: 15,           // '게임 방법' 한 장을 보여주는 시간(초). 방을 연 뒤 첫 대전에만 나오고, 방장이 건너뛸 수 있다
  INTRO: 3.5,
  COUNTDOWN: 3,
  ROUND_END_HOLD: 1.2,
  RESULT: 5,
  RESUME: 3,
  AFK: 20,
  HOST_GRACE: 8,
};

export const BALL = {
  SPEED: 285,            // 기본 속도(px/초)
  START_MUL: 0.75,       // 새로 나온 공의 속도 배율
  SMASH: 1.6,
  COUNTER: 2.0,
  ACCEL: 1.5,
  MAX_MUL: 2.0,
  SUDDEN_GROW: 0.012,    // 긴급 회의 중 초당 속도 증가율
  SUDDEN_ADD_EVERY: 8,   // 긴급 회의 중 공 추가 간격(초)
  RESPAWN: 1.0,
  HIT_CD: 0.35,          // 공 하나가 블록을 연달아 깨는 최소 간격(초)
  MIN_RADIAL: 0.22,      // 테두리를 따라 빙빙 도는 것을 막는 최소 중심 방향 속도 비율
  PADDLE_ANGLE: 60,      // 패들 끝에 맞았을 때 꺾이는 각도(도)
};

export const PADDLE = {
  SPEED: 2.5,            // 각속도(rad/초)
  MONDAY_MUL: 0.4,
};

// WINDOW: 닿기 전 이 시간 안에 누르면 성공, COOLDOWN: 성공한 뒤 다시 쓸 수 있을 때까지. 키를 누르고 있으면 닿는 순간 자동으로 발동한다
export const SMASH = { WINDOW: 0.3, COOLDOWN: 1.5 };

export const SCORE = {
  BLOCK: { n: 10, h: 20, u: 0, m: 30, a: 50 },
  BOSS: 100,
  GOAL: 50,
  RIVAL_BONUS: 25,
  GRUDGE_BONUS: 30,
  TOSS: 20,
  STREAK_BONUS: 25,
  STREAK_WINDOW: 8,
};

export const BLOCKS = {
  HP: { n: 1, h: 2, u: Infinity, m: 1, a: 2 },
  ROT_SPEED: 0.05,       // 서류 탑 회전 속도(rad/초)
  MOVE_SPEED: 0.32,      // 떠도는 결재판 속도(rad/초)
  ATTACK_EVERY: 4,
  BULLET_SPEED: 290,
  BULLET_AWAY: 1.5,
  BOSS_HP: 5,
  BOSS_CD: 5,            // 부장님이 한 번 맞은 뒤 다시 맞을 수 있을 때까지(초)
  RESPAWN: 10,           // 깨진 서류가 다시 쌓이는 시간(초). 긴급 회의부터는 다시 쌓이지 않는다
};

export const GHOST = { CD: 5 };                 // 탈락자의 복수 호출 재사용 시간(초)
export const DECREE = { AT: [20, 40, 72], DUR: 6, FAST: 1.4, TINY: 0.6 }; // 부장님 지시: 시각(초), 지속(초)
export const CHAT = { MAX: 40, GAP: 400 };       // 채팅 한 줄 최대 글자 수, 연속 입력 최소 간격(ms)
export const DROP = { ITEM: 0.2, TRAP: 0.08, SPEED: 42, SWIRL: 0.25, PUSH: 95 };

// 아이템: w = 나올 확률 가중치, dur = 지속 시간(초)
export const ITEMS = {
  accel: { w: 1, dur: 6 },
  shrink: { w: 1, dur: 6 },
  shield: { w: 1, dur: 10 },
  grow: { w: 1, dur: 6 },
  multi: { w: 0.8 },
  magnet: { w: 0.9, hold: 2 },
  shred: { w: 0.9 },
  card: { w: 0.4 },
  vacation: { w: 0.4, dur: 4 },
  snitch: { w: 0.7 },
};
export const TRAPS = {
  reverse: { w: 1, dur: 5 },
  fog: { w: 1, dur: 5 },
  monday: { w: 1, dur: 5 },
  away: { w: 1, dur: 1 },
};

export const BOT = {
  easy: { delay: 0.34, noise: 0.75, smash: 0, miss: 0.16, greedy: false, avoid: false },
  normal: { delay: 0.16, noise: 0.3, smash: 0.25, miss: 0.04, greedy: true, avoid: true },
  hard: { delay: 0.06, noise: 0.1, smash: 0.7, miss: 0, greedy: true, avoid: true },
};

export const COLORS = {
  bg: '#191A23', surf: '#262839', line: '#3C4056', line2: '#5A5F7A', txt: '#F3F4FA', sub: '#A9AEC4', dk: '#0F1017',
  yel: '#FFE14A', red: '#FF4D5E', table: '#232536', tableAngry: '#3B1D2B', edge: '#2E3146',
  players: ['#FF5C7A', '#4DA3FF', '#3DDC97', '#FFD23F', '#FF8A3D', '#A77BFF', '#B6E33B', '#D99A6C', '#FF7AD9', '#9FB3C8'],
  block: { n: '#F4F1EA', h: '#C9B48A', u: '#6B7280', m: '#5EDDD0', a: '#FF4D5E' },
};

export const NET = { PORT: 3000, SNAP_HZ: 30, SIM_HZ: 120 };
