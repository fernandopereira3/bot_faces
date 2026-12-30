#!/usr/bin/env python3
"""Descanso de tela: rosto em ASCII art com olhos expressivos no terminal.

Recursos:
- Olhos independentes com piscar fluido, piscadela (wink) e varios humores.
- Vaga-lume/mosca que passeia pela tela e e perseguido pelos olhos (fica vesgo
  quando passa no meio do rosto).
- Particulas leves (Zzz quando sonolento, suor quando estressado).
- Reacao leve ao uso de CPU, RAM e temperatura (pensado para Raspberry Pi 3B+,
  usando apenas Python padrao e leitura de /proc e /sys).

Pressione qualquer tecla para sair (ou use --interactive para atalhos).
"""
import argparse
import curses
from itertools import groupby
import math
import random
import signal
import sys
import time

# ---------------------------------------------------------------------------
# Sprites (apenas ASCII e blocos Unicode seguros para TTY/console do Pi)
# ---------------------------------------------------------------------------

EYE = [
    "       ▄▄██████████▄▄       ",
    "    ▄███▀▀        ▀▀███▄    ",
    "  ▄██▀                ▀██▄  ",
    " ██▀                    ▀██ ",
    " ██                      ██ ",
    " ██▄                    ▄██ ",
    "  ▀██▄                ▄██▀  ",
    "    ▀███▄▄        ▄▄███▀    ",
    "       ▀▀██████████▀▀       ",
]
BLINK_MID = [
    "",
    "",
    "    ▄▄████████████████▄▄    ",
    "  ▄██▀                ▀██▄  ",
    " ██                      ██ ",
    "  ▀██▄                ▄██▀  ",
    "    ▀▀████████████████▀▀    ",
    "",
    "",
]
BLINK_NARROW = [
    "",
    "",
    "",
    "  ▄▄████████████████████▄▄  ",
    " ██                      ██ ",
    "  ▀▀████████████████████▀▀  ",
    "",
    "",
    "",
]
CLOSED = [
    "",
    "",
    "",
    "",
    " ▀███▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄███▀ ",
    "",
    "",
    "",
    "",
]
WINK_EYE = [
    "",
    "",
    "       ▄▄██████████▄▄       ",
    "    ▄███▀▀        ▀▀███▄    ",
    "  ▄██▀                ▀██▄  ",
    "",
    "",
    "",
    "",
]
SLEEPY_EYE = [
    "",
    "",
    "",
    " ██████████████████████████ ",
    " ██                      ██ ",
    " ██▄                    ▄██ ",
    "  ▀██▄                ▄██▀  ",
    "    ▀███▄▄        ▄▄███▀    ",
    "       ▀▀██████████▀▀       ",
]
SQUINT_EYE = [
    "",
    "",
    "  ▄▄████████████████████▄▄  ",
    " ██▀                    ▀██ ",
    " ██                      ██ ",
    " ██▄                    ▄██ ",
    "  ▀██▄                ▄██▀  ",
    "    ▀███▄▄        ▄▄███▀    ",
    "       ▀▀██████████▀▀       ",
]

EYE_SHAPES = {
    "open": EYE,
    "blink_mid": BLINK_MID,
    "blink_narrow": BLINK_NARROW,
    "closed": CLOSED,
    "wink": WINK_EYE,
    "sleepy": SLEEPY_EYE,
    "squint": SQUINT_EYE,
}

PUPIL = [
    " ▄██▄ ",
    "██████",
    " ▀██▀ ",
]
# i = iris, p = pupila, h = brilho
PUPIL_MASK_R = [
    " iihi ",
    "iippii",
    " iiii ",
]
PUPIL_MASK_L = [
    " ihii ",
    "iippii",
    " iiii ",
]

PUPIL_SMALL = [
    " ▄▄ ",
    "████",
    " ▀▀ ",
]
PUPIL_SMALL_MASK_R = [
    " ih ",
    "ippi",
    " ii ",
]
PUPIL_SMALL_MASK_L = [
    " hi ",
    "ippi",
    " ii ",
]

# Sobrancelhas do olho esquerdo (28x2, acima do olho); o direito usa o espelho.
# O lado direito de cada sprite e o lado de dentro (perto do nariz).
BROWS = {
    "happy": [
        "      ▄▄▄██████████▄▄▄      ",
        "    ▀▀▀▀            ▀▀▀▀    ",
    ],
    "neutral": [
        "      ▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄      ",
        "      ▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀      ",
    ],
    "surprised": [
        "     ▄▄▄█▀▀▀▀▀▀▀▀▀▀█▄▄▄     ",
        "",
    ],
    "sleepy": [
        "",
        "    ▄▄██▀▀▀▀▀▀▀▀▀▀▀▀██▄▄    ",
    ],
    "angry": [
        "    ██████▄▄▄▄▄▄            ",
        "          ▀▀▀▀▀▀███████     ",
    ],
    "stressed": [
        "           ▄▄▄▄▄▄███████    ",
        "    ███████▀▀▀▀▀▀           ",
    ],
}
BROW_H = 2

# Bochecha corada (fica na linha entre os olhos e a boca)
BLUSH = ["▄████▄"]
BLUSH_X = 2  # distancia da borda do rosto

