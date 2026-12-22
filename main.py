#!/usr/bin/env python3
"""Original vector illustration: a cat cashier on the 3 a.m. shift.
Stdlib only. Renders at 2x supersampling, box-downsamples, hand-encodes PNG.
"""
import math, os, struct, zlib

S = 2                      # supersampling factor
W = H = 1024 * S
buf = bytearray(W * H * 3)

def C(hexs):
    return tuple(int(hexs[i:i+2], 16) for i in (0, 2, 4))

def blend(x, y, col, a):
    if 0 <= x < W and 0 <= y < H and a > 0:
        i = (y * W + x) * 3
        if a >= 1:
            buf[i], buf[i+1], buf[i+2] = col
        else:
            buf[i]   = int(buf[i]   + (col[0] - buf[i])   * a)
            buf[i+1] = int(buf[i+1] + (col[1] - buf[i+1]) * a)
            buf[i+2] = int(buf[i+2] + (col[2] - buf[i+2]) * a)

def rect(x0, y0, x1, y1, col, a=1.0):
    x0, y0, x1, y1 = int(x0*S), int(y0*S), int(x1*S), int(y1*S)
    for y in range(max(0, y0), min(H, y1)):
        base = y * W * 3
        for x in range(max(0, x0), min(W, x1)):
            i = base + x * 3
            if a >= 1:
                buf[i], buf[i+1], buf[i+2] = col
            else:
                buf[i] = int(buf[i] + (col[0]-buf[i])*a)
                buf[i+1] = int(buf[i+1] + (col[1]-buf[i+1])*a)
                buf[i+2] = int(buf[i+2] + (col[2]-buf[i+2])*a)

def ellipse(cx, cy, rx, ry, col, a=1.0, rot=0.0):
    cx, cy, rx, ry = cx*S, cy*S, rx*S, ry*S
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry) + 2
    for y in range(int(cy-ext), int(cy+ext)+1):
        for x in range(int(cx-ext), int(cx+ext)+1):
            dx, dy = x-cx, y-cy
            u = (dx*cr + dy*sr) / rx
            v = (-dx*sr + dy*cr) / ry
            d = u*u + v*v
            if d < 1.02:
                blend(x, y, col, a * min(1.0, max(0.0, (1.02-d)*28)))

def rrect(x0, y0, x1, y1, r, col, a=1.0):
    x0, y0, x1, y1, r = x0*S, y0*S, x1*S, y1*S, r*S
    for y in range(int(y0)-1, int(y1)+2):
        for x in range(int(x0)-1, int(x1)+2):
            qx = max(x0+r-x, 0, x-(x1-r))
            qy = max(y0+r-y, 0, y-(y1-r))
            d = math.hypot(qx, qy) - r
            if d < 1.5:
                blend(x, y, col, a * min(1.0, max(0.0, 0.5 - d/2)))

def poly(pts, col, a=1.0):
    pts = [(x*S, y*S) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys))+1):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]; x2, y2 = pts[(i+1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y-y1) * (x2-x1) / (y2-y1))
        nodes.sort()
        for i in range(0, len(nodes)-1, 2):
            for x in range(int(nodes[i]), int(nodes[i+1])+1):
                blend(x, y, col, a)

def line(x1, y1, x2, y2, w, col, a=1.0):
    x1, y1, x2, y2, w = x1*S, y1*S, x2*S, y2*S, w*S/2
    dx, dy = x2-x1, y2-y1
    L2 = dx*dx + dy*dy or 1
    for y in range(int(min(y1, y2)-w-2), int(max(y1, y2)+w+3)):
        for x in range(int(min(x1, x2)-w-2), int(max(x1, x2)+w+3)):
            t = max(0.0, min(1.0, ((x-x1)*dx + (y-y1)*dy) / L2))
            d = math.hypot(x-(x1+t*dx), y-(y1+t*dy)) - w
            if d < 1.5:
                blend(x, y, col, a * min(1.0, max(0.0, 0.5 - d/2)))

def arc(cx, cy, rx, ry, a0, a1, w, col, a=1.0, steps=90):
    prev = None
    for i in range(steps+1):
        t = a0 + (a1-a0) * i / steps
        p = (cx + rx*math.cos(t), cy + ry*math.sin(t))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col, a)
        prev = p

