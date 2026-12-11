#!/usr/bin/env python3
"""The fridge at 3 a.m.: the leftovers throw a disco party.

Pure standard library. Draws one 1024x1024 PNG programmatically:
a dark kitchen, a wall clock stuck on three, and a wide-open fridge
whose food is dancing under a disco ball while the milk keeps watch
and the cat pretends it saw nothing.
"""

import math
import os
import struct
import zlib

W = H = 1024
S = 2  # oversampling factor, downsampled for smooth edges
CW, CH = W * S, H * S


def hx(text):
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


# palette
INK = hx("141b33")
NIGHT_TOP = hx("0a0f26")
NIGHT_BOT = hx("1b2a52")
FLOOR = hx("101a38")
MOON = hx("f4ecd2")
FRIDGE_OUT = hx("c9d8e6")
FRIDGE_EDGE = hx("7e97ad")
GLOW_TOP = hx("fff7d6")
GLOW_BOT = hx("ffd98a")
SHELF = hx("eef6fb")
SHELF_SH = hx("d9b96f")
DOOR_IN = hx("ffeec0")
WHITE = hx("ffffff")
CREAM = hx("fffaf0")
MILK_BLUE = hx("3f8fe0")
CHEESE = hx("ffb52e")
CHEESE_DK = hx("e08a00")
PIZZA = hx("ffc93c")
CRUST = hx("d98a3d")
PEPPERONI = hx("c93b3b")
CAKE = hx("ff8fb5")
CAKE_DK = hx("e85d8f")
FROST = hx("fff1f6")
CARROT = hx("ff7a26")
LEAF = hx("3fae5a")
KETCHUP = hx("d92b2b")
PURPLE = hx("5b3ea8")
TEAL = hx("19b8a6")
PINK = hx("ff5d8f")
GOLD = hx("ffd23c")
CAT = hx("0d1120")


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def set(self, x, y, color):
        if 0 <= x < CW and 0 <= y < CH:
            i = (y * CW + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        if 0 <= x < CW and 0 <= y < CH:
            i = (y * CW + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - alpha) + color[k] * alpha)

    def vgrad(self, x0, y0, x1, y1, top, bot):
        x0, y0, x1, y1 = [int(v * S) for v in (x0, y0, x1, y1)]
        span = max(1, y1 - y0)
        for y in range(max(0, y0), min(CH, y1)):
            t = (y - y0) / span
            color = bytes(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
            start = (y * CW + max(0, x0)) * 3
            end = (y * CW + min(CW, x1)) * 3
            self.px[start:end] = color * ((end - start) // 3)

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        x0, y0, x1, y1 = [int(round(v * S)) for v in (x0, y0, x1, y1)]
        if alpha >= 1.0:
            row = bytes(color) * max(0, min(CW, x1) - max(0, x0))
            for y in range(max(0, y0), min(CH, y1)):
                start = (y * CW + max(0, x0)) * 3
                self.px[start:start + len(row)] = row
        else:
            for y in range(max(0, y0), min(CH, y1)):
                for x in range(max(0, x0), min(CW, x1)):
                    self.blend(x, y, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            if alpha >= 1.0:
                xa, xb = max(0, int(cx - half)), min(CW, int(cx + half))
                start = (y * CW + xa) * 3
                self.px[start:start + (xb - xa) * 3] = bytes(color) * (xb - xa)
            else:
                for x in range(int(cx - half), int(cx + half) + 1):
                    self.blend(x, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=1.0):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(CH, int(max(ys)) + 1)):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if y0 == y1:
                    continue
                if min(y0, y1) <= y < max(y0, y1):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                xa, xb = max(0, int(nodes[i])), min(CW, int(nodes[i + 1]))
                if alpha >= 1.0:
                    start = (y * CW + xa) * 3
                    self.px[start:start + (xb - xa) * 3] = bytes(color) * (xb - xa)
                else:
                    for x in range(xa, xb):
                        self.blend(x, y, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)

    def line(self, x0, y0, x1, y1, width, color):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * S / max(1.0, width * S * 0.4)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * r * S / 6))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, color)

    def ring(self, cx, cy, r, width, color):
        self.arc(cx, cy, r, 0, math.tau, width, color)


