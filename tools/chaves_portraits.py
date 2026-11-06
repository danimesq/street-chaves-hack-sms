import _env  # noqa: F401
"""Author the eight 56x96 PLAYER SELECT / VS portraits for Street Chaves 2.

Layout matches the SF2' original: the top two tile rows carry the fighter's
name, the remaining ten rows are the bust.  Everything is drawn directly in
CRAM-bank-1 palette indices.

    0 dark blue (bg)   4 pale yellow   8 olive         12 dark red
    1 white            5 yellow        9 brown         13 maroon
    2 grey             6 pink          10 dark olive   14 light blue
    3 black            7 orange        11 red          15 blue
"""
import os
from PIL import Image, ImageDraw, ImageFont

BG, WHITE, GREY, BLACK = 0, 1, 2, 3
HI, YELLOW, SKIN, MID = 4, 5, 6, 7
OLIVE, BROWN, DOLIVE, RED = 8, 9, 10, 11
DRED, MAROON, LBLUE, BLUE = 12, 13, 14, 15

PW, PH = 56, 96
NAME_H = 16
CX = 28

FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    'assets', 'fonts', 'DejaVuSans-Bold.ttf')


# ---------------------------------------------------------------- name band
def fit_font(text, max_w, max_h, start=22, floor=7):
    for s in range(start, floor - 1, -1):
        f = ImageFont.truetype(FONT, s)
        b = f.getbbox(text)
        if (b[2] - b[0]) <= max_w and (b[3] - b[1]) <= max_h:
            return f
    return ImageFont.truetype(FONT, floor)


