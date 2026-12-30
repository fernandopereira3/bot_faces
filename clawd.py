#!/usr/bin/env python3
"""Descanso de tela: Clawd (Claude), Ferris (Rust) ou serpente do Python em pixel art no terminal.

Mesmo molde do eye.py, com o mascote no lugar do rosto:
- Trabalha no notebook, danca, pula e volta voando de paraquedas, jetpack ou wingsuit.
- Vaga-lume/mosca que passeia pela tela e e perseguido pelos olhos (fica vesgo
  quando passa no meio do rosto).
- Dorme de madrugada ou quando a maquina esta parada, e acorda dancando.
- Reage a CPU, RAM e temperatura: digita suando no estresse, fica vermelho no
  superaquecimento (apenas Python padrao e leitura de /proc e /sys).

Pressione qualquer tecla para sair (ou use --interactive para atalhos).
"""
import argparse
import curses
from functools import lru_cache
from itertools import groupby
import math
import random
import signal
import sys
import time

FPS_ANIM = 12  # quadros por segundo das poses, independente do --fps

ALL_MOODS = ("happy", "neutral", "curious", "sleepy", "angry", "surprised", "stressed")

# ---------------------------------------------------------------------------
# Cores: papel -> (cor em 256 cores, cor no console de 8 cores do Pi)
# ---------------------------------------------------------------------------

BODY, SHADE, HOT, HOT_SHADE, EYE, THING, DARK, RED, CREAM, FIRE, EMBER, WATER, FLY, HUD, RUST, RUST_SHADE, RUST_HOT, PY_BLUE, PY_BLUE_SHADE, PY_YELLOW, PY_YELLOW_SHADE = range(21)
COLORS = {
    BODY: (173, curses.COLOR_YELLOW),  # o amarelo sem bold do console do Pi e laranja escuro
    SHADE: (131, curses.COLOR_RED),
    HOT: (167, curses.COLOR_RED),
    HOT_SHADE: (124, curses.COLOR_YELLOW),
    EYE: (16, curses.COLOR_BLACK),
    THING: (245, curses.COLOR_WHITE),
    DARK: (240, curses.COLOR_BLUE),
    RED: (166, curses.COLOR_RED),
    CREAM: (187, curses.COLOR_WHITE),
    FIRE: (215, curses.COLOR_YELLOW),
    EMBER: (208, curses.COLOR_RED),
    WATER: (117, curses.COLOR_CYAN),
    FLY: (226, curses.COLOR_YELLOW),
    HUD: (250, curses.COLOR_WHITE),
    RUST: (202, curses.COLOR_RED),
    RUST_SHADE: (130, curses.COLOR_YELLOW),
    RUST_HOT: (196, curses.COLOR_MAGENTA),  # no console de 8 cores o Ferris ja e vermelho
    PY_BLUE: (67, curses.COLOR_BLUE),  # azul do logo do Python (#3776AB)
    PY_BLUE_SHADE: (24, curses.COLOR_BLUE),
    PY_YELLOW: (221, curses.COLOR_YELLOW),  # amarelo do logo do Python (#FFD43B)
    PY_YELLOW_SHADE: (178, curses.COLOR_YELLOW),
}
MASCOTS = ("clawd", "ferris", "python")
PAIRS = {}


@lru_cache(maxsize=None)
def color_attr(fg, bg=None):
    """Par de cores criado sob demanda (o console do Pi so tem 64)."""
    if not curses.has_colors():
        return curses.A_BOLD
    col = 0 if curses.COLORS >= 256 else 1
    key = (COLORS[fg][col], -1 if bg is None else COLORS[bg][col])
    if key not in PAIRS:
        PAIRS[key] = len(PAIRS) + 1
        curses.init_pair(PAIRS[key], *key)
    return curses.color_pair(PAIRS[key])


# ---------------------------------------------------------------------------
# Mascote: poses desenhadas em pixels, com a origem no centro dos pes
# ---------------------------------------------------------------------------

def clamp(val, lo, hi):
    return lo if val < lo else (hi if val > hi else val)


def canopy(box, cx, bottom, half, height):
    for i in range(height):
        w = round(half * math.sqrt(1 - ((height - 1 - i) / height) ** 2))
        for g in range(5):
            a, b = round(g * 2 * w / 5), round((g + 1) * 2 * w / 5)
            box(CREAM if g % 2 else RED, cx - w + a, bottom - height + i, b - a, 1)


# Ferris: casco arredondado (coluna inicial, largura) por linha, espinhos no topo e pincas
SHELL = ((-7, 14), (-8, 16), (-9, 18), (-10, 20), (-9, 18), (-9, 18), (-10, 20), (-9, 18), (-9, 18), (-8, 16), (-6, 12))
SPIKES = (-6, -3, 1, 4)
CLAW = ("##..#", "##.##", "#####", ".###.")

# Python: serpente inspirada no logo (azul em cima, amarela embaixo, com fresta diagonal)
PY_HEAD = ((-5, 10), (-7, 14), (-7, 14), (-7, 14), (-7, 14), (-7, 14), (-6, 12))
PY_UPPER_COIL = ((-8, 10), (-9, 10), (-9, 9), (-8, 7), (-7, 5))
PY_LOWER_COIL = ((3, 5), (2, 6), (1, 7), (0, 8), (-1, 8))
PY_BASE = ((-6, 3), (-3, 4), (1, 3), (4, 3))