# Bocas (28x4)
SMILE_MOUTH = [
    "",
    " ██▄                    ▄██ ",
    "  ▀██▄▄              ▄▄██▀  ",
    "     ▀▀██████████████▀▀     ",
]
SURPRISED_MOUTH = [
    "          ▄▄████▄▄          ",
    "         ██▀    ▀██         ",
    "         ██▄    ▄██         ",
    "          ▀▀████▀▀          ",
]
NEUTRAL_MOUTH = [
    "",
    "      ▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄      ",
    "      ▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀      ",
    "",
]
ANGRY_MOUTH = [
    "     ▄▄██████████████▄▄     ",
    "  ▄██▀▀              ▀▀██▄  ",
    " ██▀                    ▀██ ",
    "",
]
SLEEPY_MOUTH = [
    "",
    "           ▄▄▄▄▄▄           ",
    "           ▀▀▀▀▀▀           ",
    "",
]
YAWN_MOUTH = [
    "         ▄▄██████▄▄         ",
    "        ██▀      ▀██        ",
    "        ██▄      ▄██        ",
    "         ▀▀██████▀▀         ",
]
SMIRK_MOUTH = [
    "",
    "                    ▄▄██▀   ",
    "       ▄▄▄▄▄▄▄▄▄▄███▀▀      ",
    "       ▀▀▀▀▀▀▀▀▀▀           ",
]
STRESSED_MOUTH = [
    "    ▄▄████████████████▄▄    ",
    "   ██▀ ▄██▄ ▀██▀ ▄██▄ ▀██   ",
    "   ██▄ ▀██▀ ▄██▄ ▀██▀ ▄██   ",
    "    ▀▀████████████████▀▀    ",
]

MOUTHS = {
    "smile": SMILE_MOUTH,
    "surprised": SURPRISED_MOUTH,
    "neutral": NEUTRAL_MOUTH,
    "angry": ANGRY_MOUTH,
    "sleepy": SLEEPY_MOUTH,
    "yawn": YAWN_MOUTH,
    "smirk": SMIRK_MOUTH,
    "stressed": STRESSED_MOUTH,
}

# Cores (paleta basica de 8 cores: 100% compativel com console do Pi)
IRIS_COLORS = [
    curses.COLOR_CYAN,
    curses.COLOR_GREEN,
    curses.COLOR_BLUE,
    curses.COLOR_MAGENTA,
    curses.COLOR_YELLOW,
    curses.COLOR_RED,
]
FIREFLY_CLR, PARTICLE_CLR, HUD_CLR = 5, 6, 7

# Papel de cor de cada "pixel" do rosto (None = fundo do terminal).
# Cada celula do terminal tem 2 pixels empilhados, desenhados com ▀/▄ (cor de frente + fundo).
R_BORDER, R_SCLERA, R_IRIS, R_PUPIL, R_HIGHLIGHT, R_BLUSH = range(6)
ROLE_COLORS = {
    R_BORDER: curses.COLOR_WHITE,
    R_SCLERA: curses.COLOR_WHITE,  # como fundo, o branco do console e cinza claro
    R_IRIS: curses.COLOR_CYAN,
    R_PUPIL: curses.COLOR_BLACK,
    R_HIGHLIGHT: curses.COLOR_WHITE,
    R_BLUSH: curses.COLOR_MAGENTA,
}
ROLE_BOLD = (R_BORDER, R_IRIS, R_HIGHLIGHT, R_BLUSH)  # so a cor de frente fica clara com bold
MASK_ROLES = {"i": R_IRIS, "p": R_PUPIL, "h": R_HIGHLIGHT}

EYE_W = max(len(r) for r in EYE)
EYE_H = len(EYE)
MOUTH_W = 28
MOUTH_H = 4
GAP = 4
GAP_Y = 1

ALL_MOODS = ("happy", "neutral", "curious", "sleepy", "angry", "surprised", "stressed")


# ---------------------------------------------------------------------------
# Geometria dos olhos e cache de escala
# ---------------------------------------------------------------------------

def interior(line):
    """Colunas livres entre a borda esquerda e a direita de uma linha."""
    if not line:
        return None
    left = len(line) - len(line.lstrip())
    while left < len(line) and line[left] != " ":
        left += 1
    right = len(line.rstrip()) - 1
    while right >= 0 and line[right] != " ":
        right -= 1
    if left > right or line[left:right + 1].strip() != "":
        return None
    return left, right


OPEN_BOUNDS = [interior(row) for row in EYE]


def pupil_fits(px, py, pup_w, pup_h):
    for dy in range(pup_h):
        b = OPEN_BOUNDS[py + dy] if 0 <= py + dy < EYE_H else None
        if not b or px < b[0] or px + pup_w - 1 > b[1]:
            return False
    return True


def pupil_pos(dx, dy, pup_w, pup_h):
    """Converte direcao (-1..1) em posicao valida da pupila dentro do olho."""
    cx = (EYE_W - pup_w) / 2.0
    cy = (EYE_H - pup_h) / 2.0
    rx, ry = 9.0, 2.5
    for scale in (1.0, 0.85, 0.7, 0.5, 0.3, 0.0):
        px = round(cx + dx * rx * scale)
        py = round(cy + dy * ry * scale)
        if pupil_fits(px, py, pup_w, pup_h):
            return px, py
    return round(cx), round(cy)


HALF = {"█": (True, True), "▀": (True, False), "▄": (False, True)}


def to_pixels(lines, width, role, mask=None):
    """Arte em meio-bloco -> grade de pixels (2 por celula, na vertical) com o papel de cor."""
    grid = []
    for i, line in enumerate(lines):
        top, bot = [], []
        for j, ch in enumerate(line.ljust(width)):
            r = MASK_ROLES.get(mask[i][j]) if mask else role
            t, b = HALF.get(ch, (False, False))
            top.append(r if t else None)
            bot.append(r if b else None)
        grid += [top, bot]
    return grid