def draw_name(canvas, text):
    """Bold red name with a dark outline and a white top highlight."""
    f = fit_font(text, PW - 4, NAME_H - 3)
    pad = 20
    tmp = Image.new('L', (PW + pad * 2, NAME_H + pad * 2), 0)
    ImageDraw.Draw(tmp).text((PW // 2 + pad, NAME_H // 2 + pad), text,
                             font=f, fill=255, anchor='mm')
    core = tmp.point(lambda v: 255 if v > 100 else 0)
    ring = core.copy()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                ring = Image.composite(Image.new('L', ring.size, 255), ring,
                                       core.transform(ring.size, Image.AFFINE,
                                                      (1, 0, -dx, 0, 1, -dy)))
    px = canvas.load()
    rp, cp = ring.load(), core.load()
    for y in range(NAME_H):
        for x in range(PW):
            if rp[x + pad, y + pad]:
                px[x, y] = MAROON
    for y in range(NAME_H):
        for x in range(PW):
            if cp[x + pad, y + pad]:
                px[x, y] = YELLOW if y < NAME_H // 2 else RED
    return canvas


# ------------------------------------------------------------------ helpers
def new():
    im = Image.new('P', (PW, PH), BG)
    return im, ImageDraw.Draw(im)


def head(d, cx=CX, top=26, bot=76, hw=17, skin=SKIN, out=BROWN):
    d.ellipse([cx - hw, top, cx + hw, bot], fill=out)
    d.ellipse([cx - hw + 1, top + 1, cx + hw - 1, bot - 1], fill=skin)
    d.arc([cx - hw + 1, top + 1, cx + hw - 1, bot - 1], -65, 105, fill=MID)
    d.ellipse([cx - hw + 3, top + 3, cx + 2, top + hw + 2], fill=HI)


def eye(d, x, y, w=8, h=5, pupil=BLACK):
    d.rectangle([x, y, x + w, y + 1], fill=BROWN)
    d.rectangle([x + 1, y + 2, x + w - 1, y + h], fill=WHITE)
    d.ellipse([x + 2, y + 2, x + w - 3, y + h], fill=pupil)
    d.point((x + 3, y + 3), fill=WHITE)


def eyes(d, y, lx=13, rx=33, **kw):
    eye(d, lx, y, **kw)
    eye(d, rx, y, **kw)


def brow(d, y, col=BROWN, th=2):
    d.rectangle([12, y, 23, y + th], fill=col)
    d.rectangle([33, y, 44, y + th], fill=col)


def nose(d, y, h=10, cx=CX):
    d.polygon([(cx - 1, y), (cx - 4, y + h), (cx + 3, y + h)], fill=MID)
    d.polygon([(cx - 1, y), (cx - 2, y + h - 2), (cx + 1, y + h - 2)], fill=HI)
    d.rectangle([cx - 4, y + h, cx + 3, y + h + 1], fill=BROWN)


def mouth(d, y, x0=20, x1=36, col=MAROON, open_=False):
    if open_:
        d.ellipse([x0, y - 3, x1, y + 4], fill=col)
        d.rectangle([x0 + 3, y - 1, x1 - 3, y], fill=WHITE)
    else:
        d.rectangle([x0, y, x1, y + 1], fill=col)
        d.point((x0 - 1, y - 1), fill=MID)
        d.point((x1 + 1, y - 1), fill=MID)


def freckles(d, y, col=BROWN):
    for x in (13, 16, 11, 40, 43, 45):
        d.point((x, y + (x % 3)), fill=col)
        d.point((x, y + 3 + (x % 2)), fill=col)


# ------------------------------------------------------------------- busts
def bust_chaves(d):
    d.rectangle([2, 80, 53, 95], fill=WHITE)                   # striped shirt
    for x in range(3, 54, 8):
        d.rectangle([x, 80, x + 3, 95], fill=OLIVE)
    d.rectangle([13, 80, 17, 95], fill=RED)                    # suspenders
    d.rectangle([38, 80, 42, 95], fill=RED)
    d.rectangle([22, 72, 33, 84], fill=MID)                    # neck
    head(d, CX, 28, 80, 17)
    d.polygon([(7, 38), (7, 26), (14, 18), (28, 15), (42, 18), (49, 26), (49, 38)],
              fill=DOLIVE)
    d.polygon([(9, 36), (9, 27), (15, 20), (28, 17), (41, 20), (47, 27), (47, 36)],
              fill=BROWN)
    d.polygon([(14, 29), (18, 22), (28, 19), (36, 22), (39, 28)], fill=MID)
    d.rectangle([7, 34, 49, 38], fill=DOLIVE)
    d.rectangle([7, 34, 49, 35], fill=MAROON)
    d.polygon([(7, 37), (4, 54), (11, 58), (14, 39)], fill=DOLIVE)   # ear flaps
    d.polygon([(49, 37), (52, 54), (45, 58), (42, 39)], fill=DOLIVE)
    d.polygon([(7, 39), (6, 52), (10, 55), (12, 40)], fill=BROWN)
    d.polygon([(49, 39), (50, 52), (46, 55), (44, 40)], fill=BROWN)
    brow(d, 43, BROWN)
    eyes(d, 47)
    nose(d, 55, 9)
    mouth(d, 70)
    freckles(d, 60)


def bust_quico(d):
    d.rectangle([0, 80, 55, 95], fill=BLUE)
    d.polygon([(14, 80), (28, 95), (42, 80)], fill=WHITE)
    d.polygon([(19, 80), (28, 92), (37, 80)], fill=LBLUE)
    d.rectangle([22, 72, 33, 84], fill=MID)
    head(d, CX, 24, 78, 18)
    d.ellipse([1, 46, 54, 86], fill=BROWN)                     # the cheeks
    d.ellipse([2, 46, 53, 84], fill=SKIN)
    d.arc([2, 46, 53, 84], 15, 165, fill=MID)
    d.ellipse([6, 52, 20, 66], fill=HI)
    d.ellipse([35, 52, 49, 66], fill=HI)
    d.polygon([(8, 36), (8, 24), (16, 15), (28, 12), (40, 15), (48, 24), (48, 36)],
              fill=OLIVE)
    d.polygon([(10, 34), (10, 24), (17, 17), (28, 14), (39, 17), (46, 24), (46, 34)],
              fill=YELLOW)
    d.polygon([(16, 26), (20, 18), (28, 16), (35, 19)], fill=HI)
    for x in range(12, 46, 5):
        d.line([x, 30, x - 2, 37], fill=OLIVE)
    brow(d, 40, OLIVE)
    eyes(d, 44)
    nose(d, 52, 8)
    mouth(d, 68, 21, 35, open_=True)


def bust_chiquinha(d):
    d.rectangle([1, 80, 54, 95], fill=RED)
    d.polygon([(18, 80), (28, 95), (38, 80)], fill=WHITE)
    d.rectangle([22, 72, 33, 84], fill=MID)
    head(d, CX, 28, 80, 17)
    d.ellipse([0, 48, 13, 76], fill=DOLIVE)                    # pigtails
    d.ellipse([42, 48, 55, 76], fill=DOLIVE)
    d.ellipse([2, 51, 11, 71], fill=BROWN)
    d.ellipse([44, 51, 53, 71], fill=BROWN)
    d.polygon([(9, 40), (9, 26), (16, 17), (28, 14), (40, 17), (47, 26), (47, 40)],
              fill=DOLIVE)
    d.polygon([(11, 36), (11, 26), (17, 19), (28, 16), (39, 19), (45, 26), (45, 36)],
              fill=BROWN)
    d.polygon([(16, 27), (21, 19), (30, 18), (38, 22)], fill=DOLIVE)
    d.rectangle([9, 36, 15, 48], fill=BROWN)
    d.rectangle([41, 36, 47, 48], fill=BROWN)
    d.rectangle([0, 40, 12, 50], fill=RED)                     # bows
    d.rectangle([44, 40, 55, 50], fill=RED)
    d.rectangle([2, 42, 10, 48], fill=DRED)
    d.rectangle([46, 42, 53, 48], fill=DRED)
    d.ellipse([4, 43, 8, 47], fill=WHITE)
    d.ellipse([48, 43, 52, 47], fill=WHITE)
    brow(d, 43, DOLIVE)
    eyes(d, 47)
    nose(d, 55, 9)
    mouth(d, 70, 22, 34)
    freckles(d, 60)


def bust_madruga(d):
    d.rectangle([0, 80, 55, 95], fill=BLUE)
    d.polygon([(18, 80), (28, 92), (38, 80)], fill=LBLUE)
    d.rectangle([22, 72, 33, 84], fill=MID)
    head(d, CX, 30, 82, 17)
    d.ellipse([12, 56, 44, 86], fill=GREY)                     # stubble
    d.ellipse([12, 52, 44, 74], fill=SKIN)
    d.polygon([(9, 34), (9, 24), (17, 16), (30, 14), (43, 18), (46, 26), (46, 34)],
              fill=GREY)
    d.polygon([(14, 28), (20, 19), (30, 17), (39, 21), (41, 27)], fill=WHITE)
    d.polygon([(7, 34), (48, 34), (51, 40), (4, 40)], fill=DOLIVE)
    d.rectangle([4, 39, 51, 40], fill=MAROON)
    brow(d, 45, DOLIVE, th=2)
    eyes(d, 49)
    d.polygon([(27, 56), (22, 70), (33, 70)], fill=MID)        # big nose
    d.polygon([(27, 57), (25, 67), (29, 67)], fill=HI)
    d.rectangle([22, 70, 33, 72], fill=BROWN)
    d.rectangle([20, 78, 36, 79], fill=BLACK)


def bust_barriga(d):
    d.rectangle([0, 78, 55, 95], fill=BROWN)
    d.polygon([(16, 78), (28, 95), (40, 78)], fill=WHITE)
    d.rectangle([25, 82, 31, 95], fill=DRED)
    d.rectangle([20, 70, 35, 82], fill=MID)
    head(d, CX, 16, 80, 20)
    d.ellipse([11, 19, 45, 46], fill=HI)                       # bald dome
    d.arc([9, 17, 47, 50], 200, 340, fill=MID)
    d.ellipse([5, 44, 15, 62], fill=GREY)                      # side hair
    d.ellipse([41, 44, 51, 62], fill=GREY)
    d.ellipse([6, 46, 13, 59], fill=DOLIVE)
    d.ellipse([43, 46, 50, 59], fill=DOLIVE)
    brow(d, 44, DOLIVE, th=2)
    eyes(d, 48)
    nose(d, 55, 9)
    d.rectangle([14, 66, 42, 71], fill=DOLIVE)                 # moustache
    d.rectangle([16, 66, 40, 69], fill=BLACK)
    d.rectangle([22, 76, 34, 77], fill=MAROON)
    d.ellipse([6, 62, 18, 80], fill=MID)                       # jowls
    d.ellipse([38, 62, 50, 80], fill=MID)


def bust_girafales(d):
    d.rectangle([0, 84, 55, 95], fill=BROWN)
    d.polygon([(18, 84), (28, 95), (38, 84)], fill=WHITE)
    d.rectangle([25, 87, 31, 95], fill=RED)
    d.rectangle([22, 74, 33, 88], fill=MID)
    head(d, CX, 22, 84, 15)
    d.polygon([(12, 32), (12, 20), (19, 12), (30, 10), (42, 14), (45, 22), (45, 32)],
              fill=DRED)
    d.polygon([(14, 30), (15, 18), (24, 13), (36, 16), (43, 23), (43, 30)], fill=RED)
    d.polygon([(22, 22), (27, 15), (35, 18), (33, 24)], fill=MID)
    for hx in (17, 23, 29, 35, 41):
        d.line([hx, 14, hx - 3, 30], fill=DRED)
    d.polygon([(12, 28), (12, 46), (17, 46), (17, 32)], fill=DRED)     # sideburns
    d.polygon([(45, 28), (45, 46), (40, 46), (40, 32)], fill=DRED)
    brow(d, 40, DRED, th=2)
    eyes(d, 44, lx=14, rx=32, w=7)
    nose(d, 52, 11)
    d.rectangle([11, 68, 45, 74], fill=DRED)                   # big moustache
    d.rectangle([13, 68, 43, 72], fill=RED)
    d.polygon([(11, 74), (16, 67), (16, 74)], fill=DRED)
    d.polygon([(45, 74), (40, 67), (40, 74)], fill=DRED)
    d.rectangle([22, 79, 34, 80], fill=MAROON)


def bust_nhonho(d):
    d.rectangle([0, 80, 55, 95], fill=WHITE)
    d.polygon([(16, 82), (28, 89), (16, 95)], fill=RED)
    d.polygon([(40, 82), (28, 89), (40, 95)], fill=RED)
    d.rectangle([25, 86, 31, 93], fill=DRED)
    d.rectangle([20, 72, 35, 84], fill=MID)
    head(d, CX, 18, 82, 20)
    d.ellipse([4, 54, 22, 80], fill=MID)                       # chubby cheeks
    d.ellipse([34, 54, 52, 80], fill=MID)
    d.ellipse([5, 54, 21, 78], fill=SKIN)
    d.ellipse([35, 54, 51, 78], fill=SKIN)
    d.polygon([(7, 36), (7, 22), (15, 13), (28, 10), (41, 13), (49, 22), (49, 36)],
              fill=BLACK)
    d.polygon([(13, 26), (18, 16), (28, 14), (37, 17), (42, 25)], fill=MAROON)
    d.rectangle([7, 34, 49, 39], fill=BLACK)
    d.rectangle([7, 38, 49, 39], fill=MAROON)
    brow(d, 44, MAROON, th=2)
    eyes(d, 48)
    nose(d, 56, 9)
    mouth(d, 72, 21, 35, open_=True)


def bust_florinda(d):
    d.rectangle([0, 84, 55, 95], fill=SKIN)
    d.rectangle([0, 80, 55, 85], fill=WHITE)
    for x in range(14, 44, 6):
        d.ellipse([x, 87, x + 3, 90], fill=WHITE)
    d.rectangle([22, 74, 33, 86], fill=MID)
    head(d, CX, 28, 82, 15)
    d.polygon([(8, 40), (6, 20), (15, 6), (28, 2), (41, 6), (50, 20), (48, 40)],
              fill=OLIVE)
    d.polygon([(10, 38), (9, 21), (17, 9), (28, 5), (39, 9), (47, 21), (46, 38)],
              fill=YELLOW)
    d.polygon([(17, 24), (22, 11), (32, 10), (40, 16)], fill=HI)
    d.polygon([(8, 32), (8, 58), (14, 62), (14, 38)], fill=YELLOW)
    d.polygon([(48, 32), (48, 58), (42, 62), (42, 38)], fill=YELLOW)
    d.line([8, 56, 13, 62], fill=OLIVE)
    d.line([48, 56, 43, 62], fill=OLIVE)
    brow(d, 43, OLIVE)
    eyes(d, 47, lx=14, rx=32, w=7)
    nose(d, 55, 9)
    mouth(d, 70, 22, 34, col=RED)
    d.point((20, 69), fill=DRED)
    d.point((36, 69), fill=DRED)


BUSTS = [bust_chaves, bust_quico, bust_chiquinha, bust_madruga,
         bust_barriga, bust_girafales, bust_nhonho, bust_florinda]
NAMES = ['CHAVES', 'QUICO', 'CHIQUINHA', 'MADRUGA',
         'BARRIGA', 'GIRAFALES', 'NHONHO', 'FLORINDA']


def make(slot):
    im, d = new()
    BUSTS[slot](d)
    draw_name(im, NAMES[slot])
    return im


def build_all():
    return [make(i) for i in range(8)]
