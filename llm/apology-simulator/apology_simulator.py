"""사과 대작전 — 남자친구 사과 시뮬레이터

내가 '화난 여자친구'가 되고, LLM이 연기하는 남자친구가 진심으로 사과합니다.
사과를 들을 때마다 내 기분 점수를 직접 매기고, 0점이면 이별, 100점이면 화해 엔딩입니다.

실행:
    pip install -r requirements.txt
    OPENAI_API_KEY=sk-... python apology_simulator.py

같은 폴더에 boyfriend.png 또는 boyfriend.jpg를 두면 오른쪽에 일러스트로 보여 줍니다. (선택)
"""
import os
import json
import threading
import queue
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
from PIL import Image, ImageTk
from openai import OpenAI

ROOT = Path(__file__).resolve().parent
# 남자친구 일러스트 (선택). 직접 그렸거나 사용 권한이 있는 이미지만 쓰세요.
BG = next((ROOT / name for name in ('boyfriend.png', 'boyfriend.jpg') if (ROOT / name).exists()), None)
BLUE = '#5c85d6'
DARK = '#243047'
SKY = '#f4f8ff'
START_SCORE = 35  # 초기 기분 풀림 지수
MODEL = 'gpt-4o-mini'


def parse_reply(text):
    """모델 응답에서 {"dialogue": ...}를 꺼냅니다.
    코드블록(```json)으로 감싸거나 앞뒤에 말을 붙여도 처리하고, JSON이 아니면 문장 그대로 씁니다."""
    text = text.strip()
    start, end = text.find('{'), text.rfind('}')
    if start != -1 and end > start:
        try:
            data = json.loads(text[start:end + 1])
            if isinstance(data, dict) and data.get('dialogue'):
                return data
        except json.JSONDecodeError:
            pass
    cleaned = text.strip('`').removeprefix('json').strip()
    if not cleaned:
        raise ValueError('빈 응답을 받았습니다.')
    return {'dialogue': cleaned}

