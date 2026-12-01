"""MOSQUITO SMASH — webcam-controlled mosquito swatting arcade.

A companion to YOLO11 Pose webcam arcade examples. Mosquitoes are drawn in
Pygame over a mirrored webcam view. Move either wrist over a mosquito to swat it.
A mouse / keyboard fallback works without a camera or an AI model.

Install (Python 3.10+):
    python -m pip install pygame ultralytics opencv-python numpy

Run:
    python mosquito_smash.py
    python mosquito_smash.py --mouse       # no webcam or YOLO needed
    python mosquito_smash.py --self-test   # test game rules, no camera needed

Controls:
    Hands       : move either wrist onto a mosquito (sweep over it to swat)
    Mouse       : click mosquitoes, or hold left-click and swipe
    Arrow / WASD: move a keyboard cursor; SPACE swats
    ENTER/SPACE : begin on menu
    P           : pause/resume
    R           : restart
    E           : enable/disable pose control
    V           : show/hide webcam image (tracking remains on)
    ESC         : quit

Only the high score is stored in mosquito_smash_highscore.json; no video is saved.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# Pygame is imported only when launching the game. This keeps --self-test useful
# on machines without a webcam or graphical desktop.

WIDTH, HEIGHT = 1280, 720
PLAY_X, PLAY_Y, PLAY_W, PLAY_H = 24, 106, 922, 520
SIDE_X, SIDE_Y, SIDE_W, SIDE_H = 967, 106, 289, 520
FPS = 60
DURATION = 60.0
START_LIVES = 6
SCRIPT_DIR = Path(__file__).resolve().parent
HIGH_SCORE_FILE = SCRIPT_DIR / "mosquito_smash_highscore.json"

INK = (9, 13, 29)
NAVY = (17, 25, 46)
PANEL = (26, 35, 57)
WHITE = (243, 250, 255)
MUTED = (148, 169, 191)
CYAN = (65, 239, 225)
PINK = (255, 98, 157)
YELLOW = (255, 211, 91)
GREEN = (102, 241, 178)
RED = (255, 92, 116)


def clamp(x, low, high):
    return min(high, max(low, x))


def distance_to_segment(px, py, ax, ay, bx, by):
    """Pixel distance between a target and a fingertip/wrist travel segment."""
    dx, dy = bx - ax, by - ay
    den = dx * dx + dy * dy
    if den < 1e-9:
        return math.hypot(px - ax, py - ay)
    t = clamp(((px - ax) * dx + (py - ay) * dy) / den, 0.0, 1.0)
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def load_best():
    try:
        return max(0, int(json.loads(HIGH_SCORE_FILE.read_text(encoding="utf-8")).get("best", 0)))
    except (OSError, ValueError, TypeError):
        return 0


def save_best(score):
    try:
        HIGH_SCORE_FILE.write_text(json.dumps({"best": int(score)}, indent=2), encoding="utf-8")
    except OSError:
        pass


@dataclass
class Bug:
    x: float
    y: float
    vx: float
    vy: float
    ttl: float
    max_ttl: float
    kind: str = "normal"
    age: float = 0.0
    seed: float = 0.0
    size: float = 23.0

    def center(self):
        return self.x * PLAY_W, self.y * PLAY_H


class Rules:
    """Pure-Python game logic, independent of rendering and the webcam."""

    def __init__(self, duration=DURATION, rng=None, best=None):
        self.duration = float(duration)
        self.rng = rng or random.Random()
        self.best = load_best() if best is None else best
        self.reset()

    def reset(self):
        self.state = "menu"  # menu/countdown/play/pause/over
        self.countdown = 3.1
        self.elapsed = 0.0
        self.left = self.duration
        self.lives = START_LIVES
        self.score = 0
        self.hits = 0
        self.misses = 0
        self.combo = 0
        self.max_combo = 0
        self.bugs = []
        self.spawn_in = 0.5
        self.spawn_number = 0
        self.events = []
        self.ending = ""

    def start(self):
        self.reset()
        self.state = "countdown"

    def pause(self):
        if self.state == "play":
            self.state = "pause"
        elif self.state == "pause":
            self.state = "play"

    def finish(self, reason):
        if self.state == "over":
            return
        self.state = "over"
        self.ending = reason
        if self.score > self.best:
            self.best = self.score
            save_best(self.best)
        self.events.append(("over", 0.5, 0.5, 0))

    def spawn(self, kind=None):
        if kind is None:
            self.spawn_number += 1
            roll = self.rng.random()
            kind = "gold" if self.spawn_number % 7 == 0 or roll < 0.10 else ("fast" if roll < 0.26 else "normal")
        speed = 0.09 + min(0.085, self.elapsed / 750.0)
        if kind == "fast":
            speed *= 1.7
        angle = self.rng.random() * math.tau
        lifetime = self.rng.uniform(5.1, 7.6)
        if kind == "fast":
            lifetime *= 0.85
        self.bugs.append(Bug(
            x=self.rng.uniform(0.12, 0.88),
            y=self.rng.uniform(0.16, 0.82),
            vx=math.cos(angle) * speed,
            vy=math.sin(angle) * speed * 0.74,
            ttl=lifetime, max_ttl=lifetime, kind=kind,
            seed=self.rng.random() * math.tau,
            size=27 if kind == "gold" else (20 if kind == "fast" else 24),
        ))

    def swat(self, x, y, previous=None):
        """Swat one bug on the path, with x/y coordinates normalized to 0..1."""
        if self.state != "play":
            return False
        bx, by = x * PLAY_W, y * PLAY_H
        if previous is None:
            ax, ay = bx, by
        else:
            ax, ay = previous[0] * PLAY_W, previous[1] * PLAY_H
        chosen = None
        nearest = float("inf")
        for bug in self.bugs:
            cx, cy = bug.center()
            dist = distance_to_segment(cx, cy, ax, ay, bx, by)
            # Friendly hitboxes so webcam tracking feels responsive.
            hitbox = bug.size + (24 if previous is not None else 15)
            if dist <= hitbox and dist < nearest:
                nearest, chosen = dist, bug
        if chosen is None:
            return False
        self.bugs.remove(chosen)
        self.hits += 1
        self.combo += 1
        self.max_combo = max(self.combo, self.max_combo)
        base = {"normal": 100, "fast": 160, "gold": 250}[chosen.kind]
        quick_bonus = 50 if chosen.age < 1.35 else 0
        points = int((base + quick_bonus) * (1 + min(10, self.combo - 1) * 0.15))
        self.score += points
        self.events.append(("hit", chosen.x, chosen.y, points, chosen.kind))
        return True

    def update(self, dt):
        dt = clamp(float(dt), 0.0, 0.10)
        self.events.clear()
        if self.state == "countdown":
            self.countdown -= dt
            if self.countdown <= 0:
                self.state = "play"
                self.spawn(kind="normal")
                self.spawn_in = 1.15
            return
        if self.state != "play":
            return

        self.elapsed += dt
        self.left = max(0.0, self.duration - self.elapsed)
        if self.left <= 0:
            self.finish("TIME'S UP!")
            return

        self.spawn_in -= dt
        if self.spawn_in <= 0:
            if len(self.bugs) < 5:
                self.spawn()
            difficulty = min(0.45, self.elapsed / 150.0)
            self.spawn_in = self.rng.uniform(1.15, 1.55) - difficulty

        for bug in self.bugs[:]:
            bug.age += dt
            bug.ttl -= dt
            wobble_x = math.sin(bug.age * 5.2 + bug.seed) * 0.020
            wobble_y = math.cos(bug.age * 6.4 + bug.seed) * 0.034
            bug.x += (bug.vx + wobble_x) * dt
            bug.y += (bug.vy + wobble_y) * dt
            if bug.x < 0.06 or bug.x > 0.94:
                bug.vx *= -1
                bug.x = clamp(bug.x, 0.06, 0.94)
            if bug.y < 0.09 or bug.y > 0.91:
                bug.vy *= -1
                bug.y = clamp(bug.y, 0.09, 0.91)
            if bug.ttl <= 0:
                self.bugs.remove(bug)
                self.misses += 1
                self.combo = 0
                self.lives -= 1
                self.events.append(("miss", bug.x, bug.y, 0))

        if self.lives <= 0:
            self.finish("OUT OF LIVES")


@dataclass
class Snapshot:
    seq: int = 0
    hands: Optional[dict] = None
    joints: Optional[dict] = None
    frame: object = None
    seen: bool = False
    status: str = "Camera starting..."


class Webcam:
    """Camera + YOLO Pose run away from the 60 FPS rendering thread."""

    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.value = Snapshot(hands={}, joints={})
        self.thread = threading.Thread(target=self._loop, name="mosquito-webcam", daemon=True)
        self.thread.start()

    def _status(self, message):
        with self.lock:
            self.value.status = message
            self.value.seen = False

    def _loop(self):
        cap = None
        try:
            import cv2
            import numpy as np
            if os.name == "nt":
                cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap.release()
                    cap = cv2.VideoCapture(self.camera_index)
            else:
                cap = cv2.VideoCapture(self.camera_index)
            if not cap.isOpened():
                self._status("No webcam - use mouse")
                return
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self._status("Loading YOLO11 Pose...")
            try:
                from ultralytics import YOLO
                model = YOLO("yolo11n-pose.pt")
            except Exception as e:
                self._status("YOLO unavailable - mouse OK: " + str(e)[:46])
                return

            while not self.stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    self._status("Camera frame lost - use mouse")
                    if self.stop.wait(0.15):
                        break
                    continue
                frame = cv2.resize(frame, (640, 360), interpolation=cv2.INTER_AREA)
                result = model.predict(frame, imgsz=416, conf=0.35, verbose=False)[0]
                hands, joints = {}, {}
                if result.keypoints is not None and len(result.keypoints.data) > 0:
                    idx = 0
                    if result.boxes is not None and len(result.boxes) > 0:
                        boxes = result.boxes.xyxy.cpu().numpy()
                        areas = np.maximum(0, boxes[:, 2] - boxes[:, 0]) * np.maximum(0, boxes[:, 3] - boxes[:, 1])
                        idx = int(np.argmax(areas))
                    keypoints = result.keypoints.data[idx].cpu().numpy()
                    for i in (5, 6, 7, 8, 9, 10):
                        if len(keypoints) <= i:
                            continue
                        kp = keypoints[i]
                        confidence = float(kp[2]) if len(kp) > 2 else 1.0
                        if confidence >= 0.35 and kp[0] > 1 and kp[1] > 1:
                            joints[i] = (clamp(1.0 - float(kp[0]) / 640.0, 0, 1),
                                         clamp(float(kp[1]) / 360.0, 0, 1))
                    if 9 in joints:
                        hands["L"] = joints[9]
                    if 10 in joints:
                        hands["R"] = joints[10]
                # Flip display only; pose coordinates are mirrored once above.
                rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                with self.lock:
                    self.value = Snapshot(
                        seq=self.value.seq + 1, hands=hands, joints=joints,
                        frame=rgb, seen=bool(hands),
                        status="POSE TRACKING" if hands else "Show wrists to the camera",
                    )
                self.stop.wait(0.025)
        except Exception as e:
            self._status("Camera error - mouse OK: " + str(e)[:45])
        finally:
            if cap is not None:
                cap.release()

    def snapshot(self):
        with self.lock:
            v = self.value
            return Snapshot(v.seq, dict(v.hands or {}), dict(v.joints or {}), v.frame, v.seen, v.status)

    def close(self):
        self.stop.set()
        self.thread.join(timeout=1.0)


def self_test():
    r = Rules(duration=10, rng=random.Random(3), best=0)
    assert r.state == "menu"
    r.start()
    for _ in range(32):
        r.update(0.1)
    assert r.state == "play"
    assert len(r.bugs) == 1
    b = r.bugs[0]
    assert r.swat(b.x, b.y)
    assert r.hits == 1 and r.score > 0 and r.combo == 1
    assert not r.swat(b.x, b.y)  # Cannot score twice from a single mosquito.
    r.spawn(kind="gold")
    b = r.bugs[0]
    start = (max(0, b.x - 0.15), b.y)
    assert r.swat(min(1, b.x + 0.15), b.y, previous=start)
    assert r.hits == 2 and r.combo == 2
    r.bugs.clear()
    r.spawn()
    r.bugs[0].ttl = 0.01
    r.update(0.1)
    assert r.misses == 1 and r.combo == 0 and r.lives == START_LIVES - 1
    assert distance_to_segment(5, 0, 0, 0, 10, 0) < 0.01
    r.pause()
    assert r.state == "pause"
    left = r.left
    r.update(0.1)
    assert r.left == left
    r.pause()
    assert r.state == "play"
    print("SELF-TEST OK: countdown, pose sweep collision, scoring, misses, lives, pause")


class Game:
    def __init__(self, use_camera=True, camera_index=0, duration=DURATION):
        try:
            import pygame
        except ImportError as e:
            raise SystemExit("Install pygame first: python -m pip install pygame") from e
        self.pg = pygame
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption("MOSQUITO SMASH | YOLO11 Pose Arcade")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font_xs = pygame.font.SysFont("arial", 14)
        self.font_sm = pygame.font.SysFont("arial", 17, bold=True)
        self.font_md = pygame.font.SysFont("arial", 23, bold=True)
        self.font_lg = pygame.font.SysFont("arial", 34, bold=True)
        self.font_xl = pygame.font.SysFont("arial", 63, bold=True)
        self.font_score = pygame.font.SysFont("arial", 48, bold=True)
        self.rules = Rules(duration)
        self.camera = Webcam(camera_index) if use_camera else None
        self.pose_enabled = use_camera
        self.camera_visible = True
        self.last_seq = -1
        self.last_hands = {}
        self.hand_cooldown = {"L": 0.0, "R": 0.0}
        self.trails = {"L": [], "R": []}
        self.bg_frame = None
        self.snap = Snapshot(hands={}, joints={}, status="MOUSE MODE / CAMERA OFF")
        self.particles = []
        self.floats = []
        self.rings = []
        self.mouse_prev = None
        self.aim = [0.5, 0.5]
        self.frame_t = 0.0
        self.flash = 0.0
        self.background = self.make_background()
        self.sounds = self.make_sounds()

    def make_sounds(self):
        try:
            import numpy as np
            p = self.pg
            if not p.mixer.get_init():
                return {}
            rate = p.mixer.get_init()[0]
            output = {}
            for name, freq, seconds in (("hit", 700, 0.12), ("gold", 1020, 0.19),
                                        ("miss", 170, 0.20), ("start", 540, 0.14)):
                t = np.arange(int(rate * seconds)) / rate
                chirp = np.sin(2 * np.pi * (freq * t + 170 * t ** 2))
                envelope = (1 - t / seconds) ** 2
                tone = (chirp * envelope * 0.16 * 32767).astype(np.int16)
                output[name] = p.sndarray.make_sound(tone)
            return output
        except Exception:
            return {}

    def play_sound(self, name):
        try:
            if name in self.sounds:
                self.sounds[name].play()
        except Exception:
            pass

    def make_background(self):
        p = self.pg
        canvas = p.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            t = y / HEIGHT
            p.draw.line(canvas, (int(9 + 13 * t), int(15 + 16 * t), int(33 + 31 * t)),
                        (0, y), (WIDTH, y))
        rng = random.Random(82)
        for _ in range(95):
            x, y = rng.randrange(WIDTH), rng.randrange(HEIGHT)
            p.draw.circle(canvas, (41, 64, 91), (x, y), rng.choice([1, 1, 2]))
        return canvas

    def text(self, surf, label, x, y, font=None, color=WHITE, center=False, shadow=False):
        font = font or self.font_sm
        if shadow:
            dark = font.render(label, True, (5, 9, 21))
            r = dark.get_rect(center=(int(x + 2), int(y + 2))) if center else dark.get_rect(topleft=(int(x + 2), int(y + 2)))
            surf.blit(dark, r)
        img = font.render(label, True, color)
        rect = img.get_rect(center=(int(x), int(y))) if center else img.get_rect(topleft=(int(x), int(y)))
        surf.blit(img, rect)

    def rounded(self, surf, rect, color, radius=15, width=0):
        self.pg.draw.rect(surf, color, rect, width=width, border_radius=radius)

    def translucent_rect(self, surf, rect, color, alpha, radius=15):
        p = self.pg
        layer = p.Surface((int(rect[2]), int(rect[3])), p.SRCALPHA)
        p.draw.rect(layer, (*color, int(alpha)), layer.get_rect(), border_radius=radius)
        surf.blit(layer, (rect[0], rect[1]))

    def emit(self, x, y, color, amount=18):
        for _ in range(amount):
            theta = random.random() * math.tau
            velocity = random.uniform(55, 275)
            life = random.uniform(0.25, 0.70)
            self.particles.append([x, y, math.cos(theta) * velocity,
                                   math.sin(theta) * velocity, life, life, color])

    def process_events(self):
        for event in self.rules.events:
            action, x, y, points, *extra = event
            xx, yy = x * PLAY_W, y * PLAY_H
            if action == "hit":
                kind = extra[0]
                color = YELLOW if kind == "gold" else (PINK if kind == "fast" else CYAN)
                self.emit(xx, yy, color, 24 if kind == "gold" else 17)
                self.rings.append([xx, yy, 0.0, 0.42, color])
                self.floats.append([xx, yy - 20, f"+{points}", 0.85, color])
                if self.rules.combo and self.rules.combo % 5 == 0:
                    self.floats.append([xx, yy - 51, f"{self.rules.combo} HIT COMBO!", 1.1, YELLOW])
                self.play_sound("gold" if kind == "gold" else "hit")
            elif action == "miss":
                self.emit(xx, yy, RED, 9)
                self.floats.append([xx, yy - 8, "ESCAPED! -1", 1.05, RED])
                self.flash = 0.20
                self.play_sound("miss")
            elif action == "over":
                self.play_sound("miss")

    def swat(self, normalized, previous=None):
        if self.rules.swat(normalized[0], normalized[1], previous):
            self.process_events()
            # Events have been consumed; prevent drawing/sound replay in update.
            self.rules.events.clear()
            return True
        return False

    def read_camera(self, dt):
        for side in ("L", "R"):
            self.hand_cooldown[side] = max(0, self.hand_cooldown[side] - dt)
        if self.camera is None:
            return
        snap = self.camera.snapshot()
        self.snap = snap
        if snap.seq == self.last_seq:
            return
        self.last_seq = snap.seq
        if snap.frame is not None:
            try:
                surface = self.pg.image.frombuffer(snap.frame.tobytes(),
                    (snap.frame.shape[1], snap.frame.shape[0]), "RGB")
                self.bg_frame = self.pg.transform.smoothscale(surface, (PLAY_W, PLAY_H))
            except Exception:
                self.bg_frame = None
        for side in ("L", "R"):
            point = snap.hands.get(side)
            if point is None:
                self.last_hands.pop(side, None)
                self.trails[side].clear()
                continue
            if side not in self.trails:
                self.trails[side] = []
            self.trails[side].append(point)
            self.trails[side] = self.trails[side][-7:]
            if self.pose_enabled and self.hand_cooldown[side] <= 0:
                previous = self.last_hands.get(side)
                # Ignore impossibly large jumps caused by lost/re-acquired pose.
                if previous and math.hypot((point[0]-previous[0])*PLAY_W,
                                            (point[1]-previous[1])*PLAY_H) > 360:
                    previous = None
                if self.swat(point, previous):
                    self.hand_cooldown[side] = 0.24
            self.last_hands[side] = point

    def update(self, dt):
        self.frame_t += dt
        self.flash = max(0, self.flash - dt)
        self.read_camera(dt)
        if self.rules.state == "play":
            keys = self.pg.key.get_pressed()
            dx = int(keys[self.pg.K_RIGHT] or keys[self.pg.K_d]) - int(keys[self.pg.K_LEFT] or keys[self.pg.K_a])
            dy = int(keys[self.pg.K_DOWN] or keys[self.pg.K_s]) - int(keys[self.pg.K_UP] or keys[self.pg.K_w])
            self.aim[0] = clamp(self.aim[0] + dx * dt * 0.62, 0, 1)
            self.aim[1] = clamp(self.aim[1] + dy * dt * 0.93, 0, 1)
        self.rules.update(dt)
        self.process_events()
        self.rules.events.clear()
        for pa in self.particles[:]:
            pa[0] += pa[2] * dt
            pa[1] += pa[3] * dt
            pa[2] *= max(0.0, 1 - 3.2 * dt)
            pa[3] *= max(0.0, 1 - 3.2 * dt)
            pa[4] -= dt
            if pa[4] <= 0:
                self.particles.remove(pa)
        for fl in self.floats[:]:
            fl[1] -= 38 * dt
            fl[3] -= dt
            if fl[3] <= 0:
                self.floats.remove(fl)
        for ring in self.rings[:]:
            ring[2] += dt
            if ring[2] >= ring[3]:
                self.rings.remove(ring)

    def draw_bug(self, surface, bug):
        p = self.pg
        x, y = bug.center()
        x, y = int(x), int(y)
        r = bug.size
        beat = math.sin(self.frame_t * 37 + bug.seed)
        color = YELLOW if bug.kind == "gold" else PINK if bug.kind == "fast" else CYAN
        layer = p.Surface((140, 140), p.SRCALPHA)
        mx, my = 70, 70
        pulse = int(3 * math.sin(self.frame_t * 5 + bug.seed))
        p.draw.circle(layer, (*color, 18), (mx, my), int(r + 27 + pulse))
        p.draw.circle(layer, (*color, 58), (mx, my), int(r + 9), 2)
        # Asymmetrical wings flap quickly like a tiny hovering insect.
        w = int(21 + abs(beat) * 16)
        p.draw.ellipse(layer, (200, 239, 255, 125), (mx - w - 6, my - 26, w + 6, 25), 0)
        p.draw.ellipse(layer, (200, 239, 255, 125), (mx + 1, my - 26, w + 6, 25), 0)
        p.draw.ellipse(layer, (255, 255, 255, 100), (mx - w, my - 23, w - 2, 12), 1)
        p.draw.ellipse(layer, (255, 255, 255, 100), (mx + 4, my - 23, w - 2, 12), 1)
        # Six spindly legs.
        for k in range(3):
            yy = my - 7 + k * 9
            p.draw.lines(layer, (35, 43, 61, 230), False,
                         [(mx - 7, yy), (mx - 18 - 3*k, yy + (k-1)*8), (mx - 25 - 5*k, yy + 12)], 2)
            p.draw.lines(layer, (35, 43, 61, 230), False,
                         [(mx + 7, yy), (mx + 18 + 3*k, yy + (k-1)*8), (mx + 25 + 5*k, yy + 12)], 2)
        p.draw.ellipse(layer, (20, 29, 46), (mx - 10, my - 3, 20, 32))
        p.draw.ellipse(layer, (41, 48, 65), (mx - 8, my, 16, 24))
        p.draw.ellipse(layer, color, (mx - 5, my + 2, 10, 11))
        p.draw.circle(layer, (21, 29, 45), (mx, my - 13), 14)
        p.draw.circle(layer, (235, 241, 250), (mx - 6, my - 15), 4)
        p.draw.circle(layer, (235, 241, 250), (mx + 6, my - 15), 4)
        p.draw.circle(layer, (13, 18, 30), (mx - 5, my - 15), 2)
        p.draw.circle(layer, (13, 18, 30), (mx + 7, my - 15), 2)
        p.draw.line(layer, (35, 39, 52), (mx, my - 5), (mx + 3, my + 5), 2)
        # Lifetime meter below each bug.
        p.draw.rect(layer, (29, 39, 54, 220), (mx - 19, my + 43, 38, 4), border_radius=3)
        bar_w = int(38 * max(0, bug.ttl / bug.max_ttl))
        if bar_w:
            p.draw.rect(layer, (*color, 255), (mx - 19, my + 43, bar_w, 4), border_radius=2)
        surface.blit(layer, (x - mx, y - my))
        if bug.kind == "gold":
            self.text(surface, "x2", x, y - 47, self.font_sm, YELLOW, center=True, shadow=True)

    def draw_hands(self, surface):
        p = self.pg
        joints = self.snap.joints or {}
        if self.pose_enabled and joints:
            for a, b, c in ((5,7,CYAN),(7,9,CYAN),(6,8,PINK),(8,10,PINK),(5,6,WHITE)):
                if a in joints and b in joints:
                    u, v = joints[a], joints[b]
                    p.draw.line(surface, c, (int(u[0]*PLAY_W), int(u[1]*PLAY_H)),
                                (int(v[0]*PLAY_W), int(v[1]*PLAY_H)), 3)
        for side, color in (("L", CYAN), ("R", PINK)):
            if not self.pose_enabled or side not in (self.snap.hands or {}):
                continue
            coords = self.snap.hands[side]
            x, y = int(coords[0] * PLAY_W), int(coords[1] * PLAY_H)
            trail = self.trails.get(side, [])
            for i in range(1, len(trail)):
                a, b = trail[i - 1], trail[i]
                p.draw.line(surface, color,
                            (int(a[0]*PLAY_W), int(a[1]*PLAY_H)),
                            (int(b[0]*PLAY_W), int(b[1]*PLAY_H)), max(1, i // 2))
            pulse = 3 * math.sin(self.frame_t * 9)
            p.draw.circle(surface, color, (x, y), int(23 + pulse), 3)
            p.draw.circle(surface, WHITE, (x, y), 6)
            p.draw.line(surface, WHITE, (x-33, y), (x-13, y), 2)
            p.draw.line(surface, WHITE, (x+13, y), (x+33, y), 2)
            self.text(surface, side, x + 30, y - 34, self.font_sm, color, shadow=True)

    def draw_playfield(self):
        p = self.pg
        field = p.Surface((PLAY_W, PLAY_H))
        if self.bg_frame is not None and self.camera_visible:
            field.blit(self.bg_frame, (0, 0))
            cover = p.Surface((PLAY_W, PLAY_H), p.SRCALPHA)
            cover.fill((7, 17, 37, 115))
            field.blit(cover, (0, 0))
        else:
            for yy in range(PLAY_H):
                f = yy / PLAY_H
                p.draw.line(field, (int(12 + 13*f), int(33 + 15*f), int(50 + 23*f)),
                            (0, yy), (PLAY_W, yy))
            # A subtle retro scan grid when no video is displayed.
            shift = int(self.frame_t * 7) % 44
            for xx in range(0, PLAY_W + 44, 44):
                p.draw.line(field, (33, 65, 78), (xx, 0), (xx, PLAY_H), 1)
            for yy in range(shift, PLAY_H, 44):
                p.draw.line(field, (33, 65, 78), (0, yy), (PLAY_W, yy), 1)
        # Corner reticles and a tiny live-mode chip.
        for xx, yy, sx, sy in ((16,16,1,1),(PLAY_W-16,16,-1,1),
                                (16,PLAY_H-16,1,-1),(PLAY_W-16,PLAY_H-16,-1,-1)):
            p.draw.line(field, CYAN, (xx, yy), (xx + sx*28, yy), 2)
            p.draw.line(field, CYAN, (xx, yy), (xx, yy + sy*25), 2)
        self.translucent_rect(field, (21,18,213,34), NAVY, 213, 9)
        caption = "LIVE CAMERA / POSE" if self.camera and self.camera_visible else "ARCADE / MOUSE READY"
        self.text(field, caption, 34, 26, self.font_xs, CYAN)
        self.text(field, "SWAT THE MOSQUITOES!", PLAY_W - 256, 24, self.font_sm, WHITE)
        for bug in self.rules.bugs:
            self.draw_bug(field, bug)
        for ring in self.rings:
            x, y, t, dur, c = ring
            r = int(18 + 72 * t / dur)
            p.draw.circle(field, c, (int(x),int(y)), r, max(1, int(5*(1-t/dur))))
        for x, y, vx, vy, ttl, lifetime, c in self.particles:
            p.draw.circle(field, c, (int(x), int(y)), max(1, int(5*ttl/lifetime)))
        for x, y, label, ttl, c in self.floats:
            self.text(field, label, x, y, self.font_md, c, center=True, shadow=True)
        self.draw_hands(field)
        # Keyboard cursor, so hand/mouse are never the only available input.
        cx, cy = int(self.aim[0]*PLAY_W), int(self.aim[1]*PLAY_H)
        p.draw.circle(field, (245, 245, 247), (cx, cy), 13, 1)
        p.draw.line(field, (245,245,247), (cx-19,cy), (cx-9,cy), 1)
        p.draw.line(field, (245,245,247), (cx+9,cy), (cx+19,cy), 1)
        p.draw.line(field, (245,245,247), (cx,cy-19), (cx,cy-9), 1)
        p.draw.line(field, (245,245,247), (cx,cy+9), (cx,cy+19), 1)
        if self.flash > 0:
            layer = p.Surface((PLAY_W, PLAY_H), p.SRCALPHA)
            layer.fill((*RED, int(70 * self.flash / 0.20)))
            field.blit(layer, (0, 0))
        self.screen.blit(field, (PLAY_X, PLAY_Y))
        p.draw.rect(self.screen, (64, 108, 125),
                    (PLAY_X-2, PLAY_Y-2, PLAY_W+4, PLAY_H+4), width=2, border_radius=14)

    def draw_panel(self):
        p = self.pg
        self.rounded(self.screen, (SIDE_X, SIDE_Y, SIDE_W, SIDE_H), PANEL, 22)
        self.text(self.screen, "FIELD REPORT", SIDE_X+20, SIDE_Y+19, self.font_sm, MUTED)
        p.draw.line(self.screen, (67, 85, 110), (SIDE_X+18,SIDE_Y+49), (SIDE_X+SIDE_W-18,SIDE_Y+49))
        self.text(self.screen, "SCORE", SIDE_X+20, SIDE_Y+67, self.font_xs, MUTED)
        self.text(self.screen, f"{self.rules.score:,}", SIDE_X+18, SIDE_Y+83, self.font_score, WHITE)
        self.text(self.screen, f"BEST  {self.rules.best:,}", SIDE_X+20, SIDE_Y+138, self.font_xs, CYAN)
        p.draw.line(self.screen, (67, 85, 110), (SIDE_X+18,SIDE_Y+163), (SIDE_X+SIDE_W-18,SIDE_Y+163))
        self.text(self.screen, "TIME LEFT", SIDE_X+20, SIDE_Y+179, self.font_xs, MUTED)
        self.text(self.screen, f"{self.rules.left:04.1f}s", SIDE_X+20, SIDE_Y+198,
                  self.font_lg, RED if self.rules.left < 10 else YELLOW)
        self.text(self.screen, "LIVES", SIDE_X+174, SIDE_Y+179, self.font_xs, MUTED)
        for i in range(START_LIVES):
            x = SIDE_X+183+(i%3)*25
            y = SIDE_Y+209+(i//3)*26
            p.draw.circle(self.screen, RED if i < self.rules.lives else (63,75,96), (x,y), 9)
            if i < self.rules.lives:
                p.draw.circle(self.screen, (255,166,172), (x-3,y-3), 2)
        p.draw.line(self.screen, (67, 85, 110), (SIDE_X+18,SIDE_Y+270), (SIDE_X+SIDE_W-18,SIDE_Y+270))
        self.text(self.screen, "COMBO", SIDE_X+20, SIDE_Y+283, self.font_xs, MUTED)
        self.text(self.screen, f"x{self.rules.combo}", SIDE_X+108, SIDE_Y+276, self.font_lg,
                  CYAN if self.rules.combo else WHITE)
        total = self.rules.hits + self.rules.misses
        accuracy = int(self.rules.hits / total * 100) if total else 0
        self.text(self.screen, f"HITS {self.rules.hits}   ACC {accuracy}%", SIDE_X+20, SIDE_Y+325,
                  self.font_xs, MUTED)
        p.draw.line(self.screen, (67, 85, 110), (SIDE_X+18,SIDE_Y+352), (SIDE_X+SIDE_W-18,SIDE_Y+352))
        status_color = GREEN if self.snap.seen and self.pose_enabled else YELLOW
        self.text(self.screen, "INPUT STATUS", SIDE_X+20, SIDE_Y+366, self.font_xs, MUTED)
        p.draw.circle(self.screen, status_color, (SIDE_X+26, SIDE_Y+407), 6)
        label = "HANDS ACTIVE" if self.snap.seen and self.pose_enabled else "MOUSE / KEYBOARD"
        self.text(self.screen, label, SIDE_X+41, SIDE_Y+396, self.font_sm, status_color)
        status = self.snap.status
        self.text(self.screen, status[:37], SIDE_X+20, SIDE_Y+433, self.font_xs, MUTED)
        self.text(self.screen, "GOLD x2.5  /  PINK FAST", SIDE_X+20, SIDE_Y+457, self.font_xs, YELLOW)
        self.text(self.screen, "E  POSE     V  CAMERA", SIDE_X+20, SIDE_Y+479, self.font_xs, WHITE)
        self.text(self.screen, "P  PAUSE     R  RESTART", SIDE_X+20, SIDE_Y+499, self.font_xs, WHITE)

    def draw_overlay(self):
        p = self.pg
        state = self.rules.state
        if state not in ("menu", "countdown", "pause", "over"):
            return
        fade = p.Surface((PLAY_W, PLAY_H), p.SRCALPHA)
        fade.fill((5, 9, 24, 180))
        self.screen.blit(fade, (PLAY_X, PLAY_Y))
        x, y, w, h = PLAY_X+148, PLAY_Y+106, 626, 308
        self.translucent_rect(self.screen, (x,y,w,h), (17,28,49), 242, 23)
        p.draw.rect(self.screen, (73, 127, 143), (x,y,w,h), 2, border_radius=23)
        mid = x + w/2
        if state == "menu":
            self.text(self.screen, "MOSQUITO", mid, y+63, self.font_xl, WHITE, center=True)
            self.text(self.screen, "SMASH!", mid, y+128, self.font_xl, CYAN, center=True)
            self.text(self.screen, "SWAT WITH YOUR HANDS", mid, y+193,
                      self.font_md, YELLOW, center=True)
            self.text(self.screen, "Webcam wrists / mouse click / keyboard aim", mid, y+228,
                      self.font_sm, MUTED, center=True)
            self.rounded(self.screen, (int(mid-151),y+251,302,41), CYAN, 12)
            self.text(self.screen, "SPACE OR CLICK TO START", mid, y+271,
                      self.font_sm, INK, center=True)
        elif state == "countdown":
            self.text(self.screen, "GET READY TO SWAT", mid, y+65,
                      self.font_md, WHITE, center=True)
            self.text(self.screen, str(max(1, math.ceil(self.rules.countdown))),
                      mid, y+184, self.font_xl, YELLOW, center=True)
            self.text(self.screen, "Move both wrists into the camera view", mid, y+259,
                      self.font_sm, MUTED, center=True)
        elif state == "pause":
            self.text(self.screen, "PAUSED", mid, y+121, self.font_xl, YELLOW, center=True)
            self.text(self.screen, "PRESS P TO RESUME", mid, y+225,
                      self.font_md, WHITE, center=True)
        else:
            self.text(self.screen, self.rules.ending, mid, y+63,
                      self.font_lg, PINK, center=True)
            self.text(self.screen, f"FINAL SCORE  {self.rules.score:,}", mid, y+129,
                      self.font_lg, WHITE, center=True)
            self.text(self.screen, f"BEST  {self.rules.best:,}     MAX COMBO  x{self.rules.max_combo}",
                      mid, y+188, self.font_md, CYAN, center=True)
            self.text(self.screen, f"HITS {self.rules.hits}     ESCAPED {self.rules.misses}",
                      mid, y+231, self.font_sm, MUTED, center=True)
            self.text(self.screen, "PRESS R OR CLICK TO PLAY AGAIN", mid, y+275,
                      self.font_sm, YELLOW, center=True)

    def render(self):
        p = self.pg
        self.screen.blit(self.background, (0,0))
        self.text(self.screen, "MOSQUITO", 25, 21, self.font_lg, WHITE)
        self.text(self.screen, "SMASH", 214, 21, self.font_lg, CYAN)
        self.text(self.screen, "YOLO11 POSE  /  ARCADE", 371, 36, self.font_xs, MUTED)
        self.text(self.screen, "60-SECOND SWAT CHALLENGE", 1001, 38, self.font_xs, YELLOW)
        self.draw_playfield()
        self.draw_panel()
        self.draw_overlay()
        p.draw.line(self.screen, (63,84,111), (25,649), (1257,649), 1)
        self.text(self.screen, "HANDS: touch or sweep a mosquito", 29, 669, self.font_sm, WHITE)
        self.text(self.screen, "MOUSE: click / drag", 367, 669, self.font_sm, CYAN)
        self.text(self.screen, "WASD / ARROWS: aim   SPACE: swat", 563, 669, self.font_sm, WHITE)
        self.text(self.screen, "ESC: quit", 1150, 671, self.font_xs, MUTED)
        p.display.flip()

    def handle_mouse(self, pos, old=None):
        x, y = pos
        if not (PLAY_X <= x < PLAY_X + PLAY_W and PLAY_Y <= y < PLAY_Y + PLAY_H):
            return
        coords = ((x-PLAY_X)/PLAY_W, (y-PLAY_Y)/PLAY_H)
        previous = ((old[0]-PLAY_X)/PLAY_W, (old[1]-PLAY_Y)/PLAY_H) if old and (PLAY_X <= old[0] < PLAY_X+PLAY_W and PLAY_Y <= old[1] < PLAY_Y+PLAY_H) else None
        self.swat(coords, previous)

    def run(self):
        p = self.pg
        running = True
        try:
            while running:
                dt = min(0.08, self.clock.tick(FPS) / 1000)
                for event in p.event.get():
                    if event.type == p.QUIT:
                        running = False
                    elif event.type == p.KEYDOWN:
                        if event.key in (p.K_ESCAPE, p.K_q):
                            running = False
                        elif event.key == p.K_r:
                            self.rules.start()
                            self.particles.clear(); self.floats.clear(); self.rings.clear()
                            self.last_hands.clear()
                            self.play_sound("start")
                        elif event.key in (p.K_RETURN, p.K_SPACE) and self.rules.state in ("menu", "over"):
                            self.rules.start()
                            self.play_sound("start")
                        elif event.key == p.K_p:
                            self.rules.pause()
                        elif event.key == p.K_e:
                            self.pose_enabled = not self.pose_enabled if self.camera else False
                        elif event.key == p.K_v:
                            self.camera_visible = not self.camera_visible
                        elif event.key == p.K_SPACE and self.rules.state == "play":
                            self.swat(tuple(self.aim))
                    elif event.type == p.MOUSEBUTTONDOWN and event.button == 1:
                        self.mouse_prev = event.pos
                        if self.rules.state in ("menu", "over"):
                            self.rules.start()
                            self.play_sound("start")
                        elif self.rules.state == "play":
                            self.handle_mouse(event.pos)
                    elif event.type == p.MOUSEMOTION and event.buttons[0]:
                        if self.rules.state == "play":
                            self.handle_mouse(event.pos, self.mouse_prev)
                        self.mouse_prev = event.pos
                    elif event.type == p.MOUSEBUTTONUP and event.button == 1:
                        self.mouse_prev = None
                self.update(dt)
                self.render()
        finally:
            if self.camera:
                self.camera.close()
            p.quit()


def main():
    parser = argparse.ArgumentParser(description="MOSQUITO SMASH - YOLO11 webcam swatting game")
    parser.add_argument("--mouse", action="store_true", help="run without webcam/YOLO (mouse and keyboard only)")
    parser.add_argument("--camera", type=int, default=0, help="webcam device index, default: 0")
    parser.add_argument("--duration", type=float, default=60, help="game length in seconds")
    parser.add_argument("--self-test", action="store_true", help="run headless core-logic tests")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        Game(use_camera=not args.mouse, camera_index=args.camera,
             duration=max(5, args.duration)).run()


if __name__ == "__main__":
    main()