def text(txt, x, y, size, col, bold=3):
    # tiny 5x7 bitmap font for the few labels in the scene
    F = {
      'A':[14,17,17,31,17,17,17],'C':[14,17,16,16,16,17,14],
      'E':[31,16,16,30,16,16,31],'I':[14,4,4,4,4,4,14],
      'L':[16,16,16,16,16,16,31],'M':[17,27,21,21,17,17,17],
      'N':[17,25,21,19,17,17,17],'O':[14,17,17,17,17,17,14],
      'P':[30,17,17,30,16,16,16],'S':[15,16,16,14,1,1,30],
      'T':[31,4,4,4,4,4,4],'U':[17,17,17,17,17,17,14],
      'Z':[31,1,2,4,8,16,31],'3':[30,1,1,14,1,1,30],
      '9':[14,17,17,15,1,17,14],'5':[31,16,30,1,1,17,14],
      '0':[14,17,19,21,25,17,14],':':[0,4,0,0,0,4,0],
      '$':[4,15,20,14,5,30,4],'.':[0,0,0,0,0,12,12],
      ' ': [0,0,0,0,0,0,0]}
    u = size / 7.0
    for ch in txt.upper():
        glyph = F.get(ch, F[' '])
        for r, bits in enumerate(glyph):
            for c in range(5):
                if bits & (16 >> c):
                    rect(x + c*u, y + r*u, x + (c+1)*u + bold*0.3,
                         y + (r+1)*u + bold*0.3, col)
        x += 6 * u

# palette
INK   = C('26303e'); WALL1 = C('1d4e5f'); WALL2 = C('123140')
CREAM = C('fff3d6'); ORNG  = C('f2a154'); ORNGD = C('d97e36')
PINK  = C('f6a7a0'); TEAL  = C('1f9e8f'); TEALD = C('14776c')
RED   = C('e4574f'); YEL   = C('ffd166'); WOOD  = C('8a5a3b')
WOODD = C('6e452a'); NIGHT = C('16294f'); MOON  = C('ffe9a8')
WHITE = C('ffffff'); GREY  = C('c9d4dc'); DARK  = C('2b3442')

# ---- wall: vertical gradient + warm light pool ----
for y in range(1024):
    t = y / 1024
    col = tuple(int(WALL1[i] + (WALL2[i]-WALL1[i]) * t) for i in range(3))
    rect(0, y, 1024, y+1, col)
ellipse(470, 430, 520, 430, C('ffe6b0'), 0.10)
ellipse(470, 430, 380, 320, C('ffe6b0'), 0.08)

# ---- window, night outside (left) ----
rrect(38, 62, 352, 452, 18, C('0e2233'))
rrect(52, 76, 338, 438, 12, NIGHT)
ellipse(120, 300, 150, 90, C('1d3a6b'), 0.8)          # distant rooftops glow
poly([(52,438),(52,360),(130,330),(200,372),(270,338),(338,382),(338,438)], C('101f3d'))
for sx, sy, sr in [(90,120,4),(160,95,3),(300,110,4),(255,170,3),(80,210,3),
                   (320,230,3),(190,140,2),(120,180,2),(285,300,2)]:
    ellipse(sx, sy, sr, sr, WHITE, 0.9)
    line(sx-sr*2.4, sy, sx+sr*2.4, sy, 1.6, WHITE, 0.55)
    line(sx, sy-sr*2.4, sx, sy+sr*2.4, 1.6, WHITE, 0.55)
ellipse(272, 138, 40, 40, MOON)                        # crescent moon
ellipse(292, 126, 36, 36, NIGHT)
rect(188, 76, 202, 438, C('0e2233'))                   # mullions
rect(52, 248, 338, 262, C('0e2233'))
rrect(66, 392, 196, 430, 10, C('0b1a2c'), 0.85)
text('OPEN', 84, 400, 22, C('ff7d9c'))                 # neon sign
ellipse(131, 411, 78, 30, C('ff7d9c'), 0.12)

# ---- snack shelves (right) ----
rrect(668, 78, 992, 478, 14, C('173f4d'))
rrect(682, 92, 978, 464, 10, C('22586a'))
snack_cols = ['e4574f','ffd166','7bc96f','5aa9e6','f28bb4','f2994a','9b7ede','4fd1c5']
seed = 7
for row, sy in enumerate((128, 238, 348)):
    for i in range(6):
        seed = (seed * 37 + 11) % 997
        col = C(snack_cols[(seed + i + row*3) % len(snack_cols)])
        x = 700 + i * 46
        if (i + row) % 3 == 2:                          # bottle
            rrect(x+8, sy+18, x+30, sy+78, 7, col)
            rect(x+15, sy+2, x+23, sy+20, col)
            rect(x+13, sy-4, x+25, sy+4, CREAM)
            rrect(x+12, sy+42, x+26, sy+62, 3, CREAM, 0.9)
        else:                                           # packet
            rrect(x, sy+8, x+38, sy+78, 6, col)
            rect(x, sy+8, x+38, sy+20, CREAM, 0.85)
            ellipse(x+19, sy+50, 11, 11, CREAM, 0.9)
            ellipse(x+19, sy+50, 6, 6, col)
    rect(690, sy+78, 970, sy+90, WOODD)
    rect(690, sy+78, 970, sy+83, WOOD)

