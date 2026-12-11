#!/usr/bin/env python3
"""The Fridge at 3 A.M. -- the leftovers vote one of their own out.

Stdlib only. Draws a 1024x1024 scene with a tiny supersampling
rasterizer (2x, box-downsampled) and writes a deterministic PNG
to /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
IW, IH = W * S, H * S
buf = bytearray(IW * IH * 3)


def _set(x, y, rgb, alpha=255):
    if 0 <= x < IW and 0 <= y < IH:
        i = (y * IW + x) * 3
        if alpha == 255:
            buf[i:i + 3] = bytes(rgb)
        else:
            a = alpha / 255.0
            for k in range(3):
                buf[i + k] = int(buf[i + k] * (1 - a) + rgb[k] * a)


def rect(x0, y0, x1, y1, rgb, alpha=255):
    for y in range(int(y0 * S), int(y1 * S)):
        for x in range(int(x0 * S), int(x1 * S)):
            _set(x, y, rgb, alpha)


def ellipse(cx, cy, rx, ry, rgb, alpha=255):
    for y in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        dy = (y / S - cy) / ry
        if abs(dy) > 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        for x in range(int((cx - dx) * S), int((cx + dx) * S) + 1):
            _set(x, y, rgb, alpha)


def poly(points, rgb, alpha=255):
    ys = [p[1] for p in points]
    for y in range(int(min(ys) * S), int(max(ys) * S) + 1):
        py = y / S
        xs = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= py < y1) or (y1 <= py < y0):
                xs.append(x0 + (py - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            for x in range(int(xs[i] * S), int(xs[i + 1] * S) + 1):
                _set(x, y, rgb, alpha)


def line(x0, y0, x1, y1, width, rgb, alpha=255):
    r = width / 2
    vx, vy = x1 - x0, y1 - y0
    length2 = vx * vx + vy * vy or 1
    for y in range(int((min(y0, y1) - r) * S), int((max(y0, y1) + r) * S) + 1):
        for x in range(int((min(x0, x1) - r) * S), int((max(x0, x1) + r) * S) + 1):
            px, py = x / S, y / S
            t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / length2))
            if math.hypot(px - (x0 + t * vx), py - (y0 + t * vy)) <= r:
                _set(x, y, rgb, alpha)


def rrect(x0, y0, x1, y1, rad, rgb, alpha=255):
    rect(x0 + rad, y0, x1 - rad, y1, rgb, alpha)
    rect(x0, y0 + rad, x1, y1 - rad, rgb, alpha)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        ellipse(cx, cy, rad, rad, rgb, alpha)


# palette
INK = (24, 30, 38)
WALL = (16, 42, 54)
WALL_L = (24, 60, 74)
SHELF = (140, 190, 200)
WHITE = (246, 248, 250)
RED = (216, 44, 48)
YELLOW = (250, 196, 60)

# ---- fridge interior -------------------------------------------------
for y in range(H):  # vertical gradient, cold dark teal
    t = y / H
    rect(0, y, W, y + 1, (int(8 + 10 * t), int(26 + 22 * t), int(36 + 24 * t)))
poly([(52, 52), (190, 150), (190, 850), (52, 972)], WALL_L)          # left wall
poly([(972, 52), (834, 150), (834, 850), (972, 972)], WALL_L)        # right wall
rect(190, 150, 834, 850, WALL)                                       # back panel
rect(52, 850, 972, 972, (20, 52, 64))                                # floor
line(190, 850, 834, 850, 6, SHELF)
# back shelf with dim jars
rect(190, 258, 834, 270, SHELF)
for jx, jw, jh, col in ((225, 52, 84, (52, 96, 84)), (300, 40, 64, (96, 70, 52)),
                         (668, 44, 74, (60, 80, 104)), (735, 56, 90, (84, 60, 74))):
    rrect(jx, 258 - jh, jx + jw, 258, 8, col)
    rect(jx + 6, 258 - jh - 12, jx + jw - 6, 258 - jh, (30, 44, 52))
# clock on the back wall: 3:00
ellipse(512, 205, 46, 46, WHITE)
ellipse(512, 205, 46, 46, INK, 0)
line(512, 205, 512, 172, 8, INK)
line(512, 205, 540, 205, 8, INK)
ellipse(512, 205, 7, 7, RED)
# fridge light + spotlight cone onto the accused
poly([(512, 96), (330, 800), (694, 800)], (255, 238, 170), 46)
ellipse(512, 92, 34, 22, (255, 244, 190))
ellipse(512, 92, 18, 12, WHITE)
# glass shelf everyone stands on
rect(120, 838, 904, 852, SHELF)
rect(120, 852, 904, 860, (70, 116, 128))


def shadow(cx, cy, rx):
    ellipse(cx, cy, rx, rx * 0.16, (4, 14, 20), 110)


def face(cx, cy, look, scale=1.0, scared=False):
    """Eyes glancing toward `look` (-1 left, +1 right, 0 up), brows, mouth."""
    ex, ey, r = 26 * scale, cy, 15 * scale
    for sgn in (-1, 1):
        ellipse(cx + sgn * ex, ey, r + 3, (r + 3) * (1.25 if scared else 1.0), INK)
        ellipse(cx + sgn * ex, ey, r, r * (1.25 if scared else 1.0), WHITE)
        ellipse(cx + sgn * ex + look * 6 * scale,
                ey + (-6 if scared else 2) * scale, 6.5 * scale, 6.5 * scale, INK)
        brow_y = ey - 26 * scale
        line(cx + sgn * ex - 16 * scale, brow_y + (8 if not scared else -4) * scale,
             cx + sgn * ex + 16 * scale, brow_y + (-6 if not scared else 6) * scale,
             7 * scale, INK)
    if scared:  # wavy mouth
        pts = [(cx - 22 * scale + i * 11 * scale,
                cy + 34 * scale + (6 if i % 2 else -6) * scale) for i in range(5)]
        for a, b in zip(pts, pts[1:]):
            line(a[0], a[1], b[0], b[1], 6 * scale, INK)
    else:       # flat, merciless mouth
        line(cx - 18 * scale, cy + 36 * scale, cx + 18 * scale,
             cy + 36 * scale, 7 * scale, INK)


def ballot(cx, cy):
    """White ballot card with a big red X, held high."""
    rrect(cx - 40, cy - 50, cx + 40, cy + 50, 8, WHITE)
    line(cx - 24, cy - 32, cx + 24, cy + 32, 13, RED)
    line(cx + 24, cy - 32, cx - 24, cy + 32, 13, RED)


def arm(x0, y0, x1, y1, rgb):
    line(x0, y0, x1, y1, 17, rgb)
    ellipse(x1, y1, 13, 13, rgb)


# ---- the voters ------------------------------------------------------
# milk carton (far left)
shadow(158, 846, 78)
arm(196, 640, 268, 668, (90, 150, 210))            # pointing at the cake
rrect(96, 520, 220, 840, 10, WHITE)
poly([(96, 520), (158, 452), (220, 520)], (90, 150, 210))
rect(96, 700, 220, 756, (90, 150, 210))
face(158, 612, 1)
arm(110, 580, 84, 486, (90, 150, 210))             # ballot arm up
ballot(82, 428)

# carrot (left)
shadow(322, 846, 66)
arm(356, 668, 428, 690, (232, 116, 36))
poly([(262, 560), (382, 560), (322, 842)], (244, 130, 40))
for dx, dy in ((-34, -52), (0, -70), (34, -52)):
    ellipse(322 + dx, 560 + dy, 15, 42, (64, 168, 84))
line(292, 716, 340, 716, 8, (196, 92, 28))
line(306, 772, 342, 772, 8, (196, 92, 28))
face(322, 632, 1, 0.92)
arm(282, 620, 238, 528, (232, 116, 36))
ballot(234, 470)

# pickle (back centre, presiding)
shadow(512, 560, 60)
ellipse(512, 452, 62, 108, (74, 160, 76))
for dx, dy in ((-34, -60), (30, -28), (-26, 22), (34, 58), (-6, 84)):
    ellipse(512 + dx, 452 + dy, 8, 12, (52, 124, 56))
face(512, 428, 0, 0.95)
arm(462, 470, 404, 392, (58, 138, 62))
ballot(398, 336)
arm(562, 470, 622, 392, (58, 138, 62))             # second ballot: overkill
ballot(628, 336)

# cheese wedge (right)
shadow(702, 846, 84)
arm(664, 672, 594, 694, (232, 168, 40))
poly([(622, 842), (790, 842), (790, 566)], YELLOW)
poly([(622, 842), (790, 842), (790, 566)], (0, 0, 0), 0)
for hx, hy, hr in ((748, 792, 24), (700, 820, 15), (766, 688, 17)):
    ellipse(hx, hy, hr, hr, (224, 164, 44))
face(730, 700, -1, 0.92)
arm(772, 640, 816, 546, (232, 168, 40))
ballot(820, 488)

# ketchup bottle (far right)
shadow(880, 846, 66)
arm(846, 640, 776, 666, (196, 40, 40))
rrect(820, 540, 940, 840, 26, (216, 48, 48))
poly([(848, 540), (912, 540), (896, 486), (864, 486)], (216, 48, 48))
rrect(860, 448, 900, 492, 8, WHITE)
rrect(838, 700, 922, 786, 10, WHITE)
ellipse(880, 743, 20, 20, RED)
face(880, 622, -1)
arm(926, 584, 944, 494, (196, 40, 40))
ballot(942, 436)

# ---- the accused: last slice of cake, centre stage -------------------
shadow(512, 846, 150)
ellipse(512, 822, 168, 34, (206, 218, 226))        # plate
ellipse(512, 814, 168, 34, WHITE)
ellipse(512, 814, 118, 22, (222, 232, 238))
arm(452, 700, 402, 624, (244, 160, 180))           # tiny arms up: surrender
arm(572, 700, 622, 624, (244, 160, 180))
poly([(428, 806), (596, 806), (512, 566)], (250, 214, 190))   # sponge
poly([(452, 806), (512, 640), (572, 806)], (244, 160, 180))   # pink filling
poly([(428, 806), (596, 806), (574, 748), (450, 748)], (255, 240, 224))
ellipse(512, 566, 30, 30, RED)                     # cherry
ellipse(502, 556, 9, 9, (255, 160, 160))
line(512, 540, 534, 506, 7, (90, 60, 40))
line(466, 748, 558, 748, 10, (244, 160, 180))       # cake layers
line(448, 778, 576, 778, 10, (244, 160, 180))
face(512, 676, 0, 1.05, scared=True)
for sx, sy in ((420, 620), (606, 606), (438, 560)):  # sweat drops
    poly([(sx, sy - 26), (sx - 13, sy + 12), (sx + 13, sy + 12)], (120, 200, 240))
    ellipse(sx, sy + 12, 13, 13, (120, 200, 240))

# cold mist along the shelf
for mx, mr in ((210, 130), (470, 170), (740, 150), (920, 100)):
    ellipse(mx, 884, mr, 26, (190, 226, 238), 60)

# fridge door frame on top of everything
for x0, y0, x1, y1 in ((0, 0, W, 34), (0, H - 34, W, H),
                       (0, 0, 34, H), (W - 34, 0, W, H)):
    rect(x0, y0, x1, y1, (196, 210, 218))
rect(34, 34, W - 34, 44, (140, 164, 176))
rect(34, H - 44, W - 34, H - 34, (140, 164, 176))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * IW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = S * S
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    write_png("/output/entry.png")
