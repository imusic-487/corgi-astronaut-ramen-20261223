#!/usr/bin/env python3
"""A happy corgi astronaut slurping ramen in zero gravity.

Pure standard library. Draws at 2x and box-downsamples to 1024x1024,
then encodes a PNG by hand (zlib + struct). Deterministic, no network.
"""
import math
import os
import struct
import zlib

S = 2                 # supersample factor
W = H = 1024          # final size
CW, CH = W * S, H * S
buf = bytearray(CW * CH * 3)


def _span(y, x0, x1, rgb, clips):
    """Fill horizontal span on row y (canvas coords), honoring circle clips."""
    if y < 0 or y >= CH:
        return
    if x0 > x1:
        x0, x1 = x1, x0
    for (ccx, ccy, cr) in clips:
        dy = y - ccy
        if abs(dy) > cr:
            return
        dx = int(math.sqrt(cr * cr - dy * dy))
        x0 = max(x0, ccx - dx)
        x1 = min(x1, ccx + dx)
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def _clips(clips):
    if not clips:
        return ()
    return tuple((int(cx * S), int(cy * S), int(r * S)) for cx, cy, r in clips)


def rect(x, y, w, h, rgb, clips=()):
    cl = _clips(clips)
    for yy in range(int(y * S), int((y + h) * S)):
        _span(yy, int(x * S), int((x + w) * S) - 1, rgb, cl)


def ellipse(cx, cy, rx, ry, rgb, clips=()):
    cl = _clips(clips)
    cyi, ryi = cy * S, ry * S
    for yy in range(int(cyi - ryi), int(cyi + ryi) + 1):
        t = (yy - cyi) / ryi
        if abs(t) > 1:
            continue
        dx = rx * S * math.sqrt(1 - t * t)
        _span(yy, int(cx * S - dx), int(cx * S + dx), rgb, cl)


def circle(cx, cy, r, rgb, clips=()):
    ellipse(cx, cy, r, r, rgb, clips)


def polygon(points, rgb, clips=()):
    cl = _clips(clips)
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i]), int(xs[i + 1]), rgb, cl)


def thick_line(points, width, rgb, clips=()):
    """Polyline drawn by stamping circles along each segment."""
    r = width / 2.0
    for i in range(len(points) - 1):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, r * 0.55)))
        for k in range(steps + 1):
            t = k / steps
            circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, rgb, clips)


def arc(cx, cy, rx, ry, a0, a1, width, rgb, clips=()):
    """Elliptical arc, angles in degrees (0 = right, grows clockwise)."""
    pts = []
    steps = max(8, int(abs(a1 - a0) / 3))
    for k in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * k / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    thick_line(pts, width, rgb, clips)


def rounded_rect(x, y, w, h, r, rgb, clips=()):
    rect(x + r, y, w - 2 * r, h, rgb, clips)
    rect(x, y + r, w, h - 2 * r, rgb, clips)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, rgb, clips)


def star(cx, cy, r, rgb, rot=-90):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = math.radians(rot + i * 36)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    polygon(pts, rgb)


def smooth(points, samples=14):
    """Catmull-Rom spline through points, for noodle strands."""
    pts = [points[0]] + list(points) + [points[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(samples):
            t = k / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t
                       + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                       + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3)
                for j in (0, 1)))
    out.append(points[-1])
    return out


# ---------------------------------------------------------------- palette
NAVY_TOP = (13, 22, 58)
NAVY_BOT = (38, 52, 110)
WALL = (52, 66, 104)
WALL_D = (40, 52, 86)
STEEL = (150, 164, 188)
STEEL_D = (96, 110, 138)
STEEL_L = (205, 216, 235)
ORANGE = (238, 146, 58)
ORANGE_D = (214, 116, 38)
CREAM = (255, 243, 224)
WHITE = (250, 251, 255)
SUIT_SH = (203, 214, 233)
PINK = (255, 150, 165)
BLUSH = (255, 168, 150)
DARK = (52, 38, 34)
RED = (226, 62, 66)
RED_D = (178, 38, 48)
YELLOW = (255, 205, 74)
NOODLE = (255, 214, 110)
NOODLE_D = (240, 178, 66)
BROTH = (247, 168, 62)
EARTH_B = (52, 132, 220)
EARTH_D = (30, 92, 188)
LAND = (84, 196, 116)
LAND_D = (52, 164, 96)
TEAL = (64, 196, 196)