def eyes(c, cx, cy, gap, r=13, look=(0, 0), happy=False):
    for side in (-1, 1):
        ex = cx + side * gap
        if happy:
            c.arc(ex, cy + 4, r, math.pi * 1.08, math.pi * 1.92, 7, INK)
        else:
            c.circle(ex, cy, r, WHITE)
            c.circle(ex + look[0], cy + look[1], r * 0.52, INK)
            c.circle(ex + look[0] - 3, cy + look[1] - 4, 3.2, WHITE)


def smile(c, cx, cy, r=20, open_mouth=False):
    if open_mouth:
        c.ellipse(cx, cy + 6, r * 0.72, r * 0.9, hx("7a2436"))
        c.ellipse(cx, cy + 14, r * 0.45, r * 0.4, PINK)
    else:
        c.arc(cx, cy - r * 0.35, r, math.pi * 0.18, math.pi * 0.82, 7, INK)


def arm(c, x0, y0, x1, y1, color=INK, width=13):
    c.line(x0, y0, x1, y1, width, color)
    c.circle(x1, y1, width * 0.72, color)


def music_note(c, cx, cy, scale, color):
    c.ellipse(cx, cy, 17 * scale, 13 * scale, color)
    c.line(cx + 15 * scale, cy - 4 * scale, cx + 15 * scale, cy - 58 * scale, 8 * scale, color)
    c.poly([(cx + 15 * scale, cy - 58 * scale),
            (cx + 44 * scale, cy - 46 * scale),
            (cx + 44 * scale, cy - 24 * scale),
            (cx + 15 * scale, cy - 36 * scale)], color)


def party_hat(c, cx, cy, color, tilt=0):
    c.poly([(cx - 30 + tilt, cy), (cx + 30 + tilt, cy), (cx + tilt * 2, cy - 72)], color)
    c.circle(cx + tilt * 2, cy - 76, 13, GOLD)
    c.line(cx - 17 + tilt, cy - 24, cx + 18 + tilt, cy - 24, 9, WHITE)