# ---- wall clock showing 3:00 ----
ellipse(512, 128, 62, 62, DARK)
ellipse(512, 128, 53, 53, CREAM)
for k in range(12):
    a = k * math.pi / 6
    line(512+44*math.sin(a), 128-44*math.cos(a),
         512+50*math.sin(a), 128-50*math.cos(a), 3, INK)
line(512, 128, 512, 92, 6, INK)                         # minute hand up
line(512, 128, 544, 128, 8, RED)                        # hour hand at 3
ellipse(512, 128, 7, 7, INK)

# two small hanging lamps flanking the clock
for lx in (392, 632):
    line(lx, 0, lx, 30, 4, DARK)
    poly([(lx-42,64),(lx+42,64),(lx+22,30),(lx-22,30)], C('f4b942'))
    ellipse(lx, 70, 62, 16, C('ffe6b0'), 0.30)

# ================= THE CAT =================
# tail curling out to the right, tip flicking by the register
arc(648, 640, 120, 92, -0.4, 2.5, 44, ORNGD)
arc(648, 640, 120, 92, -0.4, 2.5, 34, ORNG)
for ta in (0.25, 0.85, 1.45):
    tx, ty = 648+120*math.cos(ta), 640+92*math.sin(ta)
    line(tx-16, ty-6, tx+16, ty+6, 12, ORNGD, 0.85)
ellipse(762, 606, 30, 26, CREAM)                        # tail tip

# body in a teal uniform vest
ellipse(462, 660, 218, 190, ORNG)
poly([(306,548),(462,694),(618,548),(668,762),(256,762)], TEAL)
poly([(306,548),(462,694),(416,762),(256,762)], TEALD)
poly([(618,548),(462,694),(508,762),(668,762)], TEALD)
ellipse(462, 702, 54, 70, CREAM)                        # chest bib
for by in (668, 708, 746):
    ellipse(462, by, 8, 8, YEL)                        # buttons
rrect(498, 592, 586, 636, 8, CREAM)                     # name tag, clear of paw
rect(498, 592, 586, 606, RED)
text('MILO', 512, 610, 17, INK)

# ears (left one flopped with tiredness)
poly([(300,330),(322,168),(448,262)], ORNG)
poly([(322,300),(338,205),(420,262)], PINK)
poly([(624,330),(600,168),(478,262)], ORNG)
poly([(602,300),(586,205),(504,262)], PINK)
poly([(318,196),(322,168),(392,220)], ORNGD)            # flop fold shading

# head: big, round, exhausted
ellipse(462, 408, 218, 192, ORNG)
ellipse(462, 470, 150, 118, C('f7bd7f'))                # muzzle area lightening
ellipse(462, 512, 104, 72, CREAM)                       # chin / muzzle
# tabby stripes
for sx, sy, ex, ey in [(400,238,404,292),(462,226,462,286),(524,238,520,292),
                       (268,392,322,402),(272,452,326,448),
                       (656,392,602,402),(652,452,598,448)]:
    line(sx, sy, ex, ey, 15, ORNGD, 0.9)
# sleepy half-lidded eyes, looking sideways at the scanner
for ex in (376, 548):
    ellipse(ex, 416, 44, 40, WHITE)
    ellipse(ex-14, 424, 19, 23, INK)                    # pupil dragged left
    ellipse(ex-20, 414, 6, 7, WHITE)
    poly([(ex-48,378),(ex+48,378),(ex+44,420),(ex-44,420)], ORNG)   # heavy lid
    arc(ex, 416, 46, 42, math.pi*1.08, math.pi*1.92, 7, INK)        # lid line
    line(ex-40, 462, ex+40, 462, 5, ORNGD, 0.55)        # eye bag