def background():
    for yy in range(CH):
        t = yy / CH
        rgb = tuple(int(NAVY_TOP[i] + (NAVY_BOT[i] - NAVY_TOP[i]) * t)
                    for i in range(3))
        i = yy * CW * 3
        buf[i:i + CW * 3] = bytes(rgb) * CW
    # deterministic stars (simple LCG)
    seed = 987654321
    def rnd():
        nonlocal seed
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        return seed / 0x7FFFFFFF
    for _ in range(260):
        x, y = rnd() * W, rnd() * H
        r = 1.2 + rnd() * 2.6
        c = (255, 255, 255) if rnd() > 0.3 else (190, 220, 255)
        circle(x, y, r, c)
    for x, y, r in ((120, 130, 13), (920, 110, 11), (70, 760, 10),
                    (960, 880, 12), (520, 80, 9)):
        star(x, y, r, (255, 240, 180))
    # station wall panels
    rounded_rect(-40, 928, 700, 160, 40, WALL)
    rounded_rect(700, 952, 380, 140, 40, WALL_D)
    for x in (60, 300, 540):
        circle(x, 966, 9, STEEL_D)
        circle(x, 966, 4, STEEL_L)


def window_and_earth():
    cx, cy, r = 712, 348, 302
    clip = [(cx, cy, r - 26)]
    # frame
    circle(cx, cy, r, STEEL_D)
    circle(cx, cy, r - 14, STEEL)
    circle(cx, cy, r - 26, (10, 18, 48))
    # stars inside window
    seed = 246813579
    def rnd():
        nonlocal seed
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        return seed / 0x7FFFFFFF
    for _ in range(90):
        a, rr = rnd() * 6.283, math.sqrt(rnd()) * (r - 40)
        circle(cx + rr * math.cos(a), cy + rr * math.sin(a),
               1.2 + rnd() * 2.2, (220, 235, 255), clip)
    # Earth, low in the window
    ex, ey, er = 806, 566, 292
    eclip = clip + [(ex, ey, er)]
    circle(ex, ey, er, EARTH_D, clip)
    circle(ex - 26, ey - 30, er - 18, EARTH_B, clip)
    # continents
    for (lx, ly, lrx, lry, c) in (
            (700, 430, 96, 58, LAND), (760, 500, 70, 88, LAND_D),
            (648, 520, 52, 40, LAND), (884, 420, 84, 52, LAND),
            (930, 520, 60, 74, LAND_D), (812, 612, 96, 46, LAND)):
        ellipse(lx, ly, lrx, lry, c, eclip)
    for (lx, ly, lrx, lry) in ((716, 452, 40, 24), (896, 448, 34, 20),
                               (770, 556, 30, 36)):
        ellipse(lx, ly, lrx, lry, LAND_D, eclip)
    # clouds: soft white swirls
    for (lx, ly, lrx, lry) in (
            (660, 470, 34, 30), (724, 392, 40, 26), (918, 392, 36, 28),
            (958, 560, 40, 34), (700, 612, 44, 30), (852, 470, 30, 24)):
        ellipse(lx, ly, lrx, lry, LAND, eclip)
    for (lx, ly, lrx, lry) in (
            (646, 408, 44, 15), (700, 420, 30, 12), (806, 392, 52, 16),
            (872, 404, 34, 12), (934, 478, 42, 14), (700, 584, 48, 15),
            (762, 596, 30, 11), (878, 606, 44, 14), (618, 492, 30, 11),
            (796, 478, 36, 12), (664, 524, 28, 10), (908, 540, 30, 11)):
        ellipse(lx, ly, lrx, lry, (245, 250, 255), eclip)
    for (lx, ly, lrx, lry) in ((742, 470, 34, 44), (906, 500, 30, 40),
                               (820, 430, 40, 26), (676, 556, 28, 24)):
        ellipse(lx, ly, lrx, lry, LAND_D, eclip)
    # atmosphere glow + crescent shade
    arc(ex, ey, er - 4, er - 4, 150, 330, 10, (150, 215, 255), clip)
    arc(cx, cy, r - 30, r - 30, 195, 320, 7, (120, 180, 240))
    # frame bolts + glass shine
    for i in range(12):
        a = math.radians(i * 30 + 15)
        bx, by = cx + (r - 7) * math.cos(a), cy + (r - 7) * math.sin(a)
        circle(bx, by, 7, STEEL_D)
        circle(bx - 2, by - 2, 2.6, STEEL_L)
    arc(cx, cy, r - 58, r - 58, 205, 262, 13, (190, 225, 255), clip)