def draw():
    c = Canvas()

    # --- dark kitchen -------------------------------------------------
    c.vgrad(0, 0, W, 830, NIGHT_TOP, NIGHT_BOT)
    c.rect(0, 830, W, H, FLOOR)
    for i in range(7):  # floor boards
        c.line(0, 858 + i * 26, W, 858 + i * 26, 3, hx("1a2750"))
    # stars / window moon, top right corner
    for sx, sy, sr in ((72, 70, 4), (150, 44, 3), (940, 66, 4), (880, 40, 3), (60, 300, 3)):
        c.circle(sx, sy, sr, MOON)
    c.circle(952, 128, 34, MOON)
    c.circle(938, 118, 30, hx("101a3d"))

    # wall clock: three o'clock sharp
    c.circle(128, 168, 86, INK)
    c.circle(128, 168, 76, CREAM)
    for k in range(12):
        a = k * math.tau / 12
        r0 = 60 if k % 3 == 0 else 66
        c.line(128 + r0 * math.cos(a), 168 + r0 * math.sin(a),
               128 + 71 * math.cos(a), 168 + 71 * math.sin(a), 6 if k % 3 == 0 else 4, INK)
    c.line(128, 168, 128, 112, 10, INK)          # minute hand up
    c.line(128, 168, 176, 168, 13, KETCHUP)      # hour hand on three
    c.circle(128, 168, 10, INK)
    for zx, zy, zs in ((196, 108, 1.0), (228, 76, 0.75), (252, 50, 0.55)):
        c.line(zx, zy, zx + 26 * zs, zy, 7 * zs, hx("8fa3cc"))
        c.line(zx + 26 * zs, zy, zx, zy + 24 * zs, 7 * zs, hx("8fa3cc"))
        c.line(zx, zy + 24 * zs, zx + 26 * zs, zy + 24 * zs, 7 * zs, hx("8fa3cc"))

    # light spilling out of the fridge onto the floor
    c.poly([(300, 905), (730, 905), (900, 1024), (140, 1024)], hx("ffe9a8"), alpha=0.20)

    # --- fridge body --------------------------------------------------
    c.rrect(238, 96, 748, 918, 34, FRIDGE_EDGE)
    c.rrect(252, 110, 734, 904, 26, FRIDGE_OUT)
    c.vgrad(272, 130, 714, 884, GLOW_TOP, GLOW_BOT)
    c.rect(272, 130, 714, 884, WHITE, alpha=0.10)
    # glow halo around the opening
    c.rrect(238, 96, 748, 918, 34, hx("ffedb5"))
    # (repaint interior over the halo centre)
    c.vgrad(272, 130, 714, 884, GLOW_TOP, GLOW_BOT)
    c.rect(252, 110, 272, 904, FRIDGE_OUT)
    c.rect(714, 110, 734, 904, FRIDGE_OUT)
    c.rect(252, 110, 734, 130, FRIDGE_OUT)
    c.rect(252, 884, 734, 904, FRIDGE_OUT)

    # open door on the right, angled toward the viewer
    c.poly([(748, 120), (928, 196), (928, 852), (748, 908)], FRIDGE_EDGE)
    c.poly([(758, 142), (912, 210), (912, 836), (758, 884)], DOOR_IN)
    for shelf_y in (330, 540, 740):
        c.poly([(764, shelf_y), (906, shelf_y - 62), (906, shelf_y - 40), (764, shelf_y + 22)], SHELF)
    # jars riding the door shelves, cheering
    jar_specs = [(806, 246, TEAL), (866, 222, PINK), (812, 456, GOLD), (868, 432, LEAF), (822, 658, PURPLE)]
    for jx, jy, jcol in jar_specs:
        c.rrect(jx - 24, jy, jx + 24, jy + 66, 10, jcol)
        c.rect(jx - 24, jy - 12, jx + 24, jy + 2, INK)
        eyes(c, jx, jy + 28, 11, r=8, happy=True)
        smile(c, jx, jy + 44, 11)

    # shelves inside
    for shelf_y in (408, 632, 858):
        c.rect(272, shelf_y, 714, shelf_y + 16, SHELF)
        c.rect(272, shelf_y + 16, 714, shelf_y + 24, SHELF_SH)

    # confetti + light dots everywhere inside
    confetti = [(320, 190, PINK), (420, 168, TEAL), (590, 180, PURPLE), (672, 230, PINK),
                (330, 470, GOLD), (660, 480, TEAL), (356, 690, PURPLE), (640, 700, PINK),
                (480, 452, PINK), (300, 590, TEAL), (690, 590, GOLD), (520, 676, TEAL)]
    for i, (fx, fy, fcol) in enumerate(confetti):
        if i % 2:
            c.circle(fx, fy, 8, fcol)
        else:
            c.poly([(fx - 12, fy), (fx + 12, fy - 6), (fx + 8, fy + 10), (fx - 14, fy + 8)], fcol)

    # --- disco ball hanging from the fridge light ---------------------
    c.line(493, 130, 493, 176, 6, INK)
    c.circle(493, 232, 58, PURPLE)
    for row, ry in enumerate((-38, -14, 12, 36)):
        half = math.sqrt(max(0.0, 58 ** 2 - ry ** 2))
        for col in range(-2, 3):
            fx = 493 + col * 24 + (12 if row % 2 else 0)
            if abs(fx - 493) < half - 8:
                shade = [TEAL, PINK, GOLD, WHITE, MILK_BLUE][(row + col) % 5]
                c.rrect(fx - 10, 232 + ry - 10, fx + 10, 232 + ry + 10, 5, shade)
    for sx, sy in ((416, 196), (572, 200), (448, 150), (548, 150)):
        c.line(sx - 16, sy, sx + 16, sy, 6, GOLD)
        c.line(sx, sy - 16, sx, sy + 16, 6, GOLD)

    # --- milk carton on lookout duty (top-left shelf) -----------------
    mx, my = 356, 408  # base centre
    arm(c, mx - 44, my - 92, mx - 88, my - 140)          # waving the all-clear
    arm(c, mx + 44, my - 92, mx + 84, my - 60)
    c.poly([(mx - 50, my), (mx - 50, my - 150), (mx, my - 196), (mx + 50, my - 150), (mx + 50, my)], CREAM)
    c.poly([(mx - 50, my - 150), (mx, my - 196), (mx + 50, my - 150)], MILK_BLUE)
    c.rect(mx - 50, my - 78, mx + 50, my - 30, MILK_BLUE)
    c.circle(mx, my - 54, 15, WHITE)
    # sunglasses: the lookout means business
    c.rrect(mx - 44, my - 138, mx - 4, my - 106, 9, INK)
    c.rrect(mx + 4, my - 138, mx + 44, my - 106, 9, INK)
    c.line(mx - 4, my - 126, mx + 4, my - 126, 7, INK)
    c.line(mx - 38, my - 132, mx - 16, my - 114, 6, WHITE)
    smile(c, mx, my - 96, 15)
    # flashlight beam sweeping the kitchen
    c.poly([(mx + 84, my - 60), (mx + 196, my - 126), (mx + 200, my + 2)], hx("fff0a0"), alpha=0.55)
    c.rrect(mx + 70, my - 76, mx + 100, my - 44, 6, INK)
    c.circle(mx + 100, my - 60, 9, GOLD)

    # --- ketchup bottle dancing (top-right) ---------------------------
    kx, ky = 640, 408
    arm(c, kx - 30, ky - 84, kx - 76, ky - 138, color=KETCHUP)
    arm(c, kx + 30, ky - 84, kx + 74, ky - 128, color=KETCHUP)
    c.rrect(kx - 36, ky - 150, kx + 36, ky, 16, KETCHUP)
    c.poly([(kx - 16, ky - 150), (kx + 16, ky - 150), (kx + 8, ky - 188), (kx - 8, ky - 188)], KETCHUP)
    c.rrect(kx - 13, ky - 208, kx + 13, ky - 186, 5, GOLD)
    c.rrect(kx - 36, ky - 92, kx + 36, ky - 34, 8, CREAM)
    eyes(c, kx, ky - 122, 15, r=11, happy=True)
    smile(c, kx, ky - 100, 15, open_mouth=True)

    # --- cheese wedge dancing (middle-left) ---------------------------
    chx, chy = 338, 632
    arm(c, chx - 40, chy - 44, chx - 82, chy - 118, color=CHEESE_DK)
    arm(c, chx + 52, chy - 66, chx + 92, chy - 132, color=CHEESE_DK)
    c.poly([(chx - 72, chy), (chx + 74, chy), (chx + 74, chy - 122)], CHEESE)
    c.poly([(chx - 72, chy), (chx + 74, chy), (chx + 74, chy - 24), (chx - 26, chy - 8)], CHEESE_DK)
    for hx_, hy_, hr in ((chx + 40, chy - 40, 14), (chx - 2, chy - 26, 10), (chx + 54, chy - 92, 9)):
        c.circle(hx_, hy_, hr, hx("e59a12"))
    party_hat(c, chx + 50, chy - 108, TEAL, tilt=6)
    eyes(c, chx + 22, chy - 70, 16, r=12, happy=True)
    smile(c, chx + 22, chy - 46, 16, open_mouth=True)

    # --- pizza slice DJ (middle, the star) ----------------------------
    px, py = 548, 632
    # turntable deck
    c.rrect(px - 112, py - 62, px + 112, py, 12, INK)
    c.circle(px - 58, py - 38, 32, hx("2c3557"))
    c.circle(px - 58, py - 38, 11, PINK)
    c.circle(px + 58, py - 38, 32, hx("2c3557"))
    c.circle(px + 58, py - 38, 11, TEAL)
    arm(c, px - 50, py - 118, px - 92, py - 70, color=CRUST)    # scratching
    arm(c, px + 50, py - 118, px + 108, py - 178, color=CRUST)  # hand in the air
    c.poly([(px - 80, py - 192), (px + 80, py - 192), (px, py - 60)], PIZZA)
    c.rrect(px - 86, py - 216, px + 86, py - 182, 16, CRUST)
    for ox, oy in ((-52, -164), (54, -168), (26, -104)):
        c.circle(px + ox, py + oy, 15, PEPPERONI)
        c.circle(px + ox - 5, py + oy - 5, 5, hx("e06a6a"))
    # headphones
    c.arc(px, py - 146, 58, math.pi * 1.02, math.pi * 1.98, 14, PURPLE)
    c.rrect(px - 76, py - 168, px - 48, py - 118, 12, PURPLE)
    c.rrect(px + 48, py - 168, px + 76, py - 118, 12, PURPLE)
    eyes(c, px, py - 142, 22, r=13, happy=True)
    smile(c, px, py - 116, 20, open_mouth=True)
    music_note(c, px + 140, py - 196, 0.85, PINK)

    # --- cake with a missing slice (bottom-left) ----------------------
    cax, cay = 392, 858
    arm(c, cax - 86, cay - 84, cax - 132, cay - 158, color=CAKE_DK)
    arm(c, cax + 86, cay - 84, cax + 130, cay - 150, color=CAKE_DK)
    c.rrect(cax - 104, cay - 118, cax + 104, cay, 14, CAKE)
    c.rect(cax - 104, cay - 66, cax + 104, cay - 46, FROST)
    c.rrect(cax - 104, cay - 142, cax + 104, cay - 104, 16, FROST)
    for dx in (-78, -40, 0, 40, 78):  # frosting drips
        c.circle(cax + dx, cay - 104, 13, FROST)
    # the guilty wedge: a slice is already gone, crumbs and all
    c.poly([(cax + 30, cay - 144), (cax + 106, cay - 144), (cax + 106, cay - 54)], hx("ffdf9e"))
    c.line(cax + 30, cay - 142, cax + 104, cay - 56, 7, hx("d9a84e"))
    c.line(cax + 104, cay - 56, cax + 104, cay - 140, 5, hx("d9a84e"))
    for crx, cry in ((cax + 62, cay - 96), (cax + 84, cay - 76), (cax + 52, cay - 118)):
        c.circle(crx, cry, 5, CAKE_DK)
    c.circle(cax - 52, cay - 156, 17, PEPPERONI)  # cherry
    c.line(cax - 52, cay - 170, cax - 38, cay - 190, 6, LEAF)
    party_hat(c, cax + 6, cay - 146, PINK, tilt=-8)
    eyes(c, cax - 18, cay - 88, 20, r=13, look=(6, 0))  # shifty eyes
    c.arc(cax - 18, cay - 44, 16, math.pi * 0.15, math.pi * 0.85, 7, INK)

    # --- carrot dancing (bottom-right) --------------------------------
    rx, ry = 628, 858
    arm(c, rx - 30, ry - 120, rx - 82, ry - 186, color=CARROT)
    arm(c, rx + 30, ry - 120, rx + 84, ry - 172, color=CARROT)
    for tilt in (-26, 0, 26):
        c.poly([(rx - 10, ry - 196), (rx + 10, ry - 196), (rx + tilt, ry - 268)], LEAF)
    c.poly([(rx - 46, ry - 204), (rx + 46, ry - 204), (rx, ry)], CARROT)
    for ly in (-160, -118, -78):
        c.line(rx - 22, ry + ly, rx + 6, ry + ly + 8, 7, hx("d95d10"))
    eyes(c, rx, ry - 168, 17, r=12, happy=True)
    smile(c, rx, ry - 142, 16, open_mouth=True)

    # --- the cat witness (bottom-left foreground) ----------------------
    c.ellipse(118, 952, 96, 72, CAT)
    c.circle(118, 862, 58, CAT)
    c.poly([(74, 828), (66, 762), (112, 806)], CAT)
    c.poly([(162, 828), (170, 762), (124, 806)], CAT)
    c.poly([(80, 820), (76, 782), (102, 806)], hx("3a2b4d"))
    c.poly([(156, 820), (160, 782), (134, 806)], hx("3a2b4d"))
    c.arc(196, 980, 62, math.pi * 1.15, math.pi * 1.95, 26, CAT)  # tail
    eyes(c, 118, 856, 24, r=14, look=(7, -2))
    c.poly([(110, 878), (126, 878), (118, 888)], PINK)
    for side in (-1, 1):
        for dy in (-6, 6):
            c.line(118 + side * 34, 880 + dy, 118 + side * 76, 874 + dy * 2, 4, hx("5a6b96"))

    # sparkle notes drifting into the dark
    music_note(c, 168, 430, 0.9, hx("7d92c9"))
    music_note(c, 880, 320, 0.8, hx("7d92c9"))

    return c


def downsample(canvas):
    out = bytearray(W * H * 3)
    src = canvas.px
    for y in range(H):
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        dst = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            j = dst + 3 * x
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    data = png_bytes(downsample(draw()))
    target = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        with open(target, "wb") as fh:
            fh.write(data)
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()
