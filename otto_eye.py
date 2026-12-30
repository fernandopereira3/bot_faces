#!/usr/bin/env python3
"""Descanso de tela: porta de olhos.cpp (OLED 128x64) para o terminal.

Olhos e boca são caixas arredondadas que mudam de emoção, olham ao redor
(saccade) e piscam. Pressione qualquer tecla para sair.
Se houver Pillow e a pasta otto_gifs/ ao lado, toca as animações do Otto no lugar.
"""
import curses
import math
import os
import random
import time

try:
    from PIL import Image, ImageSequence  # no Pi: sudo apt install python3-pil
except ImportError:
    Image = None

# Animações do Otto (github.com/txp666/otto-emoji-gif-component, MIT)
GIF_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "otto_gifs")
GIFS = sorted(f for f in os.listdir(GIF_DIR) if f.endswith(".gif")) if Image and os.path.isdir(GIF_DIR) else []
gif_cache = {}

W, H = 128, 64
EASING = 0.25
ROUNDNESS = 0.45
FRAME = 1 / 30
EYE_CY, MOUTH_CY = 26, 55

blinking = False
last = []  # linhas já desenhadas, para redesenhar só o que mudou


class Shape:
    def __init__(self, blinks=True):
        self.x = self.y = self.w = self.h = 0.0
        self.tx = self.ty = self.tw = self.th = 0.0
        self.ox = self.oy = 0.0
        self.blinks = blinks

    def target(self, x, y, w, h):
        self.tx, self.ty, self.tw, self.th = x, y, w, h

    def snap(self):
        self.x, self.y, self.w, self.h = self.tx + self.ox, self.ty + self.oy, self.tw, self.th

    def update(self):
        eh = 2 if self.blinks and blinking else self.th
        self.x += (self.tx + self.ox - self.x) * EASING
        self.y += (self.ty + self.oy - self.y) * EASING
        self.w += (self.tw - self.w) * EASING
        self.h += (eh - self.h) * EASING

    def draw(self, buf, k, offx, offy):
        ww, hh = max(2, round(self.w)), max(2, round(self.h))
        left = min(max(round(self.x - self.w / 2), 0), W - ww)
        top = min(max(round(self.y - self.h / 2), 0), H - hh)
        side = min(ww, hh)
        r = max(0, min(int(side * ROUNDNESS), side // 2 - 1))
        rows, cols = len(buf), len(buf[0])
        for sy in range(max(0, int(offy + top * k)), min(rows, int(offy + (top + hh) * k) + 1)):
            ly = (sy + 0.5 - offy) / k - top
            if not 0 <= ly <= hh:
                continue
            dy = max(r - ly, ly - (hh - r), 0)
            inset = r - math.sqrt(max(0, r * r - dy * dy))  # recuo da borda nesta linha
            a = max(0, math.ceil(offx + (left + inset) * k - 0.5))
            b = min(cols - 1, math.floor(offx + (left + ww - inset) * k - 0.5))
            if b >= a:
                buf[sy][a:b + 1] = [True] * (b - a + 1)


left_eye, right_eye, mouth = Shape(), Shape(), Shape(blinks=False)

# (olho esq, olho dir deslocados em x, dy, w, h do olho; boca dy, w, h)
# NEUTRAL, HAPPY, SAD, SURPRISED, SLEEPY, ANGRY
EMOTIONS = [
    ((0, 0, 24, 40), (0, 16, 4)),
    ((0, -6, 28, 20), (0, 30, 9)),
    ((4, 8, 20, 24), (1, 12, 4)),
    ((0, -6, 20, 44), (1, 10, 11)),
    ((0, 12, 24, 8), (1, 8, 3)),
    ((8, 4, 22, 22), (0, 22, 3)),
]


def set_emotion(i):
    (dx, dy, ew, eh), (my, mw, mh) = EMOTIONS[i]
    left_eye.target(W / 2 - 24 + dx, EYE_CY + dy, ew, eh)
    right_eye.target(W / 2 + 24 - dx, EYE_CY + dy, ew, eh)
    mouth.target(W / 2, MOUTH_CY + my, mw, mh)
    for s in (left_eye, right_eye, mouth):
        s.ox = s.oy = 0


def saccade():
    ox, oy = random.randint(-12, 12), random.randint(-8, 8)
    left_eye.ox = right_eye.ox = ox
    left_eye.oy = right_eye.oy = oy
    mouth.ox, mouth.oy = ox * 0.5, 0


def render(win):
    global blinking
    rows, cols = win.getmaxyx()
    # pixel virtual -> meia-célula (▀▄█): 1 coluna x 2 meias-linhas
    k = min(cols / W, rows * 2 / H)
    offx, offy = (cols - W * k) / 2, (rows * 2 - H * k) / 2
    buf = [[False] * cols for _ in range(rows * 2)]
    for s in (left_eye, right_eye, mouth):
        s.draw(buf, k, offx, offy)
    draw_lines(win, ["".join(" ▀▄█"[a + 2 * b] for a, b in zip(buf[2 * y], buf[2 * y + 1]))
                     for y in range(rows)])


def gif_frames(name, cols, rows):
    """Quadros do GIF como linhas ▀▄█ para este terminal; convertido uma vez e guardado."""
    if gif_cache.get("size") != (cols, rows):
        gif_cache.clear()  # terminal mudou de tamanho: reconverte tudo
        gif_cache["size"] = (cols, rows)
    if name not in gif_cache:
        side = min(cols, rows * 2)  # GIF é quadrado; meia-célula ~ pixel quadrado
        pad, top = " " * ((cols - side) // 2), (rows - (side + 1) // 2) // 2
        frames = []
        with Image.open(os.path.join(GIF_DIR, name)) as im:
            for fr in ImageSequence.Iterator(im):
                px = fr.convert("L").resize((side, side), Image.BOX).tobytes() + bytes(side)
                lines = [""] * top + [
                    pad + "".join(" ▀▄█"[(a > 127) + 2 * (b > 127)]
                                  for a, b in zip(px[y * side:(y + 1) * side], px[(y + 1) * side:(y + 2) * side]))
                    for y in range(0, side, 2)]
                lines = [ln.ljust(cols) for ln in (lines + [""] * rows)[:rows]]
                frames.append((lines, fr.info.get("duration", 80) / 1000))
        gif_cache[name] = frames
    return gif_cache[name]


def draw_lines(win, lines):
    rows = win.getmaxyx()[0]
    if len(last) != rows:
        last[:] = [None] * rows
        win.erase()
    changed = False
    for y in range(rows):
        line = lines[y]
        if line == last[y]:
            continue  # só reescreve linhas que mudaram
        last[y] = line
        changed = True
        try:
            win.addstr(y, 0, line, curses.A_BOLD)
        except curses.error:
            pass  # escrever na última célula levanta erro
    if changed:
        win.refresh()


def main(stdscr):
    global blinking
    curses.curs_set(0)
    stdscr.nodelay(True)
    if GIFS:
        play_gifs(stdscr)
        return
    mouth.blinks = False
    set_emotion(0)
    for s in (left_eye, right_eye, mouth):
        s.snap()

    now = time.time()
    last_blink, blink_int = now, 3.0
    last_act, act_int = now, 2.0
    while stdscr.getch() == -1:
        now = time.time()
        if not blinking and now - last_blink > blink_int:
            blinking, last_blink, blink_int = True, now, random.uniform(2, 6)
        elif blinking and now - last_blink > 0.15:
            blinking, last_blink = False, now

        if now - last_act > act_int:
            last_act, act_int = now, random.uniform(1.5, 4)
            if random.randrange(100) < 40:
                saccade()
            else:
                set_emotion(random.randrange(len(EMOTIONS)))

        for s in (left_eye, right_eye, mouth):
            s.update()
        render(stdscr)
        time.sleep(max(0, FRAME - (time.time() - now)))  # desconta o tempo gasto no quadro


def play_gifs(stdscr):
    """Sorteia uma emoção, toca o GIF 1-3 vezes e troca; neutral aparece mais."""
    weights = [6 if g == "neutral.gif" else 1 for g in GIFS]
    while True:
        name = random.choices(GIFS, weights)[0]
        for _ in range(random.randint(1, 3)):
            rows, cols = stdscr.getmaxyx()
            for lines, dur in gif_frames(name, cols, rows):
                start = time.time()
                if stdscr.getch() != -1:
                    return
                if stdscr.getmaxyx() != (rows, cols):
                    break  # redimensionou: reconverte no próximo laço
                draw_lines(stdscr, lines)
                time.sleep(max(0, dur - (time.time() - start)))


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