def control_panel():
    rounded_rect(806, 726, 178, 118, 20, STEEL_D)
    rounded_rect(818, 738, 154, 94, 14, (34, 48, 84))
    rounded_rect(832, 752, 84, 44, 8, TEAL)
    thick_line([(840, 784), (856, 764), (870, 776), (884, 758), (904, 770)],
               5, (16, 90, 96))
    for i, c in enumerate((RED, YELLOW, LAND, (120, 190, 255))):
        circle(846 + i * 34, 816, 10, c)
        circle(843 + i * 34, 813, 3.4, WHITE)


def floating_bits():
    # narutomaki fish cake, top-left
    circle(150, 300, 34, WHITE)
    circle(150, 300, 27, (255, 226, 232))
    arc(150, 300, 17, 17, 0, 300, 8, PINK)
    arc(150, 300, 8, 8, 120, 430, 7, PINK)
    # spoon drifting bottom-left
    thick_line([(66, 836), (146, 776)], 13, STEEL)
    ellipse(172, 758, 34, 24, STEEL_L)
    ellipse(172, 758, 24, 15, STEEL)
    # a little floating heart
    circle(96, 176, 17, PINK)
    circle(126, 176, 17, PINK)
    polygon([(80, 184), (142, 184), (111, 226)], PINK)
    circle(90, 168, 5, WHITE)
    # little stars + a drifting screw
    star(258, 168, 20, YELLOW)
    star(90, 520, 15, (255, 240, 180))
    star(640, 880, 17, YELLOW)
    thick_line([(330, 905), (372, 878)], 12, STEEL)
    circle(382, 872, 15, STEEL_L)
    thick_line([(374, 864), (390, 880)], 5, STEEL_D)