# brows raised in weary resignation
line(330, 352, 414, 338, 9, ORNGD)
line(594, 352, 510, 338, 9, ORNGD)
# nose + flat unimpressed mouth
poly([(442,478),(482,478),(462,500)], C('e56b7a'))
line(462, 500, 462, 512, 5, INK)
arc(438, 500, 24, 16, 0.1*math.pi, 0.75*math.pi, 6, INK)   # small tired w mouth
arc(486, 500, 24, 16, 0.25*math.pi, 0.9*math.pi, 6, INK)
# whiskers drooping
for sgn in (-1, 1):
    for wy, droop in ((486, 26), (510, 44), (462, 8)):
        line(462+sgn*70, wy, 462+sgn*205, wy+droop, 4, WHITE, 0.85)
# blush
ellipse(316, 486, 34, 20, PINK, 0.55)
ellipse(608, 486, 34, 20, PINK, 0.55)

# little uniform cap perched high, ears still showing
arc(462, 292, 128, 82, math.pi*1.04, math.pi*1.96, 46, TEAL)
poly([(344,256),(580,256),(612,284),(312,284)], TEALD)  # brim
ellipse(462, 222, 24, 18, YEL)                          # cap badge
ellipse(462, 222, 12, 9, RED)

# sleepy Zzz drifting from the flopped ear, smooth strokes
def zed(x, y, s, col):
    line(x, y, x+s, y, s*0.20, col)
    line(x+s, y, x, y+s, s*0.20, col)
    line(x, y+s, x+s, y+s, s*0.20, col)
zed(252, 176, 30, C('9fd8cf'))
zed(216, 118, 42, C('9fd8cf'))
zed(164, 44, 56, C('9fd8cf'))

# ================= COUNTER =================
poly([(0,724),(1024,724),(1024,1024),(0,1024)], WOODD)
poly([(0,724),(1024,724),(1024,792),(0,792)], WOOD)
rect(0, 788, 1024, 800, C('5d3a22'))
for px in range(70, 1024, 150):                         # counter panels
    rrect(px, 836, px+104, 968, 12, C('7c4f30'))
    rrect(px+10, 846, px+94, 958, 9, C('845633'))
ellipse(470, 760, 430, 42, C('ffe6b0'), 0.14)           # light on counter top
# hanging sign on the counter front: fish, no words needed
line(430, 800, 430, 838, 5, DARK)
line(594, 800, 594, 838, 5, DARK)
rrect(392, 838, 632, 946, 16, C('173f4d'))
rrect(404, 850, 620, 934, 12, C('22586a'))
ellipse(492, 892, 62, 34, C('ffd166'))
poly([(546,892),(592,862),(592,922)], C('ffd166'))
ellipse(462, 882, 8, 8, INK)
arc(486, 892, 30, 24, -0.9, 0.9, 6, C('d97e36'))
for px, py in ((196, 884), (262, 922), (726, 896), (800, 934)):  # paw prints
    ellipse(px, py, 17, 14, C('5d3a22'), 0.8)
    for ox, oy in ((-20,-14), (-7,-20), (7,-20), (20,-14)):
        ellipse(px+ox, py+oy, 7, 9, C('5d3a22'), 0.8)

# ---- coffee cup, left, steam curling ----
rrect(96, 622, 196, 736, 14, CREAM)
poly([(96,660),(196,660),(188,736),(104,736)], C('e8d9bd'))
rect(92, 606, 200, 632, RED)
ellipse(146, 686, 30, 30, TEAL)
ellipse(146, 686, 18, 18, CREAM)
for sx, ph in ((126, 0.0), (164, 1.7)):                 # wavy steam
    prev = None
    for i in range(25):
        t = i / 24
        p = (sx + 13*math.sin(ph + t*5.2), 592 - t*74)
        if prev:
            line(prev[0], prev[1], p[0], p[1], 6, WHITE, 0.55*(1-t*0.6))
        prev = p

# ---- the joke: paw scanning its own tuna can ----
# scanner base
rrect(252, 688, 468, 746, 16, DARK)
rrect(272, 698, 448, 726, 10, C('39434f'))
ellipse(360, 712, 76, 13, RED, 0.95)                    # scanner glass glow
# tuna can on the glass, barcode facing out
rrect(296, 596, 424, 700, 10, C('b9c6cf'))
ellipse(360, 598, 64, 16, C('dbe5ec'))
ellipse(360, 598, 46, 10, C('aebfcc'))
rect(296, 628, 424, 680, C('5aa9e6'))
ellipse(338, 654, 24, 15, WHITE)                        # little fish on label
poly([(356,654),(376,640),(376,668)], WHITE)
ellipse(328, 649, 4, 4, INK)
for i, bw in enumerate((3, 6, 2, 5, 3, 7, 2, 4)):       # barcode
    rect(384 + i*4.6, 634, 384 + i*4.6 + bw*0.55, 674, INK)
