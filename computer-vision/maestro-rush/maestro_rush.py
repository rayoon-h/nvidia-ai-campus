"""MAESTRO RUSH — webcam orchestra conducting rhythm game.

A self-contained, original-score, motion-controlled arcade game inspired by
POSE RUSH and NEON HIGHWAY.  All graphics and sounds are procedurally made.

Install: python -m pip install pygame numpy opencv-python ultralytics
Run:     python maestro_rush.py
Offline keyboard only: python maestro_rush.py --keyboard
Test game rules:      python maestro_rush.py --self-test

Gestures: left hand up = STRINGS; right hand up = BRASS;
          both hands up = TUTTI; both hands down = SILENCE.
Keys:     A / D / W / S = same four cues, 1/2/3 difficulty,
          ENTER/SPACE start, C camera toggle, P pause, R replay, ESC quit.

A gesture must match the scheduled orchestral cue near the downbeat.  Webcam
inference runs on a background thread to keep the display responsive.
Webcam images are NEVER recorded or saved. Only the high score is saved.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from collections import deque

try:
    import pygame
except ImportError:
    pygame = None
try:
    import numpy as np
except ImportError:
    np = None

BASE_DIR = Path(__file__).resolve().parent
SCORE_PATH = BASE_DIR / 'maestro_rush_highscore.json'
W, H = 1280, 720
STAGE_W = 930
SIDEBAR_X = 949
FPS = 60
CAMERA_INDEX = 0
YOLO_MODEL = 'yolo11n-pose.pt'
YOLO_IMG_SIZE = 320  # 320 is significantly faster than 640 on laptops

IVORY = (244, 236, 220)
MUTED = (174, 155, 153)
GOLD = (251, 197, 103)
ROSE = (250, 115, 135)
AZURE = (109, 216, 232)
MINT = (141, 235, 174)
PURPLE = (193, 147, 248)
BACKGROUND = (18, 12, 27)
INK = (29, 20, 35)
SECTIONS = ('STRINGS', 'BRASS', 'TUTTI', 'SILENCE')
SECTION_COLORS = {'STRINGS': GOLD, 'BRASS': ROSE, 'TUTTI': AZURE, 'SILENCE': PURPLE}
SECTION_KEYS = {'STRINGS': 'A', 'BRASS': 'D', 'TUTTI': 'W', 'SILENCE': 'S'}
SECTION_HINTS = {'STRINGS': 'LEFT HAND UP', 'BRASS': 'RIGHT HAND UP',
                 'TUTTI': 'BOTH HANDS UP', 'SILENCE': 'BOTH HANDS DOWN'}
DIFFICULTIES = {'EASY': (96, 24, .36), 'CLASSIC': (112, 28, .30), 'MAESTRO': (128, 32, .245)}
# Eight-bar cycle (MIDI root, major/minor chord semitones); all music original.
HARMONY = [(62, (0, 3, 7)), (58, (0, 4, 7)), (65, (0, 4, 7)), (60, (0, 4, 7)),
           (55, (0, 3, 7)), (58, (0, 4, 7)), (60, (0, 4, 7)), (62, (0, 3, 7))]
# Original theme, composed specifically for this game (not a recognizable song).
MELODY = [74, 77, 81, 79, 77, 74, 72, 74,
          75, 79, 82, 79, 77, 75, 74, 72,
          74, 77, 81, 84, 82, 79, 77, 74,
          72, 74, 77, 79, 81, 77, 74, 74]


def clamp(v, lo, hi):
    return min(hi, max(lo, v))


def mix(a, b, t):
    return a + (b-a)*t


def load_best():
    try:
        return int(json.loads(SCORE_PATH.read_text(encoding='utf-8')).get('best', 0))
    except (OSError, ValueError, TypeError):
        return 0


def save_best(score):
    try:
        SCORE_PATH.write_text(json.dumps({'best': int(score)}, indent=2), encoding='utf-8')
    except OSError:
        pass


@dataclass
class Cue:
    number: int
    time: float
    kind: str
    note: int
    bar: int
    judged: bool = False
    result: str = ''


class ScoreGame:
    """Deterministic beat scheduling; intentionally independent from pygame/YOLO."""
    def __init__(self, difficulty='CLASSIC'):
        self.difficulty = difficulty
        self.best = load_best()
        self.state = 'MENU'
        self.cues = []
        self.restart('MENU')

    def restart(self, state='COUNTDOWN'):
        self.bpm, self.bars, self.window = DIFFICULTIES[self.difficulty]
        self.beat_seconds = 60.0 / self.bpm
        self.duration = self.bars * 4 * self.beat_seconds
        self.cues = self.generate_cues()
        self.state = state
        self.countdown = 3.15
        self.elapsed = 0.0
        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.perfect = 0
        self.great = 0
        self.good = 0
        self.misses = 0
        self.audience = 55.0
        self.last_beat = -1
        self.prev_control = None
        self.feedback = ''
        self.feedback_color = GOLD
        self.feedback_left = 0.0
        self.last_hit_kind = None
        self.pulse_left = 0.0
        self.finished_reason = 'GRAND FINALE'
        self.events = []

    def generate_cues(self):
        rng = random.Random(8241 + list(DIFFICULTIES).index(self.difficulty) * 113)
        cues = []
        prev = None
        # First cue starts after four intro beats; one instruction per two beats.
        for n, beat in enumerate(range(4, self.bars * 4 - 1, 2)):
            choices = [s for s in SECTIONS if s != prev]
            weights = [3 if s == 'STRINGS' else 3 if s == 'BRASS' else
                       2.8 if s == 'TUTTI' else 1 for s in choices]
            kind = rng.choices(choices, weights=weights, k=1)[0]
            prev = kind
            note = MELODY[n % len(MELODY)]
            cues.append(Cue(n, beat * self.beat_seconds, kind, note, beat // 4))
        return cues

    @property
    def total(self):
        return len(self.cues)

    @property
    def hits(self):
        return self.perfect + self.great + self.good

    @property
    def accuracy(self):
        return int(round(100 * self.hits / max(1, self.hits + self.misses)))

    @property
    def grade(self):
        acc = self.hits / max(1, self.total)
        if acc >= .94 and self.perfect >= self.total * .48:
            return 'S'
        if acc >= .84:
            return 'A'
        if acc >= .67:
            return 'B'
        if acc >= .43:
            return 'C'
        return 'D'

    def next_cue(self):
        return next((c for c in self.cues if not c.judged), None)

    def start(self):
        self.restart('COUNTDOWN')

    def toggle_pause(self):
        if self.state == 'PLAY':
            self.state = 'PAUSE'
        elif self.state == 'PAUSE':
            self.state = 'PLAY'

    def hit(self, cue, offset, changed):
        distance = abs(offset)
        if changed and distance <= .11:
            rating, pts, color = 'PERFECT', 250, GOLD
            self.perfect += 1
        elif changed and distance <= .22:
            rating, pts, color = 'GREAT', 180, MINT
            self.great += 1
        else:
            rating, pts, color = 'GOOD', 115, AZURE
            self.good += 1
        self.combo += 1
        self.max_combo = max(self.max_combo, self.combo)
        multiplier = min(2.5, 1.0 + (self.combo // 5) * .15)
        if (cue.number + 1) % 8 == 0:
            multiplier *= 2  # Every eighth cue is a golden finale.
        reward = int(pts * multiplier)
        self.score += reward
        self.audience = clamp(self.audience + (2.0 if rating == 'GOOD' else 3.2), 0, 100)
        cue.judged = True
        cue.result = rating
        self.feedback = rating + ('  ×2 FINALE!' if (cue.number+1) % 8 == 0 else '')
        self.feedback_color = color
        self.feedback_left = .75
        self.last_hit_kind = cue.kind
        self.pulse_left = .65
        self.events.append(('hit', cue))

    def miss(self, cue):
        cue.judged = True
        cue.result = 'MISS'
        self.misses += 1
        self.combo = 0
        self.audience = clamp(self.audience - 6.5, 0, 100)
        self.feedback = 'MISSED CUE'
        self.feedback_color = ROSE
        self.feedback_left = .55
        self.events.append(('miss', cue))

    def finish(self):
        if self.state == 'OVER':
            return
        self.state = 'OVER'
        self.finished_reason = 'GRAND FINALE'
        if self.score > self.best:
            self.best = self.score
            save_best(self.best)
        self.events.append(('finish', None))

    def update(self, dt, control):
        self.events = []
        dt = clamp(dt, 0, .10)
        if self.state == 'COUNTDOWN':
            self.countdown -= dt
            if self.countdown <= 0:
                self.state = 'PLAY'
                self.countdown = 0
                self.events.append(('start', None))
            self.prev_control = control
            return self.events
        if self.state != 'PLAY':
            return self.events

        self.elapsed += dt
        self.feedback_left = max(0, self.feedback_left - dt)
        self.pulse_left = max(0, self.pulse_left - dt)
        current_beat = min(self.bars * 4 - 1, int(self.elapsed / self.beat_seconds))
        if current_beat > self.last_beat:
            for beat in range(self.last_beat + 1, current_beat + 1):
                self.events.append(('beat', beat))
            self.last_beat = current_beat

        changed = control is not None and control != self.prev_control
        for cue in self.cues:
            if cue.judged:
                continue
            delta = self.elapsed - cue.time
            if delta > self.window:
                self.miss(cue)
                continue
            if delta < -self.window:
                break
            if control == cue.kind:
                # Changes timed close to the beat earn GREAT/PERFECT. Holding
                # a pose before the beat earns GOOD on the actual beat.
                if changed or delta >= 0:
                    self.hit(cue, delta, changed)
            break  # Never award multiple cues with a single gesture.
        self.prev_control = control
        if self.elapsed >= self.duration + .55:
            for c in self.cues:
                if not c.judged:
                    self.miss(c)
            self.finish()
        return self.events


class PoseWorker:
    """A small, restartable YOLO webcam thread with mirrored preview."""
    def __init__(self):
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.status = 'Starting camera...'
        self.gesture = None
        self.last_seen = 0.0
        self.preview = None
        self.wrists = None
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        cap = None
        try:
            import cv2
            from ultralytics import YOLO
            if os.name == 'nt':
                cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap.release()
                    cap = cv2.VideoCapture(CAMERA_INDEX)
            else:
                cap = cv2.VideoCapture(CAMERA_INDEX)
            if not cap.isOpened():
                with self.lock: self.status = 'No webcam — keyboard works'
                return
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            with self.lock: self.status = 'Loading YOLO11 pose model...'
            model = YOLO(YOLO_MODEL)
            hist = deque(maxlen=3)
            while not self.stop_event.is_set():
                ok, image = cap.read()
                if not ok:
                    time.sleep(.05)
                    continue
                image = cv2.resize(image, (480, 270))
                result = model.predict(image, imgsz=YOLO_IMG_SIZE, conf=.35, verbose=False)[0]
                kind = None
                pts = None
                if result.keypoints is not None and result.keypoints.xy is not None:
                    arr = result.keypoints.xy.cpu().numpy()
                    if len(arr):
                        idx = 0
                        if result.boxes is not None and result.boxes.xyxy is not None:
                            boxes = result.boxes.xyxy.cpu().numpy()
                            if len(boxes) == len(arr):
                                idx = int(np.argmax((boxes[:, 2]-boxes[:, 0]) * (boxes[:, 3]-boxes[:, 1])))
                        coords = arr[idx]
                        conf = (result.keypoints.conf.cpu().numpy()[idx]
                                if result.keypoints.conf is not None else np.ones(17))
                        if all(coords[k][0] > 1 and coords[k][1] > 1 and conf[k] >= .32
                               for k in (5, 6, 9, 10)):
                            sw = max(35.0, float(np.linalg.norm(coords[5]-coords[6])))
                            margin = max(18.0, sw * .24)
                            left = coords[9, 1] < coords[5, 1] - margin
                            right = coords[10, 1] < coords[6, 1] - margin
                            kind = ('TUTTI' if left and right else 'STRINGS' if left
                                    else 'BRASS' if right else 'SILENCE')
                            # Coordinates are mirrored solely for the user-facing video.
                            pts = [(1-coords[k, 0]/480, coords[k, 1]/270)
                                   for k in (9, 10)]
                hist.append(kind)
                stable = hist[-1] if len(hist) >= 2 and hist[-1] == hist[-2] else None
                view = cv2.flip(image, 1)
                if pts:
                    for x, y in pts:
                        cv2.circle(view, (int(x*480), int(y*270)), 9, (80, 229, 250), 2)
                view = cv2.cvtColor(cv2.resize(view, (280, 157)), cv2.COLOR_BGR2RGB)
                with self.lock:
                    self.preview = view.copy()
                    self.gesture = stable
                    self.wrists = pts
                    if stable is not None:
                        self.last_seen = time.monotonic()
                        self.status = 'POSE ACTIVE / ' + stable
                    else:
                        self.status = 'Show both shoulders + wrists'
                if self.stop_event.wait(.048):
                    break
        except ImportError:
            with self.lock: self.status = 'Install ultralytics + opencv-python'
        except Exception as exc:
            with self.lock: self.status = 'Camera/YOLO: ' + str(exc)[:45]
        finally:
            if cap is not None:
                cap.release()

    def snapshot(self):
        with self.lock:
            active = time.monotonic() - self.last_seen < .7
            return (self.gesture if active else None, active, self.status,
                    None if self.preview is None else self.preview.copy(), self.wrists)

    def close(self):
        self.stop_event.set()
        self.thread.join(timeout=.4)


class OrchestraAudio:
    """Procedural percussion, melody and chords; no downloaded copyrighted music."""
    def __init__(self):
        self.enabled = False
        self.cache = {}
        self.silence_until_beat = -1
        if pygame is None or np is None:
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.pre_init(22050, -16, 2, 512)
                pygame.mixer.init()
            pygame.mixer.set_num_channels(32)
            self.sr = pygame.mixer.get_init()[0]
            self.enabled = True
        except pygame.error:
            pass

    def tone(self, midi, voice='strings'):
        if not self.enabled:
            return None
        key = (int(midi), voice)
        if key in self.cache:
            return self.cache[key]
        duration = {'strings': .8, 'brass': .54, 'flute': .83,
                    'bass': .34, 'click': .11, 'hush': .42, 'pad': 1.28}[voice]
        t = np.arange(int(self.sr * duration), dtype=np.float32) / self.sr
        frequency = 440.0 * (2.0 ** ((midi - 69) / 12.0))
        ph = 2*np.pi*frequency*t
        if voice == 'strings':
            phase = ph + .08*np.sin(2*np.pi*5.2*t)
            wave = .55*np.sin(phase) + .27*np.sin(2*phase) + .14*np.sin(3*phase)
            attack, release = .065, .24
        elif voice == 'brass':
            wave = (.51*np.sin(ph)+.31*np.sin(2*ph)+.19*np.sin(3*ph)+.10*np.sin(4*ph))
            attack, release = .042, .18
        elif voice == 'flute':
            wave = .81*np.sin(ph + .04*np.sin(2*np.pi*4.5*t)) + .12*np.sin(2*ph)
            attack, release = .08, .27
        elif voice == 'pad':
            wave = .46*np.sin(ph) + .18*np.sin(2*ph)
            attack, release = .38, .42
        elif voice == 'bass':
            wave = .67*np.sin(ph) + .19*np.sin(2*ph)
            attack, release = .007, .19
        elif voice == 'hush':
            wave = .55*np.sin(ph) + .18*np.sin(ph*1.5)
            attack, release = .012, .30
        else:
            # Deterministic brushed drum / metronome click.
            rng = np.random.default_rng(92)
            wave = (.36*np.sin(2*np.pi*110*t) + .48*rng.standard_normal(len(t)))
            attack, release = .003, .09
        env = np.minimum(1, t / attack) * np.minimum(1, (duration-t) / release)
        if voice in ('click', 'bass'):
            env *= np.exp(-t * 13 if voice == 'click' else -t * 3.2)
        gain = {'strings': .23, 'brass': .19, 'flute': .17, 'pad': .105,
                'bass': .15, 'click': .085, 'hush': .13}[voice]
        buf = np.clip(wave * env * gain, -.95, .95)
        stereo = np.ascontiguousarray(np.stack((buf, buf), axis=-1) * 32767, dtype=np.int16)
        snd = pygame.sndarray.make_sound(stereo)
        self.cache[key] = snd
        return snd

    def play(self, midi, voice):
        snd = self.tone(midi, voice)
        if snd is not None:
            channel = pygame.mixer.find_channel(True)
            if channel:
                channel.play(snd)

    def beat(self, beat):
        if beat < self.silence_until_beat:
            return
        root, chord = HARMONY[(beat // 4) % len(HARMONY)]
        self.play(69, 'click')
        if beat % 2 == 0:
            self.play(root-12, 'bass')
        if beat % 4 == 0:
            self.play(root, 'pad')
            self.play(root+chord[1], 'pad')

    def cue(self, cue):
        root, chord = HARMONY[cue.bar % len(HARMONY)]
        if cue.kind == 'SILENCE':
            self.stop()
            # The caller has already set the silent window in beat units.
            self.play(86, 'hush')
            return
        if cue.kind in ('STRINGS', 'TUTTI'):
            self.play(cue.note, 'strings')
            self.play(cue.note-12, 'strings')
        if cue.kind in ('BRASS', 'TUTTI'):
            self.play(root+12, 'brass')
            self.play(root+12+chord[1], 'brass')
        if cue.kind == 'TUTTI':
            self.play(cue.note+12, 'flute')
            self.play(72, 'click')

    def stop(self):
        if self.enabled:
            pygame.mixer.stop()


class OrchestraApp:
    def __init__(self, auto_camera=True):
        if pygame is None or np is None:
            raise SystemExit('Install: python -m pip install pygame numpy opencv-python ultralytics')
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption('MAESTRO RUSH | Webcam Orchestra Conducting')
        self.clock = pygame.time.Clock()
        pygame.key.set_repeat(0)
        self.fonts = {}
        self.font_name = 'dejavusans'
        self.game = ScoreGame()
        self.audio = OrchestraAudio()
        self.cam = PoseWorker() if auto_camera else None
        self.use_camera = auto_camera
        self.key_held = None
        self.key_expire = 0.0
        self.particles = []
        self.time = 0.0
        self.background = self.create_background()
        self.musicians = self.make_musicians()
        self.last_input = None

    def font(self, size, bold=False):
        key = (size, bold)
        if key not in self.fonts:
            self.fonts[key] = pygame.font.SysFont(self.font_name, size, bold=bold)
        return self.fonts[key]

    def txt(self, s, x, y, size=18, color=IVORY, bold=False, align='left', target=None):
        surface = target or self.screen
        t = self.font(size, bold).render(str(s), True, color)
        rect = t.get_rect()
        setattr(rect, {'left':'topleft','center':'midtop','right':'topright'}[align], (int(x), int(y)))
        surface.blit(t, rect)
        return rect

    def rectangle(self, rect, color, radius=12, width=0, target=None):
        pygame.draw.rect(target or self.screen, color, pygame.Rect(rect), width, border_radius=radius)

    def alpha_rect(self, rect, color, alpha=180, radius=12):
        x,y,w,h = rect
        temp = pygame.Surface((max(1,int(w)), max(1,int(h))), pygame.SRCALPHA)
        pygame.draw.rect(temp, (*color, alpha), temp.get_rect(), border_radius=radius)
        self.screen.blit(temp, (int(x),int(y)))

    def create_background(self):
        s = pygame.Surface((W,H))
        for y in range(H):
            t = y / H
            pygame.draw.line(s, (int(15+17*t), int(12+5*t), int(27+4*t)), (0,y), (W,y))
        # Stage hall and warm theatrical proscenium.
        pygame.draw.rect(s, (30,17,34), (9,77,920,631), border_radius=21)
        for r in range(15):
            c = (40+r*2, 22+r, 42+r)
            pygame.draw.arc(s, c, (39+r*7,120+r*6,850-r*14,790-r*5), math.pi,2*math.pi,2)
        for i in range(5):
            xx = 50+i*213
            pygame.draw.line(s,(93,45,51),(xx,79),(xx-24,300),3)
            pygame.draw.circle(s,GOLD,(xx,89),4)
        pygame.draw.polygon(s,(78,30,44),[(16,82),(212,83),(174,227),(62,185),(16,262)])
        pygame.draw.polygon(s,(78,30,44),[(925,82),(725,83),(775,227),(878,185),(925,262)])
        for x in (47,892):
            pygame.draw.line(s, (148,76,65), (x,85), (x,680), 9)
            pygame.draw.line(s,(238,166,82),(x+4,91),(x+4,678),2)
        pygame.draw.ellipse(s,(65,35,44),(44,383,838,380))
        pygame.draw.ellipse(s,(100,55,52),(52,481,831,277))
        pygame.draw.ellipse(s,(42,26,38),(48,516,844,259),6)
        for x in range(67,884,55):
            pygame.draw.circle(s,(167,109,61),(x,685),2)
        # Dim stars in the orchestral back wall.
        rng = random.Random(144)
        for _ in range(90):
            x,y = rng.randint(86,852),rng.randint(225,465)
            pygame.draw.circle(s, (75,58,66), (x,y),rng.choice((1,1,2)))
        return s

    def make_musicians(self):
        all_players = []
        # Back-to-front placement so the little instruments stay legible.
        for i,x in enumerate((308,385,464,542,625)):
            all_players.append((x,295+abs(i-2)*8,'PERC',.85))
        for i,x in enumerate((290,352,415,476,538,600)):
            all_players.append((x,357+abs(i-2.5)*4,'WIND',.94))
        for i,x in enumerate((617,674,733,790)):
            all_players.append((x,429+int(abs(i-1.5)*10),'BRASS',1.07))
        for i,x in enumerate((122,173,224,275,326,377)):
            all_players.append((x,437+abs(i-2.5)*7,'STRINGS',1.06))
        for i,x in enumerate((111,172,233,294,355,416)):
            all_players.append((x,521+abs(i-2.5)*5,'STRINGS',1.16))
        return all_players

    def spawn_burst(self, kind, amount=28):
        cx = {'STRINGS':262,'BRASS':698,'TUTTI':476,'SILENCE':475}[kind]
        cy = {'STRINGS':464,'BRASS':410,'TUTTI':345,'SILENCE':285}[kind]
        color = SECTION_COLORS[kind]
        for _ in range(amount):
            a = random.random()*math.tau
            vel = random.uniform(60,250)
            self.particles.append([cx,cy,math.cos(a)*vel,math.sin(a)*vel,
                                   random.uniform(.3,1.1),color])

    def toggle_camera(self):
        if self.cam is not None:
            self.cam.close()
            self.cam = None
            self.use_camera = False
        else:
            self.cam = PoseWorker()
            self.use_camera = True

    def camera_snapshot(self):
        return self.cam.snapshot() if self.cam is not None else (None,False,'CAMERA OFF — press C',None,None)

    def on_keydown(self, k):
        if k == pygame.K_ESCAPE:
            return False
        if k in (pygame.K_RETURN,pygame.K_SPACE) and self.game.state in ('MENU','OVER'):
            self.game.start()
            self.audio.stop()
            self.audio.silence_until_beat = -1
        elif k in (pygame.K_1,pygame.K_2,pygame.K_3) and self.game.state == 'MENU':
            self.game.difficulty = ('EASY','CLASSIC','MAESTRO')[k-pygame.K_1]
            self.game.restart('MENU')
        elif k == pygame.K_r:
            self.game.start()
            self.audio.stop()
            self.audio.silence_until_beat = -1
        elif k == pygame.K_p:
            self.game.toggle_pause()
            if self.game.state == 'PAUSE': self.audio.stop()
        elif k == pygame.K_c:
            self.toggle_camera()
        elif k in (pygame.K_a,pygame.K_d,pygame.K_w,pygame.K_s):
            self.key_held = {pygame.K_a:'STRINGS',pygame.K_d:'BRASS',
                             pygame.K_w:'TUTTI',pygame.K_s:'SILENCE'}[k]
            self.key_expire = self.time + .4
        return True

    def get_control(self, snap):
        keys = pygame.key.get_pressed()
        keyboard = None
        # Keyboard always takes precedence over webcam when manually activated.
        for key,command in ((pygame.K_a,'STRINGS'),(pygame.K_d,'BRASS'),
                            (pygame.K_w,'TUTTI'),(pygame.K_s,'SILENCE')):
            if keys[key]: keyboard = command
        if keyboard is not None:
            self.key_held = keyboard
            self.key_expire = self.time + .18
        if self.key_held is not None and self.time < self.key_expire:
            return self.key_held
        self.key_held = None
        return snap[0] if self.use_camera else None

    def update(self, dt, snap):
        self.time += dt
        command = self.get_control(snap)
        self.last_input = command
        events = self.game.update(dt, command)
        for what, item in events:
            if what == 'beat':
                self.audio.beat(item)
            elif what == 'hit':
                if item.kind == 'SILENCE':
                    self.audio.silence_until_beat = int(self.game.elapsed / self.game.beat_seconds) + 2
                self.audio.cue(item)
                self.spawn_burst(item.kind,30 if item.kind=='TUTTI' else 18)
            elif what == 'finish':
                self.audio.play(86,'hush')
        for p in self.particles:
            p[0]+=p[2]*dt
            p[1]+=p[3]*dt
            p[2]*=max(0,1-1.5*dt)
            p[3]=p[3]*max(0,1-1.2*dt)+48*dt
            p[4]-=dt
        self.particles=[p for p in self.particles if p[4]>0]

    def draw_musician(self, x,y,group,scale,beat):
        x,y=int(x),int(y)
        active = self.game.pulse_left>0 and (self.game.last_hit_kind=='TUTTI' or
                 self.game.last_hit_kind==group)
        color = SECTION_COLORS.get(group,AZURE)
        wave = math.sin(beat*math.tau*1.0+x*.3) * (5 if active else 1.2)
        yy = y + int(wave)
        sz = scale
        if active:
            glow = pygame.Surface((106,106), pygame.SRCALPHA)
            pygame.draw.circle(glow,(*color,43),(53,53),42)
            self.screen.blit(glow,(x-53,yy-54))
        # Music stand, stools and musicians in formal concert dress.
        pygame.draw.line(self.screen,(112,85,72),(x+12,yy+11),(x+12,yy+30),2)
        pygame.draw.polygon(self.screen,(81,66,68),[(x-1,yy+8),(x+26,yy+8),(x+22,yy+19),(x+3,yy+19)])
        pygame.draw.line(self.screen,(214,171,103),(x,yy+9),(x+25,yy+9),2)
        pygame.draw.ellipse(self.screen,(13,15,25),(int(x-13*sz),int(yy-5*sz),int(25*sz),int(26*sz)))
        pygame.draw.circle(self.screen,(197,155,130),(x, int(yy-16*sz)),max(5,int(7*sz)))
        pygame.draw.arc(self.screen,(22,19,25),(x-int(8*sz), yy-int(25*sz),int(16*sz),int(14*sz)),0,math.pi,3)
        pygame.draw.line(self.screen,(230,221,200),(x,yy-int(5*sz)),(x,yy+int(5*sz)),max(1,int(2*sz)))
        if group=='STRINGS':
            pygame.draw.ellipse(self.screen,(201,120,63),(x-18,yy+1,22,10))
            pygame.draw.line(self.screen,(230,187,114),(x-10,yy-8),(x+8,yy+10),2)
            pygame.draw.line(self.screen,(221,177,106),(x-18,yy-3),(x+12,yy-3),2)
        elif group=='BRASS':
            pygame.draw.line(self.screen,(223,169,77),(x-12,yy+3),(x+15,yy+3),4)
            pygame.draw.polygon(self.screen,(250,205,105),[(x+13,yy-3),(x+24,yy-8),(x+24,yy+13),(x+13,yy+8)])
        elif group=='WIND':
            pygame.draw.line(self.screen,(155,220,221),(x-15,yy-2),(x+17,yy+2),3)
            pygame.draw.circle(self.screen,(237,242,231),(x+13,yy+2),2)
        else:
            pygame.draw.circle(self.screen,(171,123,67),(x+10,yy+7),13,3)
            pygame.draw.line(self.screen,(228,190,116),(x-11,yy-13),(x+19,yy+8),2)

    def draw_conductor(self, beat):
        x,y=472,614
        cmd = self.last_input
        pulse = math.sin(beat*math.tau)
        # A silhouette, seen from behind, with a dynamic baton arm.
        pygame.draw.ellipse(self.screen,(11,12,19),(x-62,y+54,130,25))
        pygame.draw.polygon(self.screen,(19,22,31),[(x-30,y-10),(x+30,y-10),(x+41,y+73),(x-42,y+73)])
        pygame.draw.polygon(self.screen,(48,48,57),[(x-15,y-4),(x+14,y-4),(x+5,y+49),(x-5,y+49)])
        pygame.draw.circle(self.screen,(175,130,106),(x,y-29),20)
        pygame.draw.arc(self.screen,(35,31,36),(x-22,y-50,44,31),0,math.pi,6)
        up_l = cmd in ('STRINGS','TUTTI')
        up_r = cmd in ('BRASS','TUTTI')
        hand_left = (x-89,y-100+int(pulse*10)) if up_l else (x-71,y+14)
        hand_right = (x+95,y-104+int(pulse*10)) if up_r else (x+70,y+11)
        pygame.draw.line(self.screen,(31,30,39),(x-27,y+4),hand_left,12)
        pygame.draw.line(self.screen,(31,30,39),(x+27,y+4),hand_right,12)
        pygame.draw.circle(self.screen,(189,141,115),hand_left,7)
        pygame.draw.circle(self.screen,(189,141,115),hand_right,7)
        baton_tip = (hand_right[0]+(-15 if up_r else 27),hand_right[1]-75)
        pygame.draw.line(self.screen,IVORY,hand_right,baton_tip,3)
        pygame.draw.circle(self.screen,GOLD,baton_tip,4)

    def draw_stage(self):
        s=self.screen
        s.blit(self.background,(0,0))
        # Warm spotlights synchronize with energy and downbeats.
        beat = self.game.elapsed / self.game.beat_seconds
        for cx in (230,470,714):
            active = self.game.pulse_left>0
            pygame.draw.line(s,(105,72,57) if active else (65,44,45),(cx,105),(cx-80,330),1)
            pygame.draw.circle(s,(248,183,110) if active else (119,92,76),(cx,94),6)
        pygame.draw.ellipse(s,(113,78,53),(145,552,654,100),2)
        for x,y,group,sc in self.musicians:
            self.draw_musician(x,y,group,sc,beat)
        self.draw_conductor(beat)
        for px,py,vx,vy,ttl,color in self.particles:
            pygame.draw.circle(s,color,(int(px),int(py)),max(1,int(ttl*4)))
        self.draw_timeline()
        self.draw_headsup()
        self.draw_feedback()

    def draw_timeline(self):
        s=self.screen
        self.alpha_rect((70,105,798,112),(26,22,38),210,16)
        self.txt('READ THE SCORE  /  CUE ON THE BEAT',90,117,15,MUTED,True)
        self.txt(f'{self.game.bpm} BPM',843,117,15,GOLD,True,'right')
        pygame.draw.line(s,(113,83,89),(90,171),(849,171),2)
        hitx = 220
        pygame.draw.line(s,GOLD,(hitx,145),(hitx,201),3)
        pygame.draw.circle(s,(251,197,103),(hitx,171),10,3)
        self.txt('HIT',hitx,201,12,GOLD,True,'center')
        lookahead = 2.75
        for cue in self.game.cues:
            delta = cue.time - self.game.elapsed
            if cue.judged or delta < -.75 or delta > lookahead:
                continue
            x=hitx+(delta / lookahead)*602
            if x<85 or x>865:
                continue
            cc = SECTION_COLORS[cue.kind]
            rr=pygame.Rect(int(x-54),153,108,35)
            self.rectangle(rr,(64,47,60),10)
            self.rectangle(rr,cc,10,2)
            self.txt({'STRINGS':'STRINGS','BRASS':'BRASS','TUTTI':'TUTTI','SILENCE':'REST'}[cue.kind],
                     x,161,13,cc,True,'center')
            if (cue.number+1)%8==0:
                self.txt('×2',x,188,12,GOLD,True,'center')
        if self.game.state=='PLAY':
            phase=(self.game.elapsed/self.game.beat_seconds)%1
            px=hitx+phase*40
            pygame.draw.circle(s,GOLD,(int(px),171),5)

    def draw_headsup(self):
        self.txt('MAESTRO',27,21,33,IVORY,True)
        self.txt('RUSH',208,21,33,GOLD,True)
        self.txt('THE ORCHESTRA IS YOUR INSTRUMENT',389,39,12,MUTED,True)
        self.alpha_rect((680,14,119,55),(57,42,53),210,12)
        self.txt('SCORE',698,19,12,MUTED,True)
        self.txt(f'{self.game.score:,}',697,37,23,IVORY,True)
        self.alpha_rect((808,14,116,55),(57,42,53),210,12)
        self.txt('TIME LEFT',826,19,12,MUTED,True)
        self.txt(f'{max(0,self.game.duration-self.game.elapsed):04.1f}s',826,37,22,
                 GOLD if self.game.duration-self.game.elapsed>10 else ROSE,True)
        self.alpha_rect((71,635,790,52),(25,22,34),192,10)
        self.txt('AUDIENCE',90,651,14,MUTED,True)
        self.rectangle((192,650,220,14),(67,53,64),6)
        if self.game.audience>0:
            self.rectangle((192,650,int(220*self.game.audience/100),14),
                           MINT if self.game.audience>45 else ROSE,6)
        self.txt(f'{int(self.game.audience)}%',421,647,18,IVORY,True)
        self.txt(f'COMBO  ×{self.game.combo}',535,648,20,GOLD if self.game.combo>=5 else IVORY,True)
        self.txt(f'{self.game.hits}/{self.game.total} CUES',748,653,13,MUTED,True,'right')

    def draw_feedback(self):
        if self.game.feedback_left>0 and self.game.state=='PLAY':
            self.txt(self.game.feedback,472,250,34,self.game.feedback_color,True,'center')
            self.txt(f'{self.game.combo} NOTE STREAK',472,292,15,IVORY,True,'center')

    def draw_sidebar(self,snap):
        s=self.screen
        self.rectangle((946,8,327,703),(37,26,44),21)
        self.rectangle((946,8,327,703),(110,76,85),21,2)
        self.txt('CONDUCTOR CAM',966,22,20,IVORY,True)
        self.txt('YOLO11 POSE  /  LIVE MIRROR',966,49,12,MUTED)
        self.rectangle((966,77,288,164),(18,21,32),11)
        if snap[3] is not None:
            frame=snap[3]
            try:
                surf=pygame.image.frombuffer(frame.tobytes(),(frame.shape[1],frame.shape[0]),'RGB')
                surf=pygame.transform.smoothscale(surf,(280,157))
                s.blit(surf,(970,80))
            except Exception:
                pass
        else:
            self.txt('CAMERA PREVIEW',1110,129,17,MUTED,True,'center')
            self.txt('Press C to toggle webcam',1110,159,13,MUTED,False,'center')
        self.rectangle((966,77,288,164),MINT if snap[1] else (93,69,78),11,2)
        st=snap[2]
        if len(st)>38: st=st[:35]+'...'
        self.txt(st,968,248,12,MINT if snap[1] else GOLD,True)
        pygame.draw.line(s,(93,65,78),(965,280),(1256,280),1)
        self.txt('NEXT CUE',966,296,15,MUTED,True)
        cue=self.game.next_cue()
        if cue and self.game.state in ('PLAY','COUNTDOWN','PAUSE'):
            cc=SECTION_COLORS[cue.kind]
            self.txt(cue.kind if cue.kind!='SILENCE' else 'REST',966,324,36,cc,True)
            self.txt(SECTION_HINTS[cue.kind],966,368,16,IVORY,True)
            delta=cue.time-self.game.elapsed
            self.txt(f'IN  {max(0,delta):.2f}s',966,399,18,GOLD,True)
            self.rectangle((966,429,286,12),(66,53,68),6)
            prog=clamp(1-max(0,delta)/2.75,0,1)
            if prog>0: self.rectangle((966,429,int(286*prog),12),cc,6)
            if (cue.number+1)%8==0:
                self.txt('GOLDEN CUE   ×2 SCORE',966,446,13,GOLD,True)
        else:
            self.txt('FOLLOW THE MAESTRO',966,331,18,GOLD,True)
            self.txt('The concert awaits.',966,367,14,MUTED)
        pygame.draw.line(s,(93,65,78),(965,471),(1256,471),1)
        self.txt('YOUR BATON',966,485,16,MUTED,True)
        for i,kind in enumerate(SECTIONS):
            x=966+(i%2)*144
            y=516+(i//2)*56
            color=SECTION_COLORS[kind]
            is_active=self.last_input==kind
            self.rectangle((x,y,137,46),(78,56,72) if is_active else (51,39,54),8)
            self.rectangle((x,y,137,46),color if is_active else (96,73,81),8,2 if is_active else 1)
            self.txt(SECTION_KEYS[kind]+'  '+('REST' if kind=='SILENCE' else kind),x+10,y+13,15,color if is_active else IVORY,True)
        self.txt('A left  /  D right  /  W both  /  S down',966,630,12,MUTED)
        self.txt('C camera   P pause   R restart',966,656,12,IVORY)
        self.txt('ESC quit',966,679,12,MUTED)

    def draw_overlay(self):
        state=self.game.state
        if state not in ('MENU','COUNTDOWN','PAUSE','OVER'):
            return
        self.alpha_rect((95,225,738,393),(18,15,28),237,22)
        center=464
        if state=='MENU':
            self.txt('MAESTRO RUSH',center,254,54,GOLD,True,'center')
            self.txt('CONDUCT AN ORCHESTRA WITH YOUR HANDS',center,330,19,IVORY,True,'center')
            self.txt('LEFT = strings     RIGHT = brass     BOTH = tutti     DOWN = rest',
                     center,379,16,MUTED,False,'center')
            self.txt('Hit the music cues ON THE BEAT. Build a standing ovation!',
                     center,413,16,IVORY,False,'center')
            self.txt('1 EASY     2 CLASSIC     3 MAESTRO',center,465,17,GOLD,True,'center')
            self.txt(f'SELECTED: {self.game.difficulty}',center,492,14,AZURE,True,'center')
            self.rectangle((294,539,338,48),GOLD,13)
            self.txt('ENTER / SPACE  TO START',center,549,19,(43,27,37),True,'center')
        elif state=='COUNTDOWN':
            self.txt('TAKE THE PODIUM',center,272,32,IVORY,True,'center')
            self.txt(str(max(1,math.ceil(self.game.countdown))),center,346,120,GOLD,True,'center')
            self.txt('FOLLOW THE FIRST CUE',center,525,20,MUTED,True,'center')
        elif state=='PAUSE':
            self.txt('INTERMISSION',center,335,55,IVORY,True,'center')
            self.txt('PRESS P TO RESUME',center,450,23,GOLD,True,'center')
        elif state=='OVER':
            grade_color={'S':GOLD,'A':MINT,'B':AZURE,'C':ROSE,'D':MUTED}[self.game.grade]
            self.txt('STANDING OVATION!' if self.game.grade in ('S','A') else 'CONCERT COMPLETE',
                     center,251,31,IVORY,True,'center')
            self.txt(self.game.grade,center,300,99,grade_color,True,'center')
            self.txt(f'SCORE   {self.game.score:,}',center,420,29,GOLD,True,'center')
            self.txt(f'ACCURACY   {self.game.accuracy}%     BEST COMBO   ×{self.game.max_combo}',
                     center,467,17,IVORY,True,'center')
            self.txt(f'PERSONAL BEST   {self.game.best:,}',center,504,16,AZURE,True,'center')
            self.txt('R / ENTER / SPACE  TO PERFORM AGAIN',center,562,18,GOLD,True,'center')

    def draw(self,snap):
        self.draw_stage()
        self.draw_sidebar(snap)
        self.draw_overlay()
        pygame.display.flip()

    def run(self):
        playing=True
        try:
            while playing:
                dt=min(self.clock.tick(FPS)/1000.0,.08)
                for event in pygame.event.get():
                    if event.type==pygame.QUIT:
                        playing=False
                    elif event.type==pygame.KEYDOWN:
                        playing=self.on_keydown(event.key) and playing
                    elif event.type==pygame.KEYUP and event.key in (pygame.K_a,pygame.K_d,pygame.K_w,pygame.K_s):
                        self.key_expire=min(self.key_expire,self.time+.065)
                snap=self.camera_snapshot()
                self.update(dt,snap)
                self.draw(snap)
        finally:
            if self.cam: self.cam.close()
            pygame.quit()


def run_self_test():
    # Tests do not require pygame, a camera or the YOLO model.
    game=ScoreGame('CLASSIC')
    assert game.state=='MENU' and game.total>=40
    assert abs(game.duration-60)<.01
    game.start()
    for _ in range(65): game.update(.05,None)
    assert game.state=='PLAY'
    cue=game.next_cue()
    while game.elapsed < cue.time - .08:
        game.update(.025,None)
    game.update(.025,cue.kind)
    assert game.hits==1 and game.score>0 and cue.result in ('PERFECT','GREAT','GOOD')
    old_score=game.score
    game.update(.025,cue.kind)
    assert game.score==old_score  # no duplicate hits
    game.toggle_pause()
    held=game.elapsed
    game.update(.05,None)
    assert game.elapsed==held
    game.toggle_pause()
    nxt=game.next_cue()
    while game.elapsed < nxt.time+game.window+.01:
        game.update(.025,None)
    assert game.misses>=1 and game.combo==0
    for _ in range(3000):
        if game.state=='OVER': break
        game.update(.05,None)
    assert game.state=='OVER' and game.hits+game.misses==game.total
    for difficulty in DIFFICULTIES:
        z=ScoreGame(difficulty)
        assert 59.99<=z.duration<=60.01
        assert all(c1.kind!=c2.kind for c1,c2 in zip(z.cues,z.cues[1:]))
    print('SELF-TEST OK: 60-second score, cues, timing, scoring, pause, miss, finale, difficulty')


def main():
    if '--self-test' in sys.argv:
        run_self_test()
        return
    if pygame is None or np is None:
        raise SystemExit('Install packages first: python -m pip install pygame numpy')
    OrchestraApp(auto_camera='--keyboard' not in sys.argv).run()


if __name__ == '__main__':
    main()
