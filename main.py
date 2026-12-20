#!/usr/bin/env python3
"""Draw one deterministic PNG: Santa catches his reindeer napping on a rooftop.

Pure standard library. The scene is rasterised at twice final size and box
down-sampled, which gives smooth edges without any imaging dependency.
Output: $MAKEFUN_OUTPUT_DIR/image.png (default /output/image.png).
"""
import math
import os
import struct
import zlib

W, H, SS = 1200, 900, 2
CW, CH = W * SS, H * SS
pix = bytearray(CW * CH * 3)


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


# palette
INK = C("2b2135")
SKY_TOP, SKY_BOT = C("16264f"), C("4a6fa5")
SNOW, SNOW_SH = C("f4f8ff"), C("c9d9f2")
ROOF, ROOF_D = C("7a3b4f"), C("5d2c3e")
BROWN, BROWN_D, TAN = C("9a6238"), C("74431f"), C("e8c39a")
RED, RED_D = C("d92b2b"), C("a81c22")
GREEN, GREEN_D = C("2e8b57"), C("1d6440")
GOLD, CREAM = C("f2b63c"), C("fff3d6")
PINK = C("f2a0a8")


def blend(x, y, col, a=1.0):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        if a >= 1.0:
            pix[i:i + 3] = bytes(col)
        else:
            for k in range(3):
                pix[i + k] = int(pix[i + k] * (1 - a) + col[k] * a)


def span(y, x0, x1, col, a=1.0):
    """Fill one canvas row between x0 and x1 (final-image coordinates)."""
    if y < 0 or y >= CH:
        return
    xa, xb = max(0, int(x0 * SS)), min(CW, int(x1 * SS) + 1)
    if xb <= xa:
        return
    i = (y * CW + xa) * 3
    if a >= 1.0:
        pix[i:i + (xb - xa) * 3] = bytes(col) * (xb - xa)
    else:
        for x in range(xa, xb):
            blend(x, y, col, a)


def rect(x0, y0, x1, y1, col, a=1.0):
    for y in range(int(y0 * SS), int(y1 * SS)):
        span(y, x0, x1, col, a)


def ellipse(cx, cy, rx, ry, col, rot=0.0, a=1.0):
    # scanline fill: solve the rotated-ellipse quadratic for each row
    cr, sr = math.cos(rot), math.sin(rot)
    yext = math.hypot(rx * sr, ry * cr)
    qa = (cr / rx) ** 2 + (sr / ry) ** 2
    for y in range(int((cy - yext) * SS), int((cy + yext) * SS) + 1):
        dy = y / SS - cy
        qb = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
        qc = dy * dy * ((sr / rx) ** 2 + (cr / ry) ** 2) - 1.0
        disc = qb * qb - 4 * qa * qc
        if disc < 0:
            continue
        half = math.sqrt(disc) / (2 * qa)
        mid = cx - qb / (2 * qa)
        span(y, mid - half, mid + half, col, a)


def circle(cx, cy, r, col, a=1.0):
    ellipse(cx, cy, r, r, col, 0.0, a)


def poly(points, col, a=1.0):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    n = len(points)
    for y in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        py = y / SS
        nodes = []
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= py < y1) or (y1 <= py < y0):
                nodes.append(x0 + (py - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], col, a)


def line(x0, y0, x1, y1, width, col, a=1.0):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, col, a)


def arc(cx, cy, r, a0, a1, width, col, ry=None):
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * max(r, ry) * SS))
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(t), cy + ry * math.sin(t))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, col)
        prev = p


# tiny 5x7 bitmap font for the few words the joke needs
FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11100 10010 10001 10001 10001 10010 11100",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    ".": "00000 00000 00000 00000 00000 00000 00100",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "Z": "11111 00001 00010 00100 01000 10000 11111",
    "!": "00100 00100 00100 00100 00100 00000 00100",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