# red scan beam fanning over the can
poly([(360,710),(304,604),(416,604)], RED, 0.18)
line(304, 630, 416, 630, 4, RED, 0.85)
# arm reaching from the vest, paw pressing the can down
line(322, 636, 306, 622, 64, ORNG)
ellipse(360, 588, 58, 40, ORNG)                         # paw flat on top of can
for tx in (326, 354, 382):
    line(tx, 562, tx, 586, 6, ORNGD, 0.8)               # toe lines
ellipse(360, 606, 22, 12, PINK, 0.9)                    # paw pad peeking

# other paw slumped on the counter, chin-rest energy
line(596, 668, 640, 712, 56, ORNG)
ellipse(652, 722, 50, 32, ORNG)
for tx in (626, 652, 678):
    line(tx, 702, tx, 720, 6, ORNGD, 0.8)

# ---- till / register, right ----
rrect(712, 648, 958, 748, 16, DARK)                     # base
for r in range(3):
    for c in range(6):
        rrect(736+c*34, 668+r*24, 736+c*34+26, 668+r*24+16, 4,
              C('39434f') if (r+c) % 4 else TEAL)
rrect(742, 470, 928, 656, 18, DARK)                     # screen housing
rrect(758, 486, 912, 612, 12, C('b8ecd9'))              # screen
ellipse(835, 486, 130, 60, WHITE, 0.18)
text('TUNA', 776, 510, 28, INK)
text('$0.99', 776, 552, 32, C('14776c'))
ellipse(888, 588, 16, 11, C('5aa9e6'))                  # fish icon on screen
poly([(900,588),(911,580),(911,596)], C('5aa9e6'))
ellipse(881, 584, 3, 3, WHITE)
rect(758, 612, 912, 640, C('39434f'))
ellipse(835, 626, 10, 8, YEL)
poly([(796,656),(874,656),(892,700),(778,700)], DARK)   # neck
# receipt curling out of the till, comically long, flat torn end
poly([(862,480),(918,480),(910,404),(920,344),(884,330),(868,368),
      (876,428)], CREAM)
ellipse(902, 338, 20, 13, C('e8d9bd'))                  # curled top edge
ellipse(902, 336, 12, 7, CREAM)
for ry in range(364, 464, 22):
    rect(884, ry, 906, ry+6, GREY)

# a lone snack packet waiting its turn, far right of counter
rrect(962, 648, 1012, 736, 8, C('f28bb4'))
rect(962, 648, 1012, 668, CREAM)
ellipse(987, 700, 15, 15, CREAM)

# floor shadow vignette
ellipse(512, 1050, 640, 120, C('000000'), 0.22)
for i in range(28):
    rect(0, i*2, 1024, i*2+2, C('000000'), 0.10*(1-i/28))

# ---- downsample 2x -> 1024 and encode PNG ----
out = bytearray(1024*1024*3)
for y in range(1024):
    r0 = (2*y) * W * 3
    r1 = (2*y+1) * W * 3
    o = y * 1024 * 3
    for x in range(1024):
        i0 = r0 + 6*x; i1 = r1 + 6*x
        out[o+3*x]   = (buf[i0]   + buf[i0+3] + buf[i1]   + buf[i1+3]) >> 2
        out[o+3*x+1] = (buf[i0+1] + buf[i0+4] + buf[i1+1] + buf[i1+4]) >> 2
        out[o+3*x+2] = (buf[i0+2] + buf[i0+5] + buf[i1+2] + buf[i1+5]) >> 2

raw = bytearray()
for y in range(1024):
    raw.append(0)
    raw += out[y*3072:(y+1)*3072]

def chunk(tag, data):
    c = struct.pack('>I', len(data)) + tag + data
    return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

png = (b'\x89PNG\r\n\x1a\n'
       + chunk(b'IHDR', struct.pack('>IIBBBBB', 1024, 1024, 8, 2, 0, 0, 0))
       + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
       + chunk(b'IEND', b''))

dest = '/output/entry.png'
try:
    os.makedirs('/output', exist_ok=True)
    with open(dest, 'wb') as f:
        f.write(png)
except OSError:
    dest = os.path.join('output', 'entry.png')
    os.makedirs('output', exist_ok=True)
    with open(dest, 'wb') as f:
        f.write(png)
print(dest, len(png))