class Game:
    def __init__(self, root):
        self.root = root
        root.title('💙 사과 대작전 | 남자친구 사과 시뮬레이터')
        root.geometry('1120x840')
        root.minsize(950, 730)
        root.configure(bg=SKY)
        self.q = queue.Queue()
        self.previous_response_id = None
        self.score = START_SCORE
        self.turn = 0
        self.busy = False
        self.started = False
        self.waiting_for_rating = False  # 유저가 점수를 매길 차례인지 여부
        self.situation = ''
        self.boyfriend_name = '시우'
        self.ended = False
        self.client = None
        self.build()
        root.after(50, self.poll)

    def build(self):
        top = tk.Frame(self.root, bg='#d6e4ff', height=54)
        top.pack(fill='x')
        tk.Label(top, text='💙 사과 대작전', font=('Malgun Gothic', 19, 'bold'), bg='#d6e4ff', fg=DARK).pack(side='left', padx=22, pady=8)
        tk.Label(top, text='화난 내 마음을 풀어주는 남자친구 시뮬레이터', font=('Malgun Gothic', 10), bg='#d6e4ff', fg='#4a5d80').pack(side='left')
        tk.Button(top, text='↻ 새 게임', command=self.restart, bg='white', fg=DARK, relief='flat', padx=12).pack(side='right', padx=15)

        main = tk.Frame(self.root, bg=SKY)
        main.pack(fill='both', expand=True, padx=18, pady=12)
        left = tk.Frame(main, bg=SKY, width=385)
        left.pack(side='left', fill='y', padx=(0, 15))
        left.pack_propagate(False)
        right = tk.Frame(main, bg='#dbe6fa')
        right.pack(side='right', fill='both', expand=True)

        tk.Label(left, text='00  남자친구 이름', font=('Malgun Gothic', 13, 'bold'), bg=SKY, fg=DARK).pack(anchor='w', pady=(5, 6))
        self.name_entry = tk.Entry(left, font=('Malgun Gothic', 11), bg='white', fg=DARK, relief='flat')
        self.name_entry.pack(fill='x', ipady=9)
        self.name_entry.insert(0, '시우')

        tk.Label(left, text='01  남자친구가 잘못한 상황', font=('Malgun Gothic', 13, 'bold'), bg=SKY, fg=DARK).pack(anchor='w', pady=(5, 8))
        self.situation_box = tk.Text(left, height=6, wrap='word', font=('Malgun Gothic', 11), bg='white', fg=DARK, relief='flat', padx=12, pady=10)
        self.situation_box.pack(fill='x')
        self.situation_box.insert('1.0', '약속 시간에 친구들과 게임하느라 연락도 없이 2시간 늦었다.')

        self.start_btn = tk.Button(left, text='▶  시뮬레이션 시작', command=self.start, bg=BLUE, fg='white', font=('Malgun Gothic', 12, 'bold'), relief='flat', pady=11, cursor='hand2')
        self.start_btn.pack(fill='x', pady=12)

        tk.Label(left, text='02  내 기분 풀림 지수', font=('Malgun Gothic', 13, 'bold'), bg=SKY, fg=DARK).pack(anchor='w', pady=(12, 8))
        self.status = tk.Label(left, text=f'대기 중  ·  기분 풀림 {START_SCORE} / 100', font=('Malgun Gothic', 11, 'bold'), bg=SKY, fg='#3b62ad')
        self.status.pack(anchor='w')
        self.meter = tk.Canvas(left, width=350, height=19, bg=SKY, highlightthickness=0)
        self.meter.pack(anchor='w', pady=8)
        self.draw_meter()
        tk.Label(left, text='※ 남자친구의 사과를 듣고 우측 하단 버튼으로 내 기분 점수를 직접 조절하세요.', font=('Malgun Gothic', 9), bg=SKY, fg='#6d7b94', wraplength=350).pack(anchor='w')

        tk.Label(left, text='03  대화 기록', font=('Malgun Gothic', 13, 'bold'), bg=SKY, fg=DARK).pack(anchor='w', pady=(20, 8))
        logframe = tk.Frame(left, bg='white')
        logframe.pack(fill='both', expand=True)
        scroll = tk.Scrollbar(logframe)
        scroll.pack(side='right', fill='y')
        self.log = tk.Text(logframe, wrap='word', state='disabled', font=('Malgun Gothic', 10), bg='white', fg=DARK, relief='flat', padx=12, pady=12, yscrollcommand=scroll.set)
        self.log.pack(fill='both', expand=True)
        scroll.config(command=self.log.yview)
        self.log.tag_config('him', foreground='#3563b8', spacing1=10)
        self.log.tag_config('me', foreground='#c45282', spacing1=10)
        self.log.tag_config('sys', foreground='#7d8ba3', spacing1=10)

        self.art_canvas = tk.Canvas(right, bg='#dbe6fa', highlightthickness=0)
        self.art_canvas.pack(fill='both', expand=True)
        self.portrait = None
        self.art_canvas.bind('<Configure>', self.render_art)

        self.name_label = tk.Label(
            right,
            text='♥ 남자친구',
            font=('Malgun Gothic', 12, 'bold'),
            bg='#dbe6fa',
            fg='#354e7d',
            pady=7
        )
        self.name_label.pack(fill='x')

        self.dialog = tk.Label(right, text='남자친구가 잘못한 상황을 입력하고 시작해 주세요.', font=('Malgun Gothic', 13), bg='white', fg=DARK, anchor='nw', justify='left', wraplength=560, padx=22, pady=20, height=4)
        self.dialog.pack(fill='x', padx=15, pady=(8, 6))

        # 유저 직접 점수 평가 패널
        rating_frame = tk.Frame(right, bg='#dbe6fa')
        rating_frame.pack(fill='x', padx=15, pady=(2, 8))
        tk.Label(rating_frame, text='내 마음 평가:', font=('Malgun Gothic', 10, 'bold'), bg='#dbe6fa', fg=DARK).pack(side='left', padx=(2, 8))

        self.rate_buttons = []
        ratings = [
            ('😡 화남 (-10)', -10, '#f7d4dc', '#a82846'),
            ('😒 부족함 (-5)', -5, '#fce6eb', '#a82846'),
            ('😐 유지 (0)', 0, '#eef2fa', '#3b4d6b'),
            ('🙂 조금 풀림 (+10)', 10, '#d8ebff', '#1d569e'),
            ('🥰 진심 인정 (+20)', 20, '#c4e0ff', '#134280'),
        ]
        for label, delta, bg_col, fg_col in ratings:
            btn = tk.Button(
                rating_frame,
                text=label,
                command=lambda d=delta, l=label: self.apply_rating(d, l),
                bg=bg_col,
                fg=fg_col,
                font=('Malgun Gothic', 9, 'bold'),
                relief='flat',
                padx=8,
                pady=5,
                cursor='hand2',
                state='disabled'
            )
            btn.pack(side='left', padx=3)
            self.rate_buttons.append(btn)

        entryrow = tk.Frame(right, bg='#dbe6fa')
        entryrow.pack(fill='x', padx=15, pady=(0, 15))
        self.entry = tk.Entry(entryrow, font=('Malgun Gothic', 12), relief='flat', bg='white', fg=DARK)
        self.entry.pack(side='left', fill='x', expand=True, ipady=12, padx=(0, 8))
        self.entry.bind('<Return>', lambda e: self.send())
        self.send_btn = tk.Button(entryrow, text='보내기 ➤', command=self.send, bg=BLUE, fg='white', relief='flat', font=('Malgun Gothic', 11, 'bold'), padx=20, pady=11)
        self.send_btn.pack(side='right')
        self.update_ui_state()

    def render_art(self, event=None):
        w, h = self.art_canvas.winfo_width(), self.art_canvas.winfo_height()
        if w < 10 or h < 10:
            return
        if BG is not None:
            with Image.open(BG) as img:
                img = img.convert('RGB')
                ratio = max(w / img.width, h / img.height)
                nw, nh = int(img.width * ratio), int(img.height * ratio)
                img = img.resize((nw, nh), Image.Resampling.LANCZOS)
                x, y = (nw - w) // 2, (nh - h) // 2
                img = img.crop((x, y, x + w, y + h))
                self.portrait = ImageTk.PhotoImage(img)
                self.art_canvas.delete('all')
                self.art_canvas.create_image(0, 0, image=self.portrait, anchor='nw')
        else:
            self.art_canvas.delete('all')
            self.art_canvas.create_text(w//2, h//2, text=f'💙 {self.boyfriend_name} 💙\n\n(선택) boyfriend.png 일러스트를\n같은 폴더에 넣으면 여기에 보여요', font=('Malgun Gothic', 16), fill='#5373ad', justify='center')

    def draw_meter(self):
        self.meter.delete('all')
        self.meter.create_rectangle(0, 1, 350, 18, fill='#d0ddf5', outline='')
        self.meter.create_rectangle(0, 1, 350 * self.score / 100, 18, fill=BLUE, outline='')
        self.meter.create_text(175, 9, text=f'{self.score}%', fill='#1e2b45', font=('Arial', 9, 'bold'))

    def logline(self, speaker, content, tag):
        self.log.config(state='normal')
        self.log.insert('end', f'{speaker}  {content}\n', tag)
        self.log.see('end')
        self.log.config(state='disabled')

    def update_ui_state(self):
        can_chat = self.started and not self.busy and not self.ended and not self.waiting_for_rating
        can_rate = self.started and not self.busy and not self.ended and self.waiting_for_rating

        self.entry.config(state='normal' if can_chat else 'disabled')
        self.send_btn.config(state='normal' if can_chat else 'disabled')
        self.start_btn.config(state='disabled' if self.busy or self.started else 'normal')

        for btn in self.rate_buttons:
            btn.config(state='normal' if can_rate else 'disabled')

    def update_status_label(self):
        feeling = '매우 화남' if self.score < 25 else '여전히 서운함' if self.score < 50 else '마음이 누그러짐' if self.score < 75 else '화해 직전'
        self.status.config(text=f'{feeling}  ·  기분 풀림 {self.score} / 100')

    def apply_rating(self, delta, label):
        if not self.waiting_for_rating or self.ended:
            return
        self.score = max(0, min(100, self.score + delta))
        self.waiting_for_rating = False
        self.draw_meter()
        self.update_status_label()
        self.logline('시스템', f'[내 마음 평가: {label} → 현재 {self.score}점]', 'sys')

        if self.score <= 0:
            self.ended = True
            self.started = False
            ending = f"{self.boyfriend_name}: 내가 너한테 너무 큰 상처를 줬구나... 네 마음이 이렇게까지 닫힌 거 보니까 내가 더 붙잡을 자격이 없는 것 같아. 정말 미안했어."
            self.dialog.config(text=ending)
            self.logline('시스템', '💔 GAME OVER — 이별 엔딩', 'sys')
            self.logline(self.boyfriend_name, ending.split(': ', 1)[1], 'him')
            messagebox.showinfo('💔 GAME OVER', f'{self.boyfriend_name}와 헤어졌습니다.\n\n{ending.split(": ", 1)[1]}')
        elif self.score >= 100:
            self.ended = True
            self.started = False
            ending = f"{self.boyfriend_name}: 이렇게 내 사과 받아주고 다시 웃어줘서 정말 고마워. 오늘 약속한 것들 평생 잊지 않고 행동으로 보여줄게. 사랑해!"
            self.dialog.config(text=ending)
            self.logline(self.boyfriend_name, ending.split(': ', 1)[1], 'him')
            self.logline('시스템', '💙 HAPPY ENDING — 기분이 완전히 풀렸습니다!', 'sys')
            messagebox.showinfo('💙 HAPPY ENDING', f'축하합니다!\n{self.boyfriend_name}의 사과에 기분이 완전히 풀렸습니다!')

        self.update_ui_state()
        if self.started:
            self.entry.focus_set()

    def instructions(self):
        return f'''너는 연애 갈등 비주얼노벨의 가상 남자친구 "{self.boyfriend_name}"다.
현재 사용자(유저)는 너의 "여자친구"이며, 네가 잘못을 저질러서 여자친구가 매우 화가 나 있는 상태다.
네가 저지른 잘못(싸운 상황): {self.situation}

[역할 및 목표]
너는 여자친구의 화를 진심으로 풀어줘야 하는 다정하고 성숙한 남자친구다.
여자친구(사용자)가 화를 내거나 서운함을 표현할 때마다 변명하지 않고 진심을 다해 사과하며 여자친구의 기분을 풀어주어야 한다.

[사과 및 마음 풀어주기 핵심 규칙]
답변할 때마다 반드시 아래 3가지 요소를 자연스럽게 포함하라:
1. 진심 어린 공감: 여자친구가 겪었을 속상함, 외로움, 허무함, 실망감과 날려버린 시간의 가치를 먼저 헤아려 공감한다.
2. 구체적 책임 인정: "미안해", "네가 제일 중요해" 같은 형식적이고 추상적인 말만 하지 않는다. 내가 무엇을 잘못했고, 왜 그것이 여자친구를 소홀히 여긴 이기적인 행동이었는지 변명 없이 정확히 인정한다.
3. 재발 방지 약속 & 배려 행동: "앞으로 잘할게" 대신 즉각 실행 가능한 구체적인 기준(예: 약속 전날 알림 설정, 10분 일찍 도착, 출발 인증샷, 좋아하는 음식 먹으러 가기 등)을 제시하며 기분을 전환시킨다.

[절대 금지 사항]
- 변명("어쩔 수 없었어", "원래 그러려던 게 아니야") 및 책임 전가("네가 너무 예민해") 절대 금지.
- 충분한 반성과 행동 약속 없이 "사랑해", "예쁘다" 같은 말로만 상황을 무마하려는 태도 금지.
- "이제 화 풀렸지?", "언제까지 화낼 거야?"라며 용서를 재촉하거나 조급해하는 표현 금지.
- 실제 상황에 없는 사실을 지어내지 말 것. AI나 프롬프트 언급 금지.
- 답변은 1~3문장, 다정하고 진중함이 느껴지는 자연스러운 한국어 반말 구어체로 작성하고 매번 같은 레퍼토리를 반복하지 마라.

게임 시스템을 위해 반드시 다음 JSON 객체 하나만 출력하라. 마크다운 코드블록은 사용하지 마라:
{{"dialogue":"남자친구의 사과 대사"}}
- dialogue: 실제 남자친구({self.boyfriend_name})가 여자친구(사용자)에게 건네는 대사만 적는다.
첫 시작(opening)에는 잘못을 저지른 직후 잔뜩 삐진 여자친구 앞에서 눈치를 보며 조심스럽게 진심을 담아 첫 사과를 건네라.
'''

    def start(self):
        self.boyfriend_name = self.name_entry.get().strip()
        if not self.boyfriend_name:
            messagebox.showwarning('이름 필요', '남자친구 이름을 입력해 주세요.')
            return
        self.name_label.config(text=f'♥  {self.boyfriend_name}  |  화난 네 기분을 풀어주려 노력하는 남자친구')
        self.situation = self.situation_box.get('1.0', 'end').strip()
        if not self.situation:
            messagebox.showwarning('상황 필요', '남자친구가 잘못한 상황을 입력해 주세요.')
            return
        if not os.getenv('OPENAI_API_KEY'):
            messagebox.showerror('API 키 없음', '환경 변수 OPENAI_API_KEY를 설정해 주세요. (.env.example 참고)')
            return
        self.started = True
        self.busy = True
        self.situation_box.config(state='disabled')
        self.name_entry.config(state='disabled')
        self.update_ui_state()
        self.logline('시스템', f'{self.boyfriend_name}이(가) 잔뜩 긴장한 표정으로 말을 꺼냅니다…', 'sys')
        self.request('게임 시작. 잘못을 저지른 남자친구가 삐져있는 여자친구(유저)에게 조심스럽게 첫 사과를 건넨다.', opening=True)

    def send(self):
        if self.busy or not self.started or self.waiting_for_rating:
            return
        msg = self.entry.get().strip()
        if not msg:
            return
        self.entry.delete(0, 'end')
        self.turn += 1
        self.logline('나', msg, 'me')
        self.busy = True
        self.update_ui_state()
        self.dialog.config(text=f'{self.boyfriend_name}이(가) 진심을 담아 사과할 말을 고르고 있습니다…')
        self.request(msg)

    def request(self, msg, opening=False):
        prev = self.previous_response_id
        prompt = self.instructions()

        def worker():
            try:
                if self.client is None:
                    self.client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'), timeout=45.0)
                chunks = []
                with self.client.responses.stream(
                    model=MODEL,
                    instructions=prompt + "\n반드시 JSON 형식으로 응답하세요.",
                    input=msg,
                    previous_response_id=prev,
                    store=True,
                    temperature=0.85,
                ) as stream:
                    for event in stream:
                        if event.type == 'response.output_text.delta':
                            chunks.append(event.delta)
                    response = stream.get_final_response()
                data = parse_reply(''.join(chunks))
                self.q.put(('reply', data, response.id, opening))
            except Exception as exc:
                self.q.put(('error', str(exc), None, opening))

        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, data, rid, opening = self.q.get_nowait()
                self.busy = False
                if kind == 'error':
                    self.dialog.config(text='응답에 실패했습니다. 다시 시도해 주세요.')
                    self.logline('시스템', f'오류: {data}', 'sys')
                    if opening:
                        self.started = False
                        self.situation_box.config(state='normal')
                        self.name_entry.config(state='normal')
                else:
                    self.previous_response_id = rid
                    dialogue = str(data.get('dialogue', '...'))
                    self.dialog.config(text=dialogue)
                    self.logline(self.boyfriend_name, dialogue, 'him')
                    self.update_status_label()

                    if not opening:
                        # 남자친구 답변 후 유저가 직접 점수를 매기도록 대기
                        self.waiting_for_rating = True
                        self.logline('시스템', '▲ 위 사과가 마음에 들었나요? 아래 버튼으로 내 기분 점수를 선택해 주세요.', 'sys')

                self.update_ui_state()
                if self.started and not self.waiting_for_rating:
                    self.entry.focus_set()
        except queue.Empty:
            pass
        self.root.after(50, self.poll)

    def restart(self):
        if self.busy:
            messagebox.showinfo('잠시만요', '현재 응답이 끝난 뒤 새 게임을 시작해 주세요.')
            return
        self.previous_response_id = None
        self.ended = False
        self.waiting_for_rating = False
        self.score, self.turn = START_SCORE, 0
        self.started = False
        self.situation_box.config(state='normal')
        self.name_entry.config(state='normal')
        self.log.config(state='normal')
        self.log.delete('1.0', 'end')
        self.log.config(state='disabled')
        self.dialog.config(text='남자친구가 잘못한 상황을 입력하고 시작해 주세요.')
        self.status.config(text=f'대기 중  ·  기분 풀림 {START_SCORE} / 100')
        self.draw_meter()
        self.update_ui_state()


if __name__ == '__main__':
    root = tk.Tk()
    Game(root)
    root.mainloop()