def draw_claw(put, role, x, y, h, flip):
    """Pinca de 5x4; h maior que 4 estica o braco para continuar encostado no casco."""
    for j in range(h):
        row = CLAW[min(j, 3)]
        for i, ch in enumerate(row[::-1] if flip else row):
            if ch == "#":
                put(role, x + i, y + j, 1, 1, y + 2)


def draw_eye(put, kind, x, y, side, big_eye):
    """side: -1 = olho esquerdo, 1 = direito."""
    if big_eye and kind in ("open", "wide"):  # olho grande com brilho
        tall = kind == "wide"
        put(EYE, x, y - tall, 2, 3 + tall)
        put(CREAM, x + 1, y - tall, 1, 1)
    elif kind == "wide":
        put(EYE, x, y - 1, 2, 3)
    elif kind == "shut":
        put(EYE, x, y + 1, 2, 1)
    elif kind == "sleep":
        put(EYE, x, y + 2, 1, 1)
        put(EYE, x + 2, y + 2, 1, 1)
        put(EYE, x, y + 3, 3, 1)
    elif kind == "happy":
        put(EYE, x - 1, y + 1, 1, 1)
        put(EYE, x, y, 2, 1)
        put(EYE, x + 2, y + 1, 1, 1)
    elif kind == "angry":  # inclinado para o nariz
        put(EYE, x + (side < 0) * -1 + (side > 0) * 2, y - 1, 1, 1)
        put(EYE, x + (side < 0) * -1 + (side > 0) * 1, y, 2, 1)
        put(EYE, x, y + 1, 2, 1)
    else:
        put(EYE, x, y, 2, 2)