def fill_inside(grid):
    """Pinta de esclera os pixels vazios cercados pela borda (flood fill a partir de fora)."""
    h, w = len(grid), len(grid[0])
    outside = set()
    stack = [(y, x) for y in range(h) for x in (0, w - 1)] + [(y, x) for y in (0, h - 1) for x in range(w)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < h and 0 <= x < w and grid[y][x] is None and (y, x) not in outside:
            outside.add((y, x))
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    for y in range(h):
        for x in range(w):
            if grid[y][x] is None and (y, x) not in outside:
                grid[y][x] = R_SCLERA
    return grid


EYE_PIXELS = {name: fill_inside(to_pixels(art, EYE_W, R_BORDER)) for name, art in EYE_SHAPES.items()}
PUPIL_PIXELS = {  # (pequena, olhando para a esquerda) -> grade
    (False, False): to_pixels(PUPIL, len(PUPIL[0]), None, PUPIL_MASK_R),
    (False, True): to_pixels(PUPIL, len(PUPIL[0]), None, PUPIL_MASK_L),
    (True, False): to_pixels(PUPIL_SMALL, len(PUPIL_SMALL[0]), None, PUPIL_SMALL_MASK_R),
    (True, True): to_pixels(PUPIL_SMALL, len(PUPIL_SMALL[0]), None, PUPIL_SMALL_MASK_L),
}


def role_pair(fg, bg):
    return 8 + fg * 7 + (0 if bg is None else bg + 1)


MAX_PAIR = role_pair(R_BLUSH, R_BLUSH)


def init_role_pairs(only=None):
    """Cria um par de cores para cada (frente, fundo); com only, refaz so os pares desse papel."""
    for fg, fg_color in ROLE_COLORS.items():
        for bg in (None, *ROLE_COLORS):
            if only is None or only in (fg, bg):
                curses.init_pair(role_pair(fg, bg), fg_color, -1 if bg is None else ROLE_COLORS[bg])


def role_attr(fg, bg, has_color):
    if not has_color:
        return curses.A_BOLD
    return curses.color_pair(role_pair(fg, bg)) | (curses.A_BOLD if fg in ROLE_BOLD else 0)


def cell(t, b, has_color):
    """Dois pixels empilhados -> (caractere, attr), ou None se os dois forem fundo."""
    if not has_color:  # sem cor nao da para pintar esclera nem pupila: viram fundo
        t = None if t in (R_SCLERA, R_PUPIL) else t
        b = None if b in (R_SCLERA, R_PUPIL) else b
    if t == b:
        return None if t is None else ("█", role_attr(t, None, has_color))
    if t is None:
        return ("▄", role_attr(b, None, has_color))
    if b is None:
        return ("▀", role_attr(t, None, has_color))
    if b in ROLE_BOLD and t not in ROLE_BOLD:  # cor clara so funciona como frente
        return ("▄", role_attr(b, t, has_color))
    return ("▀", role_attr(t, b, has_color))


def grid_runs(grid, s, has_color, oy=0, ox=0):
    """Amplia a grade s vezes e junta celulas vizinhas de mesmo attr em (y, x, texto, attr)."""
    runs = []
    for row in range(len(grid) * s // 2):
        top, bot = grid[2 * row // s], grid[(2 * row + 1) // s]
        cells = [cell(top[x // s], bot[x // s], has_color) for x in range(len(top) * s)]
        x = ox
        for attr, grp in groupby(cells, key=lambda c: c and c[1]):
            grp = list(grp)
            if attr is not None:
                runs.append((oy + row, x, "".join(c[0] for c in grp), attr))
            x += len(grp)
    return runs


class SpriteCache:
    """Sprites ja ampliados em trechos prontos para desenhar; refeitos so quando a escala muda."""

    def __init__(self, has_color):
        self.has_color = has_color
        self.scale = 0

    def _runs(self, lines, width, role):
        return grid_runs(to_pixels(lines, width, role), self.scale, self.has_color)

    def ensure(self, s):
        if s == self.scale:
            return
        self.scale = s
        self.eyes = {k: grid_runs(g, s, self.has_color) for k, g in EYE_PIXELS.items()}
        self.mouths = {k: self._runs(v, MOUTH_W, R_BORDER) for k, v in MOUTHS.items()}
        self.brows = {  # (esquerda, direita espelhada)
            k: (self._runs(v, EYE_W, R_BORDER), self._runs([ln[::-1] for ln in v], EYE_W, R_BORDER))
            for k, v in BROWS.items()
        }
        self.blush = self._runs(BLUSH, len(BLUSH[0]), R_BLUSH)
        self.pupils = {}

    def pupil(self, shape, px, py, key):
        """Pupila recortada pela esclera do formato atual (cache por posicao)."""
        runs = self.pupils.get((shape, px, py, key))
        if runs is None:
            eye = EYE_PIXELS[shape]
            region = [
                [p if p is not None and eye[2 * py + dy][px + dx] == R_SCLERA else eye[2 * py + dy][px + dx]
                 for dx, p in enumerate(row)]
                for dy, row in enumerate(PUPIL_PIXELS[key])
            ]
            runs = grid_runs(region, self.scale, self.has_color, py * self.scale, px * self.scale)
            self.pupils[(shape, px, py, key)] = runs
        return runs


# ---------------------------------------------------------------------------
# Monitor leve de sistema (CPU / RAM / temperatura do SoC)
# ---------------------------------------------------------------------------

class SysMonitor:
    """Le /proc e /sys a cada poucos segundos com custo quase nulo."""

    def __init__(self, enabled=True, interval=2.0):
        self.enabled = enabled
        self.interval = interval
        self.last_poll = 0.0
        self._prev_cpu = None
        self.cpu = 0.0
        self.ram = 0.0
        self.temp = None

    @staticmethod
    def _read_cpu_times():
        try:
            with open("/proc/stat", "r", encoding="utf-8") as f:
                parts = f.readline().split()
            if parts and parts[0] == "cpu":
                vals = [int(x) for x in parts[1:]]
                idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
                return sum(vals), idle
        except OSError:
            pass
        return None

    @staticmethod
    def _read_ram_pct():
        try:
            total = avail = None
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        total = int(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        avail = int(line.split()[1])
                    if total and avail is not None:
                        break
            if total and avail is not None:
                return max(0.0, min(100.0, (1.0 - avail / total) * 100.0))
        except (OSError, ValueError):
            pass
        return 0.0

    @staticmethod
    def _read_temp_c():
        for path in (
            "/sys/class/thermal/thermal_zone0/temp",
            "/sys/class/hwmon/hwmon0/temp1_input",
        ):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = int(f.read().strip())
                return raw / 1000.0 if raw > 200 else float(raw)
            except (OSError, ValueError):
                continue
        return None

    def update(self, now):
        if not self.enabled or now - self.last_poll < self.interval:
            return
        self.last_poll = now
        cur = self._read_cpu_times()
        if cur and self._prev_cpu:
            dt_total = cur[0] - self._prev_cpu[0]
            dt_idle = cur[1] - self._prev_cpu[1]
            if dt_total > 0:
                self.cpu = max(0.0, min(100.0, (1.0 - dt_idle / dt_total) * 100.0))
        self._prev_cpu = cur
        self.ram = self._read_ram_pct()
        self.temp = self._read_temp_c()

    @property
    def overheat(self):
        return self.enabled and self.temp is not None and self.temp >= 75.0

    @property
    def stressed(self):
        if not self.enabled:
            return False
        if self.cpu >= 75.0 or self.ram >= 88.0:
            return True
        if self.temp is not None and self.temp >= 68.0:
            return True
        return False

    @property
    def very_idle(self):
        if not self.enabled:
            return False
        temp_ok = self.temp is None or self.temp < 55.0
        return self.cpu < 12.0 and self.ram < 70.0 and temp_ok


# ---------------------------------------------------------------------------
# Vaga-lume / mosca que passeia pela tela
# ---------------------------------------------------------------------------

class Firefly:
    """Pontinho luminoso que entra, passeia pela tela e e seguido pelos olhos."""

    def __init__(self, now):
        self.active = False
        self.x = 0.0
        self.y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.tx = 0.0
        self.ty = 0.0
        self.trail = []
        self.spawn_at = now + random.uniform(6.0, 14.0)
        self.leave_at = 0.0
        self.next_wp = 0.0
        self.phase = 0.0
        self.leaving = False
        self.near_nose_time = 0.0

    def spawn(self, now, w, h):
        self.active = True
        self.leaving = False
        self.trail.clear()
        self.near_nose_time = 0.0
        self.phase = random.uniform(0, 2 * math.pi)
        edge = random.choice(("left", "right", "top", "bottom"))
        if edge == "left":
            self.x, self.y = 1.0, random.uniform(2, max(3, h - 3))
        elif edge == "right":
            self.x, self.y = max(2.0, w - 2.0), random.uniform(2, max(3, h - 3))
        elif edge == "top":
            self.x, self.y = random.uniform(2, max(3, w - 3)), 1.0
        else:
            self.x, self.y = random.uniform(2, max(3, w - 3)), max(2.0, h - 2.0)
        self.vx = 0.0
        self.vy = 0.0
        self.leave_at = now + random.uniform(8.0, 15.0)
        self._pick_waypoint(now, w, h, center_bias=True)

    def _pick_waypoint(self, now, w, h, center_bias=False):
        if center_bias and random.random() < 0.45:
            # Passa perto do meio do rosto para deixar o olhar vesgo!
            self.tx = w * 0.5 + random.uniform(-w * 0.12, w * 0.12)
            self.ty = h * 0.45 + random.uniform(-h * 0.14, h * 0.14)
        else:
            self.tx = random.uniform(max(2.0, w * 0.1), max(3.0, w * 0.9))
            self.ty = random.uniform(max(2.0, h * 0.12), max(3.0, h * 0.85))
        self.next_wp = now + random.uniform(1.4, 3.0)

    def shoo(self, w, h):
        if not self.active or self.leaving:
            return
        self.leaving = True
        self.tx = -6.0 if self.x < w / 2 else w + 6.0
        self.ty = random.uniform(0.0, float(h))

    def update(self, now, dt, w, h, nose_x, nose_y):
        if not self.active:
            if now >= self.spawn_at and w >= 20 and h >= 10:
                self.spawn(now, w, h)
            return

        if not self.leaving and now >= self.leave_at:
            self.shoo(w, h)
        elif not self.leaving and now >= self.next_wp:
            self._pick_waypoint(now, w, h, center_bias=True)

        # Movimento suave com leve oscilacao organica
        dx = self.tx - self.x
        dy = self.ty - self.y
        accel = 5.5 if self.leaving else 3.2
        self.vx += (dx * accel - self.vx * 2.8) * dt
        self.vy += (dy * accel - self.vy * 2.8) * dt

        wobble_x = math.cos(now * 5.2 + self.phase) * 4.5
        wobble_y = math.sin(now * 7.1 + self.phase) * 2.2
        self.x += (self.vx + wobble_x) * dt
        self.y += (self.vy + wobble_y) * dt

        if not self.leaving:
            self.x = max(1.0, min(w - 2.0, self.x))
            self.y = max(1.0, min(h - 2.0, self.y))

        # Rastro curto
        ix, iy = round(self.x), round(self.y)
        if not self.trail or self.trail[-1] != (ix, iy):
            self.trail.append((ix, iy))
            if len(self.trail) > 4:
                self.trail.pop(0)

        # Verifica se esta rondando bem no meio dos olhos
        dist = math.hypot(self.x - nose_x, (self.y - nose_y) * 2.0)
        if not self.leaving and dist < max(10.0, w * 0.14):
            self.near_nose_time += dt
        else:
            self.near_nose_time = max(0.0, self.near_nose_time - dt * 0.7)

        if self.leaving and (self.x < -3 or self.x > w + 3 or self.y < -3 or self.y > h + 3):
            self.active = False
            self.spawn_at = now + random.uniform(14.0, 28.0)


# ---------------------------------------------------------------------------
# Animacao de piscar / piscadela por olho
# ---------------------------------------------------------------------------

class EyeBlink:
    """Controla a animacao de piscar ou piscadela de um olho individual."""

    def __init__(self):
        self.kind = None  # "blink" | "wink" | None
        self.start = 0.0
        self.duration = 0.22

    def trigger(self, now, kind="blink", slow=False):
        self.kind = kind
        self.start = now
        if kind == "wink":
            self.duration = 0.48
        else:
            self.duration = 0.46 if slow else 0.22

    def shape(self, now, base_shape):
        if self.kind is None:
            return base_shape
        t = (now - self.start) / self.duration
        if t >= 1.0:
            self.kind = None
            return base_shape
        if self.kind == "wink":
            if t < 0.12 or t > 0.88:
                return "blink_mid"
            return "wink"
        # Piscar fluido: aberto -> meio -> estreito -> fechado -> estreito -> meio
        if t < 0.18:
            return "blink_mid"
        if t < 0.32:
            return "blink_narrow"
        if t < 0.68:
            return "closed"
        if t < 0.82:
            return "blink_narrow"
        return "blink_mid"

    @property
    def active(self):
        return self.kind is not None


# ---------------------------------------------------------------------------
# Particulas leves (Zzz e gotas de suor)
# ---------------------------------------------------------------------------

class Particle:
    __slots__ = ("x", "y", "vx", "vy", "born", "life", "kind", "phase")

    def __init__(self, x, y, vx, vy, born, life, kind):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.born = born
        self.life = life
        self.kind = kind
        self.phase = random.uniform(0, 2 * math.pi)


# ---------------------------------------------------------------------------
# Desenho no curses
# ---------------------------------------------------------------------------

def put(win, y, x, text, attr=0):
    if y < 0 or x < 0:
        return
    try:
        win.addstr(y, x, text, attr)
    except curses.error:
        pass


def draw_runs(win, oy, ox, runs):
    for y, x, text, attr in runs:
        put(win, oy + y, ox + x, text, attr)


def draw_eye(win, oy, ox, look, shape, cache, small_pupil=False):
    draw_runs(win, oy, ox, cache.eyes[shape])
    if shape in ("closed", "wink"):
        return
    key = (small_pupil, look[0] < -0.35)
    grid = PUPIL_PIXELS[key]
    px, py = pupil_pos(look[0], look[1], len(grid[0]), len(grid) // 2)
    draw_runs(win, oy, ox, cache.pupil(shape, px, py, key))


def draw_firefly(win, ff, now, h, w, has_color=True):
    if not ff.active:
        return
    trail_attr = (curses.color_pair(FIREFLY_CLR) if has_color else 0) | curses.A_DIM
    body_attr = (curses.color_pair(FIREFLY_CLR) if has_color else 0) | curses.A_BOLD

    for idx, (tx, ty) in enumerate(ff.trail[:-1]):
        if 0 <= ty < h and 0 <= tx < w - 1:
            ch = "." if idx == 0 else ","
            put(win, ty, tx, ch, trail_attr)

    fx, fy = round(ff.x), round(ff.y)
    if 0 <= fy < h and 0 <= fx < w - 1:
        # Pulso luminoso suave
        pulse = math.sin(now * 10.0 + ff.phase)
        ch = "*" if pulse > 0.2 else ("+" if pulse > -0.4 else "o")
        put(win, fy, fx, ch, body_attr)


def draw_particles(win, particles, now, h, w, has_color=True):
    attr_base = curses.color_pair(PARTICLE_CLR) if has_color else 0
    for p in particles:
        age = (now - p.born) / p.life
        px, py = round(p.x), round(p.y)
        if not (0 <= py < h and 0 <= px < w - 1):
            continue
        if p.kind == "zzz":
            ch = "Z" if age > 0.55 else "z"
            attr = attr_base | (curses.A_DIM if age > 0.75 else curses.A_BOLD)
        else:
            ch = "'" if age < 0.25 else ("," if age < 0.65 else "o")
            attr = attr_base | curses.A_BOLD
        put(win, py, px, ch, attr)


def set_iris(color, has_color):
    if has_color:
        ROLE_COLORS[R_IRIS] = color
        init_role_pairs(only=R_IRIS)


def pick_mood(sysmon):
    if sysmon.overheat:
        return "angry"
    if sysmon.stressed:
        return "stressed"
    if sysmon.very_idle:
        moods = ("happy", "neutral", "curious", "sleepy", "angry", "surprised")
        weights = (4, 3, 2, 4, 1, 1)
    else:
        moods = ("happy", "neutral", "curious", "sleepy", "angry", "surprised")
        weights = (5, 3, 3, 2, 2, 1)
    return random.choices(moods, weights)[0]


def clamp(val, lo, hi):
    return lo if val < lo else (hi if val > hi else val)


# ---------------------------------------------------------------------------
# Loop principal
# ---------------------------------------------------------------------------

def main(stdscr, args):
    try:
        curses.curs_set(0)
    except curses.error:
        pass  # alguns terminais nao suportam esconder o cursor
    stdscr.nodelay(True)

    has_color = curses.has_colors()
    if has_color:
        curses.start_color()
        has_color = curses.COLOR_PAIRS > MAX_PAIR  # poucos pares de cor: desenha monocromatico
    if has_color:
        curses.use_default_colors()
        init_role_pairs()
        curses.init_pair(FIREFLY_CLR, curses.COLOR_YELLOW, -1)
        curses.init_pair(PARTICLE_CLR, curses.COLOR_CYAN, -1)
        curses.init_pair(HUD_CLR, curses.COLOR_WHITE, -1)

    base_iris = random.choice(IRIS_COLORS)
    active_iris = base_iris
    set_iris(active_iris, has_color)

    cache = SpriteCache(has_color)
    sysmon = SysMonitor(enabled=not args.no_sys, interval=2.0)
    now = time.monotonic()
    firefly = Firefly(now)
    blink_l = EyeBlink()
    blink_r = EyeBlink()
    particles = []

    look_l = [0.0, 0.0]
    look_r = [0.0, 0.0]
    target_l = [0.0, 0.0]
    target_r = [0.0, 0.0]

    mood = args.mood or "happy"
    locked_mood = args.mood is not None
    curious_side = 0  # 0 = esquerdo semicerrado, 1 = direito
    show_hud = args.hud

    next_move = 0.0
    next_blink = now + random.uniform(2.0, 5.0)
    next_mood = now + random.uniform(7.0, 14.0)
    next_particle = now + 1.0
    sleep_start = now
    prev_effective_mood = None
    startled_until = 0.0

    frame_dt = 1.0 / max(5, min(60, args.fps))
    prev_t = now

    while True:
        now = time.monotonic()
        dt = min(0.25, max(0.001, now - prev_t))
        prev_t = now

        # Entrada de teclado
        ch = stdscr.getch()
        if ch != -1 and ch != curses.KEY_RESIZE:
            if not args.interactive:
                return
            if ch in (ord("q"), ord("Q"), 27):
                return
            if ch == ord(" "):
                blink_l.trigger(now, "blink", slow=(mood == "sleepy"))
                blink_r.trigger(now, "blink", slow=(mood == "sleepy"))
            elif ch in (ord("w"), ord("W")):
                random.choice((blink_l, blink_r)).trigger(now, "wink")
            elif ch in (ord("f"), ord("F")):
                h0, w0 = stdscr.getmaxyx()
                firefly.spawn(now, w0, h0)
            elif ch in (ord("c"), ord("C")):
                base_iris = random.choice([c for c in IRIS_COLORS if c != base_iris])
            elif ch in (ord("h"), ord("H")):
                show_hud = not show_hud
            elif ord("1") <= ch <= ord("7"):
                mood = ALL_MOODS[ch - ord("1")]
                curious_side = random.choice((0, 1))
                next_mood = now + random.uniform(10.0, 18.0)
                locked_mood = False

        # Atualiza metricas do sistema (a cada ~2s)
        sysmon.update(now)

        # Dimensoes da tela e escala cacheada
        h, w = stdscr.getmaxyx()
        base_face_w = EYE_W * 2 + GAP
        base_face_h = BROW_H + EYE_H + GAP_Y + MOUTH_H
        avail_h = h - (1 if show_hud else 0)
        s = max(1, min(w // base_face_w, max(1, avail_h) // base_face_h))
        cache.ensure(s)

        eye_w_s, eye_h_s = EYE_W * s, EYE_H * s
        gap_s, gap_y_s = GAP * s, GAP_Y * s
        mouth_w_s, mouth_h_s = MOUTH_W * s, MOUTH_H * s
        face_w = eye_w_s * 2 + gap_s
        brow_h_s = BROW_H * s
        face_h = brow_h_s + eye_h_s + gap_y_s + mouth_h_s

        # Respiracao sutil (1 linha de amplitude quando ha folga vertical)
        breath = 0
        if avail_h - face_h >= 4:
            breath = round(math.sin(now * 1.25) * 0.55)

        oy = max(0, (avail_h - face_h) // 2 + breath)
        ox = max(0, (w - face_w) // 2)
        eye_oy = oy + brow_h_s  # sobrancelhas em cima, olhos logo abaixo

        # Centros dos olhos e do nariz (para o vaga-lume)
        l_cx = ox + eye_w_s * 0.5
        r_cx = ox + eye_w_s + gap_s + eye_w_s * 0.5
        eye_cy = eye_oy + eye_h_s * 0.5
        nose_x = ox + face_w * 0.5
        nose_y = eye_cy

        # Atualiza vaga-lume
        firefly.update(now, dt, w, avail_h, nose_x, nose_y)

        # Atualiza humor (respeitando estresse/superaquecimento do sistema)
        night = time.localtime().tm_hour < 6  # dorme das 00h as 06h (hora local do sistema)
        if locked_mood:
            effective_mood = mood
        elif sysmon.overheat:
            effective_mood = "angry"
        elif night:
            effective_mood = "sleepy"
        elif sysmon.stressed:
            effective_mood = "stressed"
        elif now < startled_until:
            effective_mood = "surprised"
        else:
            if now >= next_mood:
                mood = pick_mood(sysmon)
                curious_side = random.choice((0, 1))
                dur = random.uniform(9.0, 16.0) if mood == "sleepy" else random.uniform(7.0, 15.0)
                next_mood = now + dur
            effective_mood = mood

        if effective_mood == "sleepy" and prev_effective_mood != "sleepy":
            sleep_start = now
            blink_l.kind = None
            blink_r.kind = None
        prev_effective_mood = effective_mood

        sleep_elapsed = (now - sleep_start) if effective_mood == "sleepy" else 0.0
        asleep = effective_mood == "sleepy" and sleep_elapsed >= 1.6

        # Reacao se o vaga-lume ficar rondando perto demais do nariz
        nose_limit = 1.2 if asleep else 2.4
        if not night and firefly.active and not firefly.leaving and firefly.near_nose_time > nose_limit:
            startled_until = now + 1.6
            firefly.shoo(w, avail_h)
            if asleep and not locked_mood:
                mood = "neutral"
                next_mood = now + random.uniform(6.0, 12.0)
            particles = [p for p in particles if p.kind != "zzz"]
            blink_l.trigger(now, "blink")
            blink_r.trigger(now, "blink")
            if not locked_mood:
                effective_mood = "surprised"
                asleep = False

        # Cor da iris sincronizada com o humor
        if effective_mood == "angry":
            desired_iris = curses.COLOR_RED
        elif effective_mood == "stressed":
            desired_iris = curses.COLOR_YELLOW if not sysmon.overheat else curses.COLOR_RED
        else:
            desired_iris = base_iris
        if desired_iris != active_iris:
            active_iris = desired_iris
            set_iris(active_iris, has_color)

        # Direcao do olhar: dormindo nao mexe; acordado segue o vaga-lume ou passeia
        if asleep:
            target_l = [0.0, 0.2]
            target_r = [0.0, 0.2]
            lerp = 0.08
        elif firefly.active:
            scale_x = max(12.0, w * 0.28)
            scale_y = max(6.0, avail_h * 0.28)
            target_l = [
                clamp((firefly.x - l_cx) / scale_x, -1.0, 1.0),
                clamp(((firefly.y - eye_cy) * 2.0) / scale_y, -1.0, 1.0),
            ]
            target_r = [
                clamp((firefly.x - r_cx) / scale_x, -1.0, 1.0),
                clamp(((firefly.y - eye_cy) * 2.0) / scale_y, -1.0, 1.0),
            ]
            lerp = 0.32
        else:
            if now >= next_move:
                ang = random.uniform(0, 2 * math.pi)
                if effective_mood == "sleepy":
                    r = random.choice((0.0, 0.2, 0.35))
                    delay = random.uniform(2.0, 4.5)
                elif effective_mood in ("stressed", "surprised"):
                    r = random.choice((0.6, 1.0, 1.0))
                    delay = random.uniform(0.45, 1.2)
                elif effective_mood == "curious":
                    # Olha mais de canto
                    ang = random.choice((0.0, math.pi)) + random.uniform(-0.3, 0.3)
                    r = random.uniform(0.7, 1.0)
                    delay = random.uniform(1.5, 3.2)
                else:
                    r = random.choice((0.0, 0.55, 0.9, 1.0))
                    delay = random.uniform(0.9, 3.0)
                tx = math.cos(ang) * r
                ty = math.sin(ang) * r
                target_l = [tx, ty]
                target_r = [tx, ty]
                next_move = now + delay
            lerp = 0.08 if effective_mood == "sleepy" else (0.30 if effective_mood in ("angry", "stressed") else 0.18)

        factor = 1.0 - (1.0 - lerp) ** (dt * 30.0)
        look_l[0] += (target_l[0] - look_l[0]) * factor
        look_l[1] += (target_l[1] - look_l[1]) * factor
        look_r[0] += (target_r[0] - look_r[0]) * factor
        look_r[1] += (target_r[1] - look_r[1]) * factor

        # Piscadas e piscadelas (wink) — nao pisca enquanto esta dormindo de olhos fechados
        if asleep:
            next_blink = max(next_blink, now + 1.5)
        elif now >= next_blink and not blink_l.active and not blink_r.active:
            if effective_mood == "happy" and not firefly.active and random.random() < 0.22:
                # Piscadela simpatica de um olho so
                random.choice((blink_l, blink_r)).trigger(now, "wink")
                next_blink = now + random.uniform(2.5, 5.5)
            else:
                slow = effective_mood == "sleepy"
                blink_l.trigger(now, "blink", slow=slow)
                blink_r.trigger(now, "blink", slow=slow)
                if random.random() < 0.14 and not slow:
                    next_blink = now + 0.36  # piscada dupla
                else:
                    next_blink = now + random.uniform(2.2, 6.0)
                if random.random() < 0.25:
                    base_iris = random.choice([c for c in IRIS_COLORS if c != base_iris])

        # Particulas (Zzz apenas quando os olhos estao fechados dormindo, ou suor no estresse)
        if now >= next_particle:
            if asleep:
                particles.append(Particle(
                    x=min(w - 2, ox + face_w + 1),
                    y=max(1, oy + 1),
                    vx=1.2,
                    vy=-2.2,
                    born=now,
                    life=2.4,
                    kind="zzz",
                ))
                next_particle = now + random.uniform(0.85, 1.35)
            elif effective_mood == "stressed" or sysmon.overheat:
                side = random.choice((-1, 1))
                px = ox - 2 if side < 0 else ox + face_w + 1
                particles.append(Particle(
                    x=clamp(px, 1, max(1, w - 2)),
                    y=max(0, eye_oy + eye_h_s // 4),
                    vx=side * 0.4,
                    vy=3.5,
                    born=now,
                    life=1.1,
                    kind="sweat",
                ))
                next_particle = now + random.uniform(0.45, 0.95)
            else:
                next_particle = now + 0.4

        alive = []
        for p in particles:
            if p.kind == "zzz" and not asleep:
                continue
            if now - p.born < p.life:
                if p.kind == "zzz":
                    p.x += (p.vx + math.sin(now * 3.0 + p.phase) * 1.4) * dt
                    p.y += p.vy * dt
                else:
                    p.vy += 6.0 * dt
                    p.x += p.vx * dt
                    p.y += p.vy * dt
                alive.append(p)
        particles = alive

        # Seleciona formas de olhos, boca, palpebras e tremor conforme o humor
        if effective_mood == "sleepy":
            if asleep:
                base_l, base_r = "closed", "closed"
                mouth_key = "sleepy"
            elif sleep_elapsed >= 1.35:
                base_l, base_r = "blink_narrow", "blink_narrow"
                mouth_key = "sleepy"
            else:
                base_l, base_r = "sleepy", "sleepy"
                mouth_key = "yawn"
        elif effective_mood == "curious":
            base_l = "squint" if curious_side == 0 else "open"
            base_r = "open" if curious_side == 0 else "squint"
            mouth_key = "smirk"
        elif effective_mood == "angry":
            base_l, base_r = "open", "open"
            mouth_key = "angry"
        elif effective_mood == "surprised":
            base_l, base_r = "open", "open"
            mouth_key = "surprised"
        elif effective_mood == "stressed":
            base_l, base_r = "open", "open"
            mouth_key = "stressed"
        elif effective_mood == "neutral":
            base_l, base_r = "open", "open"
            mouth_key = "neutral"
        else:
            base_l, base_r = "open", "open"
            mouth_key = "smile"

        if asleep:
            shape_l, shape_r = "closed", "closed"
        else:
            shape_l = blink_l.shape(now, base_l)
            shape_r = blink_r.shape(now, base_r)
        small_pupil = effective_mood in ("surprised", "stressed")
        brow_l = brow_r = "angry" if sysmon.overheat else effective_mood
        if brow_l == "curious":  # erguida no olho aberto, baixa no semicerrado
            brow_l, brow_r = ("sleepy", "surprised") if curious_side == 0 else ("surprised", "sleepy")

        # Tremor sutil quando bravo/estressado
        shake_x = 0
        if effective_mood in ("angry", "stressed") and w > face_w + 2:
            if random.random() < 0.35:
                shake_x = random.choice((-1, 1))
        draw_ox = clamp(ox + shake_x, 0, max(0, w - face_w))

        # Renderizacao
        stdscr.erase()
        r_ox = draw_ox + eye_w_s + gap_s
        draw_runs(stdscr, oy, draw_ox, cache.brows[brow_l][0])
        draw_runs(stdscr, oy, r_ox, cache.brows[brow_r][1])
        draw_eye(stdscr, eye_oy, draw_ox, look_l, shape_l, cache, small_pupil)
        draw_eye(stdscr, eye_oy, r_ox, look_r, shape_r, cache, small_pupil)
        if effective_mood == "happy":
            cheek_y = eye_oy + eye_h_s
            draw_runs(stdscr, cheek_y, draw_ox + BLUSH_X * s, cache.blush)
            draw_runs(stdscr, cheek_y, draw_ox + face_w - (BLUSH_X + len(BLUSH[0])) * s, cache.blush)
        draw_runs(stdscr, eye_oy + eye_h_s + gap_y_s, draw_ox + (face_w - mouth_w_s) // 2, cache.mouths[mouth_key])
        draw_particles(stdscr, particles, now, avail_h, w, has_color=has_color)
        draw_firefly(stdscr, firefly, now, avail_h, w, has_color=has_color)

        if show_hud and h >= 2:
            parts = [f"humor:{effective_mood}"]
            if sysmon.enabled:
                parts.append(f"CPU:{sysmon.cpu:4.0f}%")
                parts.append(f"RAM:{sysmon.ram:2.0f}%")
                if sysmon.temp is not None:
                    parts.append(f"{sysmon.temp:.1f}C")
            if args.interactive:
                parts.append("[1-7 humor | espaco piscar | w wink | f mosca | c cor | q sair]")
            hud_text = "  ".join(parts)[: max(0, w - 1)]
            hud_attr = (curses.color_pair(HUD_CLR) if has_color else 0) | curses.A_DIM
            put(stdscr, h - 1, 0, hud_text, hud_attr)

        stdscr.refresh()

        elapsed = time.monotonic() - now
        sleep_time = (0.2 if night else frame_dt) - elapsed  # 5 fps de madrugada
        if sleep_time > 0.002:
            time.sleep(sleep_time)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Descanso de tela: rosto em ASCII art no terminal."
    )
    parser.add_argument(
        "--no-sys",
        action="store_true",
        help="Desativa leitura de CPU, RAM e temperatura.",
    )
    parser.add_argument(
        "--hud",
        action="store_true",
        help="Exibe barra discreta de status no rodape.",
    )
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="Modo interativo com atalhos de teclado (sair com q ou Esc).",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=24,
        help="Quadros por segundo (padrao: 24, ideal para Raspberry Pi).",
    )
    parser.add_argument(
        "--mood",
        choices=ALL_MOODS,
        default=None,
        help="Fixa um humor especifico (ex: sleepy, curious, angry, stressed).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    cli_args = parse_args()
    # systemd para o servico com SIGTERM: vira SystemExit para o curses.wrapper restaurar o TTY
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        curses.wrapper(main, cli_args)
    except KeyboardInterrupt:
        pass
