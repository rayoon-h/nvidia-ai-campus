// 화면에 나오는 이야기 문구는 전부 여기에 모은다. 이야기를 바꾸고 싶으면 이 파일만 고치면 된다.
export const TITLE = { main: '폭탄 돌리기', sub: '금요일 5:59', company: '(주)원탁상사 회의실' };

export const DAYS = ['월', '화', '수', '목', '금'];

// 아레나 1~5 (요일 순서)
export const ARENAS = [
  { day: '월', name: '주간 회의', line: '이번 주도 파이팅 하자고~', fresh: null },
  { day: '화', name: '분기 보고서', line: '이거 금방 하지?', fresh: { type: 'h', title: '두꺼운 보고서', desc: '두 번 맞아야 깨져요. 한 번 맞으면 구겨집니다. 20점' } },
  { day: '수', name: '감사 시즌', line: '규정이 그래, 규정이.', fresh: { type: 'u', title: '철제 캐비닛', desc: '절대 안 깨집니다. 틈새를 노리세요' } },
  { day: '목', name: '조직 개편', line: '자리가 좀 바뀔 거야.', fresh: { type: 'm', title: '떠도는 결재판', desc: '빙글빙글 돌아다닙니다. 30점' } },
  { day: '금', name: '5시 59분', line: '퇴근? 누가 퇴근이래?', fresh: { type: 'a', title: '메신저 든 팀장', desc: '“잠깐만” 알림을 쏩니다. 맞으면 1.5초 자리 비움. 50점' } },
];

export const STORY = [
  '모두가 가방을 싸고 있었다. 퇴근까지 딱 3분.',
  '그때 부장님이 의자를 돌렸다. “아 맞다, 이거 월요일 아침까지.”',
  '폭탄을 받는 사람이 야근이다. 그러니까 받지 말고, 넘겨라.',
];

export const BOSS_LINES = {
  start: ['자, 퇴근 전에 딱 이것만 하자고.', '이거 금방 하지?', '다들 집중!'],
  block: ['그거 중요한 서류인데?', '누가 결재도 없이!', '그건 원본이야!'],
  goal: ['{name} 씨, 오늘 야근이지?', '{name} 씨, 그걸 놓쳐?', '{name} 씨, 내 방으로.', '{name} 씨, 월급 받기 미안하지 않아?', '{name} 씨 덕분에 내가 다 늙는다.'],
  goal2: ['{name} 씨는 요즘 집중을 못 하네.', '{name} 씨, 어디 아파?'],
  out: ['{name} 씨는 주말에 나와.', '{name} 씨, 토요일에 보자고.', '{name} 씨, 연차는 반려야.', '{name} 씨 자리는 내가 치워 둘게.'],
  smash: ['오, 떠넘기는 솜씨 봐라.', '{name} 씨, 관리자감이야.'],
  hit: ['어어, 내 커피!', '누구야, 방금!', '아야, 결재 안 해 준다?'],
  sudden: ['퇴근? 누가 퇴근이래? 다들 회의실로!!', '긴급 회의다!!'],
  afk: ['{name} 씨, 자나?'],
  bell: ['…벌써 6시야? 월요일에 보자고.', '내일 마저 하지.'],
  win: ['자네, 내 자리 한번 앉아 봐.'],
  decree: ['부장 지시사항이다. 토 달지 마.', '위에서 내려온 거야. 나도 몰라.', '다들 주목! 방침이 바뀌었다.'],
  ghost: ['{name} 씨, 주말 출근자가 왜 여기 있어?', '{name} 씨 뒤끝 있네.'],
};

export const ITEM_NAMES = {
  accel: '급한 건입니다', shrink: '예산 삭감', shield: '칼퇴권', grow: '인턴 지원', multi: '전체 메일',
  magnet: '검토 중입니다', shred: '서류 분쇄기', card: '법카', vacation: '연차', snitch: '부장님, 저 사람이요',
};
export const TRAP_NAMES = { reverse: '회식 통보', fog: '메신저 폭탄', monday: '월요병', away: '잠깐 자리로 와봐' };

export const FOG_POPUPS = ['넵', '확인 부탁드립니다', '혹시 지금 통화 가능?', '넵넵', '참조 드립니다', '회의 5분 전입니다', '급한 건인데요', '자리 계세요?'];

export const DECREES = { reverse: '부장 지시: 전원 좌우 반전!', fast: '부장 지시: 폭탄 1.4배속!', tiny: '부장 지시: 전원 패들 축소!', dark: '부장 지시: 정전! 불 끕니다' };
export const TAUNTS = ['ㅋㅋㅋㅋㅋ', '넵! (안 함)', '제 담당 아닌데요?', '먼저 퇴근합니다~'];

export const STREAK_CALLS = { 2: '연속 전가!', 3: '떠넘기기 장인!', 4: '이 구역의 빌런!' };

export const RANK_TITLES = ['부장 승진', '차장', '과장', '대리', '주임', '사원', '사원', '사원', '사원', '인턴 강등'];
export function titleFor(rank, n) {
  if (rank === 0) return RANK_TITLES[0];
  if (rank === n - 1) return '인턴 강등';
  const mid = ['차장', '과장', '대리', '주임', '사원', '사원', '사원', '사원'];
  return mid[Math.min(rank - 1, mid.length - 1)];
}

export const PENALTIES = ['건배사 하기', '커피 쏘기', '부장님 성대모사', '간식 셔틀', '다음 판 한 손으로', '꽝! 칼퇴'];

export const BOT_NAMES = ['봇 김대리', '봇 박과장', '봇 이사원', '봇 최차장', '봇 정주임', '봇 강인턴', '봇 조과장', '봇 윤대리', '봇 한사원'];
export const BOT_LEVEL_NAMES = { easy: '쉬움', normal: '보통', hard: '어려움' };

export function pick(arr, rnd = Math.random) { return arr[Math.floor(rnd() * arr.length)]; }
export function bossLine(kind, name = '') { return pick(BOSS_LINES[kind] || ['…']).replace('{name}', name); }

// 실제 시간(초) → 게임 속 시계 글자
// t 는 0~180 으로 환산한 값을 넣는다 (라운드 길이가 달라도 시계는 5:57 → 6:00)
export function officeClock(t) {
  const s = Math.max(0, Math.min(180, Math.floor(t)));
  const total = 57 * 60 + s; // 5시 기준
  const m = Math.floor(total / 60), sec = total % 60;
  return m >= 60 ? 'PM 6:00:00' : `PM 5:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`;
}