def text(s, cx, cy, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        rows = FONT[ch].split()
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == "1":
                    rect(x + rx * scale, cy + ry * scale,
                         x + (rx + 1) * scale, cy + (ry + 1) * scale, col)
        x += 6 * scale


def star(cx, cy, r, col):
    poly([(cx, cy - r), (cx + r * .28, cy - r * .28), (cx + r, cy),
          (cx + r * .28, cy + r * .28), (cx, cy + r),
          (cx - r * .28, cy + r * .28), (cx - r, cy),
          (cx - r * .28, cy - r * .28)], col)


def gift(cx, cy, w, h, box, ribbon, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)

    def pt(u, v):
        return (cx + u * cr - v * sr, cy + u * sr + v * cr)
    poly([pt(-w/2, -h/2), pt(w/2, -h/2), pt(w/2, h/2), pt(-w/2, h/2)], box)
    line(*pt(0, -h/2), *pt(0, h/2), max(5, w * .16), ribbon)
    line(*pt(-w/2, 0), *pt(w/2, 0), max(5, h * .16), ribbon)
    ellipse(*pt(-w*.16, -h/2 - 4), w*.17, h*.13, ribbon, rot - .5)
    ellipse(*pt(w*.16, -h/2 - 4), w*.17, h*.13, ribbon, rot + .5)


def background():
    for y in range(CH):
        t = y / CH
        col = tuple(int(SKY_TOP[k] + (SKY_BOT[k] - SKY_TOP[k]) * t)
                    for k in range(3))
        row = bytes(col) * CW
        pix[y * CW * 3:(y + 1) * CW * 3] = row
    # deterministic stars
    seed = 20261220
    for _ in range(150):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1180 + 10
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 430 + 12
        r = 2 + (seed >> 8) % 3
        circle(x, y, r, CREAM, .85)
    star(150, 90, 15, GOLD)
    star(1050, 70, 12, CREAM)
    star(880, 150, 10, GOLD)
    # moon with a sleepy face of its own
    circle(1115, 105, 54, C("f7e7b4"))
    circle(1095, 90, 11, C("e8d193"))
    circle(1135, 128, 9, C("e8d193"))
    arc(1100, 100, 11, .15 * math.pi, .85 * math.pi, 5, INK)
    arc(1130, 100, 11, .15 * math.pi, .85 * math.pi, 5, INK)
    arc(1115, 120, 10, .1 * math.pi, .9 * math.pi, 5, INK)
    # distant snowy hills and pines
    ellipse(120, 640, 420, 150, C("33507e"))
    ellipse(1120, 650, 460, 170, C("2b4770"))
    for x, s in [(60, 1.0), (150, .75), (1085, .9), (1160, .7)]:
        for i in range(3):
            wdt = (58 - i * 13) * s
            top = 500 - i * 42 * s
            poly([(x - wdt, top + 70 * s), (x + wdt, top + 70 * s),
                  (x, top)], C("1e4d3a"))
        rect(x - 6 * s, 565, x + 6 * s, 600, BROWN_D)


def rooftop():
    # house wall, lit window, roof slab the whole joke sits on
    rect(90, 690, 1110, 900, C("6b4a63"))
    for x in range(120, 1100, 92):
        rect(x, 700, x + 4, 900, C("5d3f57"))
    rect(150, 735, 285, 855, GOLD)
    rect(150, 735, 285, 855, C("000000"), 0)  # no-op keeps order clear
    line(217, 735, 217, 855, 8, BROWN_D)
    line(150, 795, 285, 795, 8, BROWN_D)
    rect(140, 725, 295, 738, SNOW)
    poly([(40, 700), (1160, 700), (1080, 610), (120, 610)], ROOF)
    for i in range(9):
        x = 150 + i * 112
        line(x, 618, x - 38, 694, 7, ROOF_D)
    poly([(105, 618), (1095, 618), (1080, 596), (120, 596)], SNOW)
    ellipse(300, 606, 190, 22, SNOW)
    ellipse(850, 606, 230, 24, SNOW)
    # chimney at the far end, lazy smoke curls drifting past the sign
    rect(78, 452, 158, 612, C("8a4a52"))
    for y in range(474, 600, 34):
        rect(78, y, 158, y + 5, C("713b44"))
    rect(66, 436, 170, 460, SNOW)
    for cx, cy, r in [(118, 408, 20), (96, 368, 27), (72, 322, 34)]:
        circle(cx, cy, r, SNOW, .5)
    # string lights along the eave
    cols = [RED, GOLD, GREEN, C("4db6e2"), PINK]
    prev = None
    for i in range(25):
        x = 70 + i * 44
        y = 706 + 16 * math.sin(i * .9)
        if prev:
            line(prev[0], prev[1], x, y, 3, INK)
        circle(x, y + 10, 8, cols[i % len(cols)])
        circle(x - 2, y + 7, 2.5, CREAM)
        prev = (x, y)


def sleigh():
    # parked sleigh, back-left, piled with presents nobody is delivering:
    # gold runner with a curled prow, red hull, cream seat cushion
    line(175, 598, 430, 598, 12, GOLD)
    arc(438, 578, 26, -1.35, 1.35, 11, GOLD)
    line(225, 598, 245, 560, 10, GOLD)
    line(385, 598, 372, 560, 10, GOLD)
    poly([(195, 562), (425, 562), (398, 472), (228, 472)], RED_D)
    poly([(215, 545), (408, 545), (392, 486), (238, 486)], RED)
    arc(415, 520, 34, -1.2, 1.2, 14, RED)
    ellipse(312, 476, 98, 16, RED_D)
    gift(258, 434, 82, 68, GREEN, GOLD, -.12)
    gift(348, 428, 72, 82, C("4db6e2"), RED, .1)
    gift(306, 386, 60, 52, C("8e5bb5"), GOLD, -.05)
    star(312, 518, 16, GOLD)
    # harness strap trailing from the sleigh to the sleeper, gone slack
    arc(470, 600, 62, .1 * math.pi, .9 * math.pi, 8, RED_D, ry=26)


def reindeer():
    # sprawled on his back/side across the roof, head on the toy sack
    ellipse(720, 600, 210, 34, SNOW_SH)                 # snow dent / shadow
    # body: round belly up, darker outline peeking underneath
    ellipse(705, 552, 190, 94, BROWN_D, -.06)
    ellipse(705, 542, 185, 92, BROWN, -.06)
    ellipse(698, 522, 112, 56, TAN, -.06)
    # striped scarf still on, one end trailing in the snow
    arc(585, 520, 62, -.4, 2.4, 26, GREEN, ry=74)
    line(560, 580, 520, 648, 24, GREEN)
    line(542, 612, 528, 640, 24, GOLD)
    for i in range(4):
        line(508 + i * 9, 656, 504 + i * 9, 674, 5, GOLD)
    # legs kicked up in the air, hooves crossed in total surrender
    line(648, 505, 606, 408, 36, BROWN)
    line(606, 408, 648, 356, 28, BROWN)
    ellipse(656, 348, 26, 16, INK, .6)
    line(742, 500, 792, 402, 36, BROWN)
    line(792, 402, 756, 348, 28, BROWN)
    ellipse(750, 340, 26, 16, INK, -.6)
    # one more leg dangling off the roof edge, twitching in a dream
    line(600, 585, 548, 642, 34, BROWN)
    ellipse(540, 652, 27, 16, INK, .7)
    arc(505, 640, 26, -.4, 1.1, 6, CREAM)
    # tail wagging in a dream
    ellipse(878, 512, 34, 20, TAN, .7)
    # harness with bells, undone and askew
    arc(705, 535, 150, .15 * math.pi, .95 * math.pi, 17, RED, ry=82)
    for i in range(7):
        t = (.22 + i * .1) * math.pi
        bx, by = 705 + 150 * math.cos(t), 535 + 82 * math.sin(t)
        circle(bx, by + 8, 13, GOLD)
        circle(bx - 4, by + 3, 4, CREAM)
    # toy sack pillow under the head
    ellipse(478, 585, 92, 52, GREEN_D)
    ellipse(478, 572, 92, 48, GREEN)
    gift(440, 540, 52, 44, RED, GOLD, -.2)
    gift(512, 536, 46, 40, GOLD, RED, .18)
    # head, tipped back, mouth open
    ellipse(516, 496, 88, 66, BROWN_D, -.35)
    ellipse(512, 490, 84, 62, BROWN, -.35)
    ellipse(458, 524, 48, 35, TAN, -.35)                # muzzle
    circle(428, 540, 21, RED)                            # the famous nose
    circle(421, 532, 7, C("ffb3b3"))
    ellipse(478, 548, 20, 13, C("5d2c2c"), -.3)          # open mouth
    ellipse(470, 560, 17, 9, PINK, -.5)                  # tongue lolling out
    arc(535, 472, 20, .1 * math.pi, .9 * math.pi, 7, INK)   # closed eye
    arc(548, 438, 22, 1.15 * math.pi, 1.75 * math.pi, 7, BROWN_D)  # brow
    ellipse(582, 452, 30, 15, BROWN, .8)                 # ear flopped
    ellipse(582, 452, 17, 8, PINK, .8)
    # antlers, one decorated like a Christmas tree
    for sx, flip in [(545, 1), (585, 1)]:
        line(sx, 448, sx + 34 * flip, 360, 13, C("d9b380"))
        line(sx + 16, 405, sx + 58, 378, 10, C("d9b380"))
        line(sx + 26, 378, sx + 66, 338, 10, C("d9b380"))
        line(sx + 10, 425, sx - 24, 392, 10, C("d9b380"))
    for cx, cy, col in [(612, 372, RED), (640, 340, GOLD), (585, 398, GREEN),
                        (652, 392, C("4db6e2")), (620, 420, PINK)]:
        circle(cx, cy, 11, col)
        circle(cx - 3, cy - 4, 3.5, CREAM)
    star(650, 322, 15, GOLD)
    # drool bubble + snore rings
    circle(452, 578, 10, C("bfe3ff"), .8)
    circle(440, 596, 6, C("bfe3ff"), .8)
    # Zzz, growing as they float away over the sleigh
    text("Z", 452, 408, 5, CREAM)
    text("Z", 420, 348, 8, CREAM)
    text("Z", 372, 262, 12, GOLD)
    # dream-mumbled excuse, in a bubble Santa is pointedly ignoring
    ellipse(706, 228, 196, 50, CREAM)
    poly([(592, 262), (634, 258), (548, 322)], CREAM)
    text("5 MORE MINUTES...", 706, 216, 3, INK)


def santa():
    # standing over him, hands on hips, one boot tapping
    cx = 985
    ellipse(cx, 622, 86, 16, SNOW_SH)
    # legs and boots (right boot mid-tap, motion arcs)
    line(cx - 30, 520, cx - 38, 600, 40, RED_D)
    ellipse(cx - 48, 610, 34, 15, INK)
    line(cx + 32, 520, cx + 58, 578, 40, RED_D)
    ellipse(cx + 76, 578, 34, 15, INK, -.35)
    arc(cx + 92, 560, 34, -.5, .9, 6, CREAM)
    arc(cx + 92, 560, 52, -.5, .9, 6, CREAM)
    # round body, belt, fur trim
    ellipse(cx, 452, 82, 96, RED)
    rect(cx - 76, 478, cx + 76, 514, INK)
    rect(cx - 24, 482, cx + 24, 510, GOLD)
    rect(cx - 13, 489, cx + 13, 503, INK)
    line(cx, 372, cx, 478, 20, CREAM)
    # arms akimbo
    line(cx - 62, 408, cx - 118, 462, 36, RED)
    line(cx - 118, 462, cx - 66, 500, 32, RED)
    circle(cx - 62, 502, 19, CREAM)
    line(cx + 62, 408, cx + 118, 462, 36, RED)
    line(cx + 118, 462, cx + 66, 500, 32, RED)
    circle(cx + 62, 502, 19, CREAM)
    # head: beard first, then face, then hat
    ellipse(cx, 338, 66, 78, SNOW)
    ellipse(cx - 44, 300, 30, 52, SNOW, .25)
    ellipse(cx + 44, 300, 30, 52, SNOW, -.25)
    circle(cx, 292, 47, C("f2c49b"))
    ellipse(cx, 330, 30, 17, SNOW)                      # moustache
    circle(cx, 312, 13, PINK)                           # nose
    circle(cx - 34, 308, 12, PINK)                      # cheeks
    circle(cx + 34, 308, 12, PINK)
    # exasperated eyes looking down-left at the culprit
    circle(cx - 19, 288, 6, INK)
    circle(cx + 15, 288, 6, INK)
    line(cx - 34, 268, cx - 6, 278, 8, SNOW)            # brows slanted in
    line(cx + 30, 268, cx + 4, 278, 8, SNOW)
    arc(cx, 348, 16, 1.15 * math.pi, 1.85 * math.pi, 6, C("8a4a52"))
    # hat flopped sideways
    poly([(cx - 52, 262), (cx + 52, 262), (cx + 96, 196), (cx + 40, 214)],
         RED)
    rect(cx - 56, 250, cx + 56, 276, CREAM)
    circle(cx + 100, 192, 19, CREAM)
    # alarm clock dangling from his belt, ringing unheard
    circle(cx - 88, 528, 27, CREAM)
    circle(cx - 88, 528, 27, INK, 0)
    arc(cx - 88, 528, 27, 0, 2 * math.pi, 6, GOLD)
    line(cx - 88, 528, cx - 88, 510, 5, INK)
    line(cx - 88, 528, cx - 74, 536, 5, INK)
    circle(cx - 108, 500, 10, GOLD)
    circle(cx - 68, 500, 10, GOLD)


def banner():
    # wooden sign nailed to the chimney: the charge sheet
    rect(64, 88, 604, 196, C("8a5a33"))
    rect(64, 88, 604, 100, C("a06a3d"))
    rect(64, 184, 604, 196, C("71471f"))
    for x, y in [(86, 110), (582, 110), (86, 174), (582, 174)]:
        circle(x, y, 6, GOLD)
    text("CAUGHT NAPPING", 334, 112, 6, CREAM)
    text("ON THE JOB!", 334, 162, 4, GOLD)
    # falling snow in front of everything, sparse
    seed = 777
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1190 + 5
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 880 + 5
        circle(x, y, 2 + (seed >> 7) % 3, SNOW, .75)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i = (y * W + x) * 3
            base = ((2 * y) * CW + 2 * x) * 3
            for k in range(3):
                s = (pix[base + k] + pix[base + 3 + k] +
                     pix[base + CW * 3 + k] + pix[base + CW * 3 + 3 + k])
                out[i + k] = s // 4
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


def main():
    background()
    rooftop()
    sleigh()
    reindeer()
    santa()
    banner()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "image.png"), downsample())


if __name__ == "__main__":
    main()