def corgi():
    # backpack behind the suit
    rounded_rect(120, 470, 150, 270, 46, STEEL)
    rounded_rect(140, 496, 110, 90, 24, TEAL)
    circle(195, 640, 30, RED)
    circle(195, 640, 19, (255, 120, 120))
    thick_line([(250, 520), (330, 600), (352, 690)], 20, STEEL_D)
    thick_line([(250, 520), (330, 600), (352, 690)], 11, STEEL_L)

    # legs: short suit legs with boots, kicked out in zero-g
    thick_line([(330, 800), (268, 886)], 74, WHITE)
    thick_line([(492, 806), (566, 878)], 74, WHITE)
    ellipse(252, 902, 58, 36, RED)
    ellipse(252, 888, 58, 22, RED_D)
    ellipse(588, 894, 58, 36, RED)
    ellipse(588, 880, 58, 22, RED_D)
    ellipse(252, 918, 52, 15, (255, 224, 224))
    ellipse(238, 884, 26, 10, (255, 150, 150))
    ellipse(588, 910, 52, 15, (255, 224, 224))
    ellipse(574, 876, 26, 10, (255, 150, 150))

    # torso: big round white suit
    ellipse(408, 668, 196, 178, SUIT_SH)
    ellipse(400, 652, 192, 176, WHITE)
    # belly shading + belt
    arc(400, 652, 176, 160, 25, 155, 16, SUIT_SH)
    arc(400, 700, 168, 128, 18, 162, 26, TEAL)
    rounded_rect(376, 806, 52, 40, 10, YELLOW)
    rounded_rect(388, 816, 28, 20, 6, (214, 158, 40))
    # chest control panel
    rounded_rect(318, 632, 132, 100, 22, STEEL)
    rounded_rect(330, 644, 108, 76, 16, (44, 60, 100))
    for i, c in enumerate((RED, YELLOW, LAND)):
        circle(356 + i * 30, 668, 11, c)
        circle(353 + i * 30, 665, 3.6, WHITE)
    rounded_rect(344, 692, 80, 18, 9, TEAL)
    # mission patch: tiny planet + star
    circle(504, 680, 34, (44, 60, 120))
    arc(504, 680, 34, 34, 0, 360, 5, YELLOW)
    circle(496, 686, 15, EARTH_B)
    ellipse(492, 680, 8, 5, LAND)
    star(520, 664, 9, YELLOW)
    # flag patch stripes
    rounded_rect(232, 646, 70, 50, 10, (44, 60, 120))
    rounded_rect(238, 652, 58, 38, 8, RED)
    rect(238, 664, 58, 13, WHITE)
    rect(238, 677, 58, 13, TEAL)

    # left arm waving
    thick_line([(252, 612), (176, 540), (150, 452)], 66, WHITE)
    thick_line([(252, 612), (176, 540)], 66, SUIT_SH)
    thick_line([(176, 540), (150, 452)], 60, WHITE)
    circle(146, 436, 40, ORANGE)
    ellipse(146, 448, 26, 20, CREAM)
    for dx in (-22, 0, 22):
        thick_line([(146 + dx, 404), (146 + dx, 424)], 7, ORANGE_D)
    # right arm reaching toward the cup
    thick_line([(548, 630), (636, 664), (700, 640)], 66, WHITE)
    arc(548, 630, 34, 34, 40, 200, 12, SUIT_SH)

    # ---- head ----
    # ears first
    polygon([(252, 330), (248, 198), (356, 238)], ORANGE)
    polygon([(272, 304), (266, 232), (330, 252)], PINK)
    polygon([(520, 238), (548, 182), (540, 336)], ORANGE)
    polygon([(524, 252), (538, 220), (532, 304)], PINK)
    # face
    ellipse(398, 372, 172, 152, ORANGE)
    ellipse(398, 330, 150, 116, (244, 164, 84))
    # white blaze + muzzle
    ellipse(398, 300, 44, 84, CREAM)
    ellipse(398, 452, 118, 82, CREAM)
    ellipse(398, 478, 92, 56, WHITE)
    # cheeks / blush
    ellipse(282, 436, 40, 24, BLUSH)
    ellipse(514, 436, 40, 24, BLUSH)
    # eyes: happy shiny arcs with pupils
    for ex in (318, 478):
        ellipse(ex, 368, 27, 34, DARK)
        circle(ex - 9, 354, 10, WHITE)
        circle(ex + 10, 380, 5, WHITE)
    # brows
    arc(318, 330, 30, 18, 200, 330, 9, ORANGE_D)
    arc(478, 330, 30, 18, 210, 340, 9, ORANGE_D)
    # nose
    ellipse(398, 428, 34, 24, DARK)
    ellipse(386, 419, 12, 7, (120, 96, 92))
    # open happy mouth + tongue
    ellipse(398, 492, 52, 40, (146, 52, 58))
    ellipse(398, 512, 36, 26, PINK)
    thick_line([(398, 496), (398, 526)], 6, (232, 110, 130))
    arc(398, 462, 66, 44, 25, 155, 9, DARK)
    # little fang
    polygon([(360, 478), (376, 478), (368, 498)], WHITE)

    # ---- helmet bubble over the head ----
    arc(398, 364, 238, 238, 0, 360, 13, (170, 215, 250))
    arc(398, 364, 238, 238, 0, 360, 5, (225, 244, 255))
    # glass highlights
    arc(398, 364, 214, 214, 205, 262, 15, (235, 248, 255))
    arc(398, 364, 214, 214, 272, 296, 9, (235, 248, 255))
    circle(252, 222, 9, WHITE)
    # helmet collar ring at the neck
    arc(398, 560, 150, 62, 8, 172, 30, STEEL)
    arc(398, 560, 150, 62, 8, 172, 12, STEEL_L)
    circle(252, 560, 16, RED)
    circle(544, 560, 16, RED)