@lru_cache(maxsize=1024)
def sprite(sq=0, lean=0, turn=0, up=0, x=0, arm_l=0, arm_r=0, in_l=0, in_r=0, legs=(4, 4, 4, 4),
           feet=(0, 0, 0, 0), eye_l="open", eye_r="open", look_l=(0, 0), look_r=(0, 0), typing=None,
           slump=0, z=0, sweat=None, hot=False, prop=(), jet=None, wings=None, chute=None, fallen=None, puff=0,
           mascot="clawd"):
    """Pose -> {(x, y): papel de cor}.

    sq: agacha; lean: inclina; turn: vira (+ esquerda, - direita); up: tira do chao;
    arm_*: altura dos bracos; in_*: bracos para dentro; legs/feet: comprimento e abertura das pernas.
    """
    px = {}
    ferris, python = mascot == "ferris", mascot == "python"

    def box(role, bx, by, bw, bh):
        for j in range(by, by + bh):
            for i in range(bx, bx + bw):
                px[i, j] = role

    if puff:
        box(THING, -(puff // 2), -(puff // 2), puff, puff)
        return px

    def put(role, bx, by, bw, bh, pivot=None):
        # Inclina linha por linha: a base fica parada e o topo anda. Com pivo, a peca anda inteira.
        for j in range(by, by + bh):
            tilt = clamp((-(j if pivot is None else pivot) - 4) / 12, 0, 1)
            box(role, bx + x + round(lean * tilt), j - up, bw, 1)

    if ferris:
        body, shade = (RUST_HOT, HOT_SHADE) if hot else (RUST, RUST_SHADE)
    elif python:
        body, shade = (HOT, HOT_SHADE) if hot else (PY_BLUE, PY_BLUE_SHADE)
        accent, accent_shade = (FIRE, EMBER) if hot else (PY_YELLOW, PY_YELLOW_SHADE)
    else:
        body, shade = (HOT, HOT_SHADE) if hot else (BODY, SHADE)
    top, side = sq - 16, abs(turn)
    for r in prop:
        box(THING, *r)
    if fallen:
        canopy(box, *fallen)
    if chute:
        half = max(4, round(16 * chute))
        for a, b in ((1 - half, -11), (-half * 0.35, -8), (half * 0.35, 7), (half - 2, 10)):
            for i in range(7):
                box(THING, round(a - lean + (b - a + lean) * i / 6), -25 + i, 1, 1)
        canopy(box, -lean, -25, half, round(4 + 5 * min(1, chute)))
    if jet:
        power, flick = jet
        for jx in (-13, 9):
            put(RED, jx, -18, 4, 1)
            put(THING, jx, -17, 4, 11)
            put(DARK, jx if jx < 0 else jx + 3, -17, 1, 11)
            put(DARK, jx + 1, -6, 2, 1)
            if power:
                put(FIRE, jx + 1, -5, 2, power + flick)
                put(EMBER, jx + 3 * flick, -5, 1, (power + flick + 1) // 2)
                put(EMBER, jx + 2 - flick, power + flick - 5, 1, 2)
    if wings:
        span, tilt, flutter = wings
        for i in range(span):
            wy, wh = -15 - round(i / 5), round(12 - i * 0.4) - (i % 4 == flutter)
            for d, wx in ((-1, -9 - i), (1, 8 + i)):
                dy = round(d * tilt * i / 15)
                box(RED if i == span - 1 or i % 5 > 2 else CREAM, wx, wy + dy, 1, wh)
                box(body, wx, wy + dy, 1, 2)
    if typing is not None:
        if ferris:
            draw_claw(put, shade, -13, top + (7, 5, 6)[typing], 4, False)
        elif python:
            put(shade, -12, top + (8, 6, 7)[typing], 4, 3)
        else:
            put(shade, -12, top + (8, 6, 7)[typing], 4, 4)

    if ferris:
        for bx in SPIKES[2 if slump else 0:]:
            put(body, bx, top, 2, 1)
        for j, (bx, bw) in enumerate(SHELL, top + 1):
            put(body, bx, j, bw, 1)
            if side:
                put(shade, bx + bw - side if turn > 0 else bx, j, side, 1)
    elif python:
        for j, (bx, bw) in enumerate(PY_HEAD, top):
            if slump and j == top:
                continue
            put(body, bx, j, bw, 1)
            if side:
                s = min(side, bw)
                put(shade, bx + bw - s if turn > 0 else bx, j, s, 1)
        put(shade, -6, top + 6, 12, 1)
        for j, (bx, bw) in enumerate(PY_UPPER_COIL, top + 7):
            put(body, bx, j, bw, 1)
            if side:
                s = min(side, bw)
                put(shade, bx + bw - s if turn > 0 else bx, j, s, 1)
        for j, (bx, bw) in enumerate(PY_LOWER_COIL, top + 7):
            put(accent, bx, j, bw, 1)
            if side:
                s = min(side, bw)
                put(accent_shade, bx + bw - s if turn > 0 else bx, j, s, 1)
    else:
        put(body, -8, top + slump, 16, 12 - slump)
        if slump:
            put(body, -1, top, 9, 1)
        if side:
            put(shade, 8 - side if turn > 0 else -8, top, side, 12)
    if python:
        for i, (lx, lw) in enumerate(PY_BASE):
            n = max(1, legs[i] - sq)
            far = (turn > 0 and i == 3) or (turn < 0 and i == 0)
            for j in range(n):
                shift = round(feet[i] * (j + 1) / n)
                w_row = lw - 1 if (j == n - 1 and i in (0, 3)) else lw
                x_row = lx + (1 if (j == n - 1 and i == 0) else 0)
                box(accent_shade if far or j == n - 1 else accent, x + x_row + shift, sq - 4 + j - up, w_row, 1)
    else:
        for i, lx in enumerate((-8, -4, 2, 6)):
            n = max(1, legs[i] - sq)
            far = (turn > 0 and i == 3) or (turn < 0 and i == 0)
            for j in range(n):
                splay = (-2, -1, 1, 2)[i] if ferris else 0
                box(shade if far or ferris else body, x + lx + round((feet[i] + splay) * (j + 1) / n), sq - 4 + j - up, 2, 1)

    if ferris:
        if typing is not None:
            draw_claw(put, body, -12, top + (5, 7, 6)[typing], 4, False)
        else:
            for dx, arm, far, flip in ((in_l, arm_l, turn < 0, False), (in_r, arm_r, turn > 0, True)):
                dx, h = (dx + 2, 11) if arm < -5 else (dx, 4)
                draw_claw(put, shade if far else body, 9 - dx if flip else dx - 14, top + 2 + arm, h, flip)
    elif python:
        if typing is not None:
            put(body, -11, top + (6, 8, 7)[typing], 4, 3)
            tail_role = accent_shade if turn > 0 else accent
            put(tail_role, 7, top + 8, 3, 2)
            put(tail_role, 8, top + 7, 2, 1)
        else:
            for role, ax, arm, sign in (
                (shade if turn < 0 else body, -10 + in_l, arm_l, -1),
                (accent_shade if turn > 0 else accent, 7 - in_r, arm_r, 1),
            ):
                if arm < -5:
                    put(role, ax + sign, top + 6 + arm, 2, 9, top + 7 + arm)
                    put(role, ax - (0 if sign < 0 else 1), top + 7, 3, 2, top + 7)
                else:
                    put(role, ax, top + 7 + arm, 3, 2, top + 7 + arm)
                    put(role, ax + (0 if sign < 0 else 1), top + 6 + arm, 2, 1, top + 7 + arm)
    elif typing is not None:
        put(body, -11, top + (6, 8, 7)[typing], 5, 4)
    else:  # braco erguido fica mais comprido para continuar encostado no corpo
        put(shade if turn < 0 else body, -12 + in_l, top + 4 + arm_l, 4, 6 if arm_l < -5 else 4, top + 6 + arm_l)
        put(shade if turn > 0 else body, 8 - in_r, top + 4 + arm_r, 4, 6 if arm_r < -5 else 4, top + 6 + arm_r)

    def eye_put(role, bx, by, bw, bh):
        put(role, bx, by, bw, bh, top + 2)

    near = 1 if (ferris or python) else 0  # olhos de Ferris e Python: mais juntos
    eye_y = top + (3 if ferris else 2)
    for kind, look, ex, d in ((eye_l, look_l, -6 + near, -1), (eye_r, look_r, 4 - near, 1)):
        draw_eye(eye_put, kind, ex + look[0] - round(turn / 2), eye_y + look[1], d, ferris or python)
    if ferris:
        mx, corner = -round(turn / 2), 9 if eye_l == "angry" else 7  # cantos para baixo: bravo
        for bx, by, bw in ((mx - 2, corner, 1), (mx - 1, 8, 2), (mx + 1, corner, 1)):
            eye_put(EYE, bx, top + by + slump, bw, 1)
    elif python:
        mx = -round(turn / 2)
        if eye_l == "angry":
            for bx, by, bw in ((mx - 2, top + 6, 1), (mx - 1, top + 5, 2), (mx + 1, top + 6, 1)):
                eye_put(EYE, bx, by, bw, 1)
        elif eye_l not in ("sleep", "shut"):
            tongue = CREAM if hot else HOT
            eye_put(tongue, mx - 1, top + 6, 2, 1)
            eye_put(tongue, mx - 2, top + 7, 1, 1)
            eye_put(tongue, mx + 1, top + 7, 1, 1)
    if wings:  # oculos de voo
        put(DARK, -8, top + 3, 16, 1)
        for gx in (-7, 3):
            put(DARK, gx, top + 2, 4, 4)
            put(CREAM, gx + 1, top + 3, 2, 2)
            put(EYE, gx + 2, top + 3, 1, 2)
    for i in range(z):
        for dx, dy, dw in ((0, 0, 4), (2, 1, 2), (1, 2, 2), (0, 3, 2), (0, 4, 4)):
            box(THING, -2 + i * 7 + dx, -23 - i + dy, dw, 1)
    if sweat is not None:
        for d, wx in ((0, -10), (4, 9)):
            box(WATER, wx, -18 + (sweat + d) % 8, 1, 2)
    return px


@lru_cache(maxsize=1024)
def sprite_runs(s, odd, /, **pose):
    """Pose ampliada s vezes em trechos (linha, coluna, texto, attr); cada celula tem 2 pixels empilhados."""
    px = sprite(**pose)
    has_color = curses.has_colors()
    if not has_color:  # sem cor os olhos viram buracos no corpo
        px = {k: None if r in (EYE, DARK) else BODY for k, r in px.items()}
    xs, ys = [k[0] for k in px], [k[1] for k in px]
    runs = []
    for row in range((min(ys) * s + odd) // 2, ((max(ys) + 1) * s + odd + 1) // 2):
        t, b = (2 * row - odd) // s, (2 * row + 1 - odd) // s
        cells = [(px.get((x, t)), px.get((x, b))) for x in range(min(xs), max(xs) + 1)]
        x = min(xs) * s
        for (ct, cb), grp in groupby(cells):
            n = len(list(grp)) * s
            if ct is not None and (cb is None or ct != cb):
                runs.append((row, x, "▀" * n, color_attr(ct, cb)))
            elif ct is not None:
                runs.append((row, x, "█" * n, color_attr(ct)))
            elif cb is not None:
                runs.append((row, x, "▄" * n, color_attr(cb)))
            x += n
    return runs


# ---------------------------------------------------------------------------
# Animacoes: listas com uma pose por quadro
# ---------------------------------------------------------------------------

def hold(n, **pose):
    return [pose] * n


def mirror(p):
    out = {k: v for k, v in p.items() if k in ("sq", "up")}
    out.update({k: -p[k] for k in ("x", "lean", "turn") if k in p})
    for a, b in (("arm_l", "arm_r"), ("in_l", "in_r")):
        out.update({new: p[old] for new, old in ((a, b), (b, a)) if old in p})
    if "feet" in p:
        out["feet"] = tuple(-v for v in reversed(p["feet"]))
    return out


LAPTOP = ((-15, -1, 6, 1), (-16, -2, 2, 1), (-17, -3, 2, 1), (-18, -4, 2, 1), (-19, -5, 2, 1), (-19, -6, 1, 1))


def typing_pose(k):
    return dict(sq=1, x=-1, turn=4, typing=k, feet=(1, 1, 1, 1), prop=LAPTOP)


WINK_A = hold(1, sq=1, arm_l=3, arm_r=-2, in_l=1, eye_r="shut")
WINK_B = hold(1, sq=1, arm_l=4, arm_r=-2, in_l=1, eye_r="shut")
WORK = (
    hold(4) + WINK_A + WINK_B + WINK_A + WINK_B * 2
    + hold(1, arm_l=-2, prop=((-13, -19, 2, 1), (-15, -18, 4, 1), (-17, -17, 5, 1), (-17, -16, 3, 1)))
    + hold(2, arm_l=-5, arm_r=1, prop=((-15, -23, 1, 5), (-15, -18, 6, 1)))
    + hold(1, arm_l=3, arm_r=1, prop=((-18, -13, 3, 1), (-19, -12, 5, 2), (-18, -10, 5, 1), (-16, -9, 5, 2)))
    + hold(2, arm_l=5, arm_r=1, prop=LAPTOP)
    + hold(1, arm_r=-1, prop=LAPTOP)
    + hold(2, up=4, turn=2, arm_l=-7, arm_r=-7, prop=LAPTOP)
    + [typing_pose(k % 3) for k in range(36)] + [typing_pose(2)] * 5 + [typing_pose(k % 2) for k in range(18)]
    + hold(2, turn=2, arm_l=4, arm_r=1, prop=((-13, -11, 3, 1), (-15, -10, 4, 1), (-16, -9, 4, 2), (-16, -7, 6, 1)))
    + hold(3, sq=1, arm_l=3, arm_r=-2, in_l=1) + WINK_A * 2
    + hold(6, sq=1, eye_l="happy", eye_r="happy") + hold(2)
)

RUN = (hold(2, x=1, turn=-2, arm_l=1, arm_r=-1, feet=(-3, -2, 0, 1))
       + hold(2, x=1, sq=1, turn=-2, feet=(-1, -2, 1, 2))) * 3
SPREAD = (-1, -1, 1, 1)
WAVE = hold(1, lean=1, arm_l=3, arm_r=-3, feet=SPREAD) + (
    hold(2, sq=1, lean=2, arm_l=4, arm_r=-8, in_l=1, in_r=2, feet=SPREAD)
    + hold(2, sq=1, lean=3, arm_l=5, arm_r=-8, in_l=1, in_r=1, feet=SPREAD)) * 3
DANCE = (
    hold(2, lean=1, eye_l="wide", eye_r="wide")
    + RUN + hold(2) + [mirror(p) for p in RUN] + hold(2) + WAVE + hold(2) + [mirror(p) for p in WAVE]
    + hold(1, lean=1, legs=(4, 4, 3, 3), up=1) + hold(1, lean=-1, legs=(3, 3, 4, 4), up=1)
    + hold(7, eye_l="happy", eye_r="happy")
)


def nap(n, sq, z):
    return hold(n, sq=sq, z=z, slump=1, eye_l="sleep", eye_r="sleep")


DOZE = hold(4) + hold(3, eye_l="shut", eye_r="shut") + hold(3, sq=1, slump=1, eye_l="shut", eye_r="shut") + nap(4, 2, 0)
SLEEP = (nap(5, 2, 1) + nap(5, 2, 2) + nap(6, 1, 3) + nap(3, 1, 1) + nap(3, 2, 1)
         + nap(5, 2, 2) + nap(3, 2, 3) + nap(5, 1, 3) + nap(3, 1, 0))

ANIMS = {"work": WORK, "dance": DANCE}
FLIGHTS = ("hop", "chute", "jet", "wing")
# O que ele resolve fazer sozinho em cada humor
ACTS = {
    "happy": ("dance", "hop") + FLIGHTS,
    "neutral": ("work", "work", "hop", "chute"),
    "curious": ("work", "jet", "wing"),
}


def mood_pose(mood, elapsed, now, curious_side):
    """Pose parada de cada humor (elapsed = segundos desde que o humor comecou)."""
    tick, clock = int(elapsed * FPS_ANIM), int(now * FPS_ANIM)
    if mood == "sleepy":
        return dict(DOZE[tick] if tick < len(DOZE) else SLEEP[(tick - len(DOZE)) % len(SLEEP)])
    if mood == "stressed":
        return dict(typing_pose(clock % 2), sweat=clock // 2 % 8)
    if mood == "angry":
        stomp = (4, 3, 4, 3) if clock // 3 % 2 else (3, 4, 3, 4)
        return dict(legs=stomp, arm_l=1, arm_r=1, eye_l="angry", eye_r="angry", hot=True)
    if mood == "surprised":
        return dict(up=(1, 2, 3, 2, 1)[tick] if tick < 5 else 0, arm_l=-8, arm_r=-8, eye_l="wide", eye_r="wide")
    if mood == "curious":
        pose = dict(lean=2, arm_l=2, arm_r=-2)
        return mirror(pose) if curious_side else pose
    return dict(sq=1 if math.sin(now * 1.25) > 0.75 else 0)  # respiracao sutil


# ---------------------------------------------------------------------------
# Voos: sai pulando e volta para casa com o equipamento escolhido
# ---------------------------------------------------------------------------

class Flight:
    """Posicao em pixels do mascote; home_x/home_y e onde os pes pousam."""

    def __init__(self, gear, home_x, home_y):
        self.gear = gear
        self.x, self.y = home_x, home_y
        self.vx = self.vy = self.lean = self.lean_v = 0.0
        self.t = self.pt = self.smoke = 0.0  # tempo total, da fase e da ultima fumaca
        self.power = 0
        self.opened = None
        self.settling = False
        self.puffs = []  # [x, y, vx, vy, idade, duracao]
        self.phase = "air" if gear == "hop" else "launch"

    def _enter(self, phase):
        self.phase, self.pt = phase, 0.0

    def _land(self, hx, hy):
        self.missed = abs(self.x - hx)
        self.x, self.y, self.lean = hx, hy, 0.0
        self._enter("land")
        self.puffs += [[hx + d * 9, hy - 1, d * 25 * n, -6 * n, 0.0, 0.3 + 0.1 * n] for d in (-1, 1) for n in (1, 2)]

    @property
    def done(self):
        return self.phase == "land" and self.pt > 1.0

    def update(self, dt, w, hx, hy):
        steps = max(1, math.ceil(dt * 90))
        for _ in range(steps):
            self._step(dt / steps, w, hx, hy)

    def _step(self, dt, w, hx, hy):
        self.t += dt
        self.pt += dt
        old_x = self.x
        if self.phase == "launch":
            self.y -= 130 * dt
            if self.y < -4:
                d = random.choice((-1, 1))
                self.x = hx + d * w * 0.25 if self.gear == "chute" else (-14 if d < 0 else w + 14)
                self.y = {"chute": -4, "jet": max(18, hy * 0.45), "wing": max(14, hy * 0.2)}[self.gear]
                self.start = (self.x, self.y, d)
                self._enter("air")
        elif self.phase == "air":
            getattr(self, "_" + self.gear)(dt, hx, hy)
        if self.gear != "jet" and self.phase == "air":
            self.vx = (self.x - old_x) / dt
        if self.phase != "land":
            goal = clamp(-self.vx * 0.05, -4, 4) + (math.sin(self.t * 3.4) * 2 if self.opened else 0)
            self.lean_v += ((goal - self.lean) * 130 - self.lean_v * 9) * dt
            self.lean += self.lean_v * dt
        for p in self.puffs:
            p[4] += dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= math.exp(-6 * dt)
            p[3] *= math.exp(-6 * dt)
        self.puffs = [p for p in self.puffs if p[4] < p[5]]

    def _hop(self, dt, hx, hy):
        k = min(1.0, self.pt / 0.6)
        self.x, self.y = hx, hy - 40 * k * (1 - k)
        if k == 1:
            self._land(hx, hy)

    def _chute(self, dt, hx, hy):
        if self.opened is None:
            self.vy += 220 * dt
            if self.pt > 0.2:
                self.opened = self.t
                self.start = (self.x, max(1.0, hy - self.y), 0)
        else:
            self.vy += (clamp(hy / 4, 9, 20) - self.vy) * (1 - math.exp(-6 * dt))
            # O x depende so da altura que falta: chega em casa junto com os pes no chao.
            u = clamp((hy - self.y) / self.start[1], 0, 1)
            self.x = hx + (self.start[0] - hx) * u * u * (3 - 2 * u)
        self.y += self.vy * dt
        if self.y >= hy:
            self._land(hx, hy)

    def _wing(self, dt, hx, hy):
        # Curva de Hermite: entra de lado e chega planando.
        sx, sy, d = self.start
        dur = clamp(math.hypot(hx - sx, hy - sy) / 45, 1.3, 3.0)
        k = min(1.0, self.pt / dur)
        a, b, c = 2 * k**3 - 3 * k * k + 1, k**3 - 2 * k * k + k, k**3 - k * k
        self.x = a * sx - b * d * 60 * dur + (1 - a) * hx - c * d * 25 * dur
        self.y = min(hy, a * sy + (1 - a) * hy + c * 0.6 * (hy - sy))
        if k == 1:
            self._land(hx, hy)

    def _jet(self, dt, hx, hy):
        # Mola amortecida: primeiro paira acima do pouso, depois desce.
        kp, kd = (44, 11) if self.settling else (20, 7.2)
        ty = hy + 2 if self.settling else hy - 9
        ax, ay = kp * (hx - self.x) - kd * self.vx, kp * (ty - self.y) - kd * self.vy
        a = min(1, 420 / max(1, math.hypot(ax, ay)))
        self.vx += ax * a * dt
        self.vy += ay * a * dt
        far = math.hypot(hx - self.x, ty - self.y)
        v = min(1, (8 + 7 * math.sqrt(far)) / max(1, math.hypot(self.vx, self.vy)))
        self.vx *= v
        self.vy *= v
        self.x += self.vx * dt
        self.y += self.vy * dt
        speed = math.hypot(self.vx, self.vy)
        self.power = 2 if self.settling else round(clamp(3.5 + speed / 17, 3, 7))
        if self.t - self.smoke > 0.04:
            self.smoke = self.t
            self.puffs += [[self.x + d * 11, self.y + 3, d * 5, 35, 0.0, 0.3] for d in (-1, 1)]
        if self.settling and self.y >= hy:
            self._land(hx, hy)
        elif not self.settling and far < 2 and speed < 20:
            self.settling = True

    def pose(self):
        t, n = int(self.t * FPS_ANIM), int(self.pt * FPS_ANIM)
        lean, flick = round(self.lean), t % 2
        look = (int(clamp(round(self.vx / 45), -1, 1)), 0)
        happy = dict(eye_l="happy", eye_r="happy")
        if self.phase == "land":
            pose = {}
            if n < 2:
                pose = dict(sq=3 - n, eye_l="shut", eye_r="shut", arm_l=1, arm_r=1, feet=(-1, 0, 0, 1))
                if self.gear == "jet":
                    pose["jet"] = (0, 0)
            elif n < 9:
                pose = dict(up=(2, 3, 2)[n - 2] if n < 5 else 0, arm_l=-8, arm_r=-8, **happy)
            if self.gear == "chute" and n < 7:
                pose["fallen"] = (-5 * max(0, n - 2), (-22, -18, -15, -11, -7, -3, 0)[n], 16, (9, 8, 8, 7, 6, 4, 3)[n])
            return pose
        if self.phase == "launch":
            return dict(legs=(3, 4, 4, 3), arm_l=-8, arm_r=-8, **happy)
        if self.gear == "jet":
            return dict(lean=lean, look_l=look, look_r=look, legs=(3, 3, 3, 3), jet=(self.power, flick))
        if self.opened is not None:
            i = int((self.t - self.opened) * FPS_ANIM)
            return dict(lean=lean, legs=(4, 3, 4, 3) if t % 8 < 4 else (3, 4, 3, 4), arm_l=-8, arm_r=-8,
                        chute=(0.25, 0.55, 1.08)[i] if i < 3 else 1, **happy)
        if self.gear == "wing":
            return dict(lean=lean, legs=(3, 3, 3, 3), feet=(-2, -1, 1, 2), arm_l=-3, arm_r=-3,
                        wings=(min(15, 5 + 5 * n), round(clamp(self.vx / 20, -3, 3)), flick))
        arm = -8 if flick else -6
        return dict(legs=(3, 4, 4, 3), arm_l=arm, arm_r=arm)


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
# Desenho no curses
# ---------------------------------------------------------------------------

def put(win, y, x, text, attr=0):
    """Escreve recortando nas bordas (o mascote entra e sai voando da tela)."""
    h, w = win.getmaxyx()
    text = text[max(0, -x):max(0, w - x)]
    if not 0 <= y < h or not text:
        return
    try:
        win.addstr(y, max(0, x), text, attr)
    except curses.error:
        pass  # o curses reclama ao escrever a ultima celula, mas escreve


def draw_sprite(win, x, y, s, /, **pose):
    """x, y em pixels do mascote; na tela, y anda de meia em meia celula."""
    col, row = round(x * s), round(y * s)
    for ry, rx, text, attr in sprite_runs(s, row % 2, **pose):
        put(win, row // 2 + ry, col + rx, text, attr)


def draw_firefly(win, ff, now):
    if not ff.active:
        return
    for idx, (tx, ty) in enumerate(ff.trail[:-1]):
        put(win, ty, tx, "." if idx == 0 else ",", color_attr(FLY) | curses.A_DIM)
    pulse = math.sin(now * 10.0 + ff.phase)
    ch = "*" if pulse > 0.2 else ("+" if pulse > -0.4 else "o")
    put(win, round(ff.y), round(ff.x), ch, color_attr(FLY) | curses.A_BOLD)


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

ACT_KEYS = {"t": "work", "d": "dance", "j": "hop", "p": "chute", "k": "jet", "g": "wing"}


def main(stdscr, args):
    try:
        curses.curs_set(0)
    except curses.error:
        pass  # alguns terminais nao suportam esconder o cursor
    stdscr.nodelay(True)
    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()

    sysmon = SysMonitor(enabled=not args.no_sys, interval=2.0)
    now = time.monotonic()
    firefly = Firefly(now)
    flight = None
    anim, anim_start = None, now  # lista de poses em andamento
    want = None  # proxima acao pedida (tecla, sorteio ou acordar)

    look = [[0.0, 0.0], [0.0, 0.0]]  # olho esquerdo, direito
    target = [[0.0, 0.0], [0.0, 0.0]]

    mood = args.mood or "happy"
    locked_mood = args.mood is not None
    curious_side = 0
    show_hud = args.hud
    mascot_idx = random.randrange(len(MASCOTS)) if args.mascot == "random" else MASCOTS.index(args.mascot)

    next_move = 0.0
    next_blink = now + random.uniform(2.0, 5.0)
    blink_until = wink_until = 0.0
    next_mood = now + random.uniform(7.0, 14.0)
    next_act = now + 2.0
    mood_start = now
    prev_mood = None
    was_asleep = False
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
            key = chr(ch).lower() if 0 <= ch < 128 else ""
            if key in ("q", "\x1b"):
                return
            if key == " ":
                blink_until = now + 0.15
            elif key == "w":
                wink_until = now + 0.48
            elif key == "f":
                h0, w0 = stdscr.getmaxyx()
                firefly.spawn(now, w0, h0)
            elif key == "h":
                show_hud = not show_hud
            elif key == "m":
                mascot_idx = (mascot_idx + 1) % len(MASCOTS)
            elif key in ACT_KEYS:
                want = ACT_KEYS[key]
                flight = anim = None
            elif key and key in "1234567":
                mood = ALL_MOODS[int(key) - 1]
                curious_side = random.choice((0, 1))
                next_mood = now + random.uniform(10.0, 18.0)
                locked_mood = False
                flight = anim = None

        # Atualiza metricas do sistema (a cada ~2s)
        sysmon.update(now)

        # Tela em pixels do mascote; a escala deixa espaco acima dele para voar
        h, w = stdscr.getmaxyx()
        avail_h = h - (1 if show_hud else 0)
        s = max(1, min(w // 40, avail_h * 2 // 30))
        home_x, home_y = w / 2 / s, avail_h * 2 / s
        nose_x, nose_y = w * 0.5, avail_h - 6.5 * s

        firefly.update(now, dt, w, avail_h, nose_x, nose_y)

        # Atualiza humor (respeitando estresse/superaquecimento do sistema)
        busy = flight is not None or anim is not None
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
            if now >= next_mood and not busy:
                mood = pick_mood(sysmon)
                curious_side = random.choice((0, 1))
                next_mood = now + (random.uniform(20.0, 40.0) if mood == "sleepy" else random.uniform(7.0, 15.0))
            effective_mood = mood

        # Reacao se o vaga-lume ficar rondando perto demais do nariz
        nose_limit = 1.2 if was_asleep else 2.4
        if not night and not busy and firefly.active and not firefly.leaving and firefly.near_nose_time > nose_limit:
            firefly.shoo(w, avail_h)
            if not locked_mood:
                startled_until = now + 1.6
                if mood == "sleepy":
                    mood = "neutral"
                    next_mood = now + random.uniform(6.0, 12.0)
                if effective_mood not in ("angry", "stressed"):
                    effective_mood = "surprised"

        if effective_mood != prev_mood or (busy and effective_mood == "sleepy"):
            mood_start = now
        prev_mood = effective_mood
        elapsed = now - mood_start
        asleep = effective_mood == "sleepy" and not busy and elapsed * FPS_ANIM >= len(DOZE)

        # Escolhe o que fazer: acorda dancando e, nos humores calmos, inventa algo de vez em quando
        calm = effective_mood in ACTS
        if was_asleep and calm:
            want = want or "dance"
        was_asleep = asleep or (was_asleep and not calm)
        if busy or not calm:
            next_act = max(next_act, now + random.uniform(4.0, 9.0))
        elif now >= next_act:
            want = want or random.choice(ACTS[effective_mood])
        if want and not busy:
            if want in FLIGHTS:
                flight = Flight(want, home_x, home_y)
            else:
                anim, anim_start = ANIMS[want], now
            want = None

        # Direcao do olhar: segue o vaga-lume ou passeia
        if firefly.active:
            for i, ex in enumerate((-5, 5)):
                target[i] = [clamp((firefly.x - nose_x - ex * s) / (8.0 * s), -1.0, 1.0),
                             clamp((firefly.y - nose_y) / (5.0 * s), -1.0, 1.0)]
        elif now >= next_move:
            ang, r = random.uniform(0, 2 * math.pi), random.choice((0.0, 0.0, 0.9, 1.0))
            if effective_mood == "curious":  # olha mais de canto
                ang, r = random.choice((0.0, math.pi)), 1.0
            target = [[math.cos(ang) * r, math.sin(ang) * r] for _ in range(2)]
            next_move = now + random.uniform(0.9, 3.0)
        factor = 1.0 - (1.0 - 0.25) ** (dt * 30.0)
        for cur, goal in zip(look, target):
            cur[0] += (goal[0] - cur[0]) * factor
            cur[1] += (goal[1] - cur[1]) * factor

        # Piscadas (as vezes duplas) e piscadelas
        if now >= next_blink:
            if effective_mood == "happy" and random.random() < 0.22:
                wink_until = now + 0.48
            else:
                blink_until = now + 0.15
            next_blink = now + (0.36 if random.random() < 0.14 else random.uniform(2.2, 6.0))

        # Pose do quadro atual
        x, y, puffs = home_x, home_y, ()
        if flight:
            flight.update(dt, w / s, home_x, home_y)
            pose, puffs = flight.pose(), flight.puffs
            x, y = flight.x, flight.y
            if flight.done:
                flight = None
        else:
            frame = int((now - anim_start) * FPS_ANIM)
            if anim and frame >= len(anim):
                anim = None
            pose = dict(anim[frame]) if anim else mood_pose(effective_mood, elapsed, now, curious_side)
            if not anim and effective_mood in ("angry", "stressed") and random.random() < 0.35:
                x += random.choice((-1, 1)) / s  # tremor sutil
            if "eye_l" not in pose and "eye_r" not in pose and not pose.get("turn"):
                pose["look_l"], pose["look_r"] = (tuple((v > 0.4) - (v < -0.4) for v in lk) for lk in look)
                if now < blink_until:
                    pose["eye_l"] = pose["eye_r"] = "shut"
                elif now < wink_until:
                    pose["eye_r"] = "shut"

        # Renderizacao
        stdscr.erase()
        for p in puffs:
            draw_sprite(stdscr, p[0], p[1], s, puff=3 - int(p[4] / p[5] * 3))
        draw_sprite(stdscr, x, y, s, mascot=MASCOTS[mascot_idx], **pose)
        draw_firefly(stdscr, firefly, now)

        if show_hud and h >= 2:
            parts = [f"humor:{effective_mood}"]
            if sysmon.enabled:
                parts.append(f"CPU:{sysmon.cpu:4.0f}%")
                parts.append(f"RAM:{sysmon.ram:2.0f}%")
                if sysmon.temp is not None:
                    parts.append(f"{sysmon.temp:.1f}C")
            if args.interactive:
                parts.append("[1-7 humor | t trabalhar | d dancar | j pular | p paraquedas | k jetpack | g wingsuit"
                             " | f mosca | w wink | m mascote | q sair]")
            put(stdscr, h - 1, 0, " " * w)
            put(stdscr, h - 1, 0, "  ".join(parts)[: max(0, w - 1)], color_attr(HUD) | curses.A_DIM)

        stdscr.refresh()

        spent = time.monotonic() - now
        sleep_time = (0.2 if night and not (flight or anim or want) else frame_dt) - spent  # 5 fps de madrugada
        if sleep_time > 0.002:
            time.sleep(sleep_time)


def self_test():
    """Toda pose desenha algo e todo voo pousa em casa, em telas de varios tamanhos."""
    poses = WORK + DANCE + DOZE + SLEEP + [mood_pose(m, t / 12, t / 12, t % 2) for m in ALL_MOODS for t in range(60)]
    assert all(len(sprite(mascot=m, **p)) > 150 for p in poses for m in MASCOTS)
    for w, h in ((40, 30), (80, 48), (60, 33), (300, 40), (45, 120)):
        for gear in FLIGHTS * 10:
            f = Flight(gear, w / 2, h)
            for _ in range(24 * 15):
                f.update(1 / 24, w, w / 2, h)
                assert all(sprite(mascot=m, **f.pose()) for m in MASCOTS)
                if f.done:
                    break
            assert f.done and f.missed < 3, (gear, w, h, f.phase, f.x, f.y)
    print("ok")


def parse_args():
    parser = argparse.ArgumentParser(description="Descanso de tela: Clawd, Ferris ou serpente do Python em pixel art no terminal.")
    parser.add_argument("--mascot", choices=MASCOTS + ("random",), default="random",
                        help="Personagem: random (padrao, aleatorio), clawd (Claude), ferris (Rust) ou python (Python).")
    parser.add_argument("--no-sys", action="store_true", help="Desativa leitura de CPU, RAM e temperatura.")
    parser.add_argument("--hud", action="store_true", help="Exibe barra discreta de status no rodape.")
    parser.add_argument("-i", "--interactive", action="store_true",
                        help="Modo interativo com atalhos de teclado (sair com q ou Esc).")
    parser.add_argument("--fps", type=int, default=24,
                        help="Quadros por segundo (padrao: 24, ideal para Raspberry Pi).")
    parser.add_argument("--mood", choices=ALL_MOODS, default=None,
                        help="Fixa um humor especifico (ex: sleepy, curious, angry, stressed).")
    parser.add_argument("--self-test", action="store_true", help="Confere poses e voos sem abrir a tela.")
    return parser.parse_args()


if __name__ == "__main__":
    cli_args = parse_args()
    if cli_args.self_test:
        self_test()
        sys.exit()
    # systemd para o servico com SIGTERM: vira SystemExit para o curses.wrapper restaurar o TTY
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        curses.wrapper(main, cli_args)
    except KeyboardInterrupt:
        pass