def ramen():
    # cup floating, tilted, to the right of the corgi
    # body
    polygon([(668, 560), (896, 516), (856, 752), (706, 776)], RED)
    polygon([(668, 560), (724, 552), (742, 770), (706, 776)], RED_D)
    # white band + label
    polygon([(682, 640), (880, 602), (868, 676), (694, 706)], WHITE)
    circle(808, 660, 37, YELLOW)
    star(808, 660, 24, RED)
    # rim + broth surface
    ellipse(782, 540, 118, 40, WHITE)
    ellipse(782, 540, 104, 32, BROTH)
    ellipse(782, 538, 88, 25, (255, 196, 92))
    # toppings on the surface
    circle(724, 534, 17, WHITE)
    arc(724, 534, 10, 10, 0, 310, 6, PINK)
    ellipse(838, 546, 24, 12, LAND)
    ellipse(792, 552, 20, 10, (255, 140, 90))
    circle(762, 526, 8, LAND_D)
    circle(812, 528, 7, LAND_D)

    # noodles lifting out of the cup, looping in zero-g toward the mouth
    def noodle(pts, w, c):
        thick_line(smooth(pts), w, c)
    for pts in (
            [(730, 536), (702, 452), (744, 382), (712, 302), (648, 268)],
            [(776, 528), (770, 434), (820, 358), (794, 274), (718, 240)],
            [(824, 534), (858, 450), (832, 374), (864, 302)],
            [(752, 532), (736, 440), (780, 368), (756, 292), (686, 252)]):
        noodle(pts, 13, NOODLE_D)
        noodle(pts, 8, NOODLE)
    # a loose strand drifting to the corgi's mouth
    mouth = [(648, 268), (584, 300), (544, 384), (504, 454), (454, 488)]
    noodle(mouth, 12, NOODLE_D)
    noodle(mouth, 7, NOODLE)
    top = [(718, 240), (648, 220), (596, 262)]
    noodle(top, 11, NOODLE_D)
    noodle(top, 6, NOODLE)
    # floating noodle curls
    arc(916, 420, 34, 34, 20, 330, 10, NOODLE)
    arc(916, 420, 19, 19, 140, 470, 9, NOODLE_D)
    arc(620, 150, 28, 28, 200, 520, 10, NOODLE)
    # steam wisps curling up in zero-g
    for sx in (700, 756, 812):
        arc(sx, 486, 16, 26, 300, 560, 7, (225, 240, 255))
    # broth droplets floating
    for (x, y, r) in ((660, 420, 11), (884, 330, 9), (596, 470, 8),
                      (928, 540, 10), (700, 180, 8), (560, 210, 7),
                      (842, 220, 8), (640, 560, 7)):
        circle(x, y, r, BROTH)
        circle(x - r * 0.35, y - r * 0.35, r * 0.32, (255, 230, 170))

    # chopsticks from the paw into the noodle bundle
    thick_line([(700, 640), (752, 470), (784, 348)], 13, (146, 92, 52))
    thick_line([(700, 640), (752, 470), (784, 348)], 6, (196, 138, 84))
    thick_line([(726, 654), (792, 486), (816, 366)], 13, (146, 92, 52))
    thick_line([(726, 654), (792, 486), (816, 366)], 6, (196, 138, 84))
    # paw gripping the sticks (drawn over them)
    circle(706, 644, 42, ORANGE)
    ellipse(706, 658, 28, 21, CREAM)
    for dx in (-20, 2, 24):
        thick_line([(706 + dx, 612), (706 + dx, 632)], 7, ORANGE_D)


def draw():
    background()
    window_and_earth()
    control_panel()
    floating_bits()
    corgi()
    ramen()


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
    return out


def encode_png(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    data = encode_png(downsample())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "entry.png"), "wb") as f:
            f.write(data)
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(data)


if __name__ == "__main__":
    main()
