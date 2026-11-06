import _env  # noqa: F401
"""Author the 8 PLAYER SELECT faces for Street Chaves 2 (SMS).

Each face is 24x32 pixels drawn directly in CRAM-bank-1 palette indices, so
nothing is lost to quantisation.  Palette (select screen, bank 1):

    0 dark blue (bg)   4 pale yellow   8 olive         12 dark red
    1 white            5 yellow        9 brown         13 maroon
    2 grey             6 pink          10 dark olive   14 light blue
    3 black            7 orange        11 red          15 blue

Skin ramp used throughout:  4 highlight -> 6 base -> 7 mid -> 9 deep/outline.
"""
from PIL import Image, ImageDraw

BG, WHITE, GREY, BLACK = 0, 1, 2, 3
HI, YELLOW, SKIN, MID = 4, 5, 6, 7
OLIVE, BROWN, DOLIVE, RED = 8, 9, 10, 11
DRED, MAROON, LBLUE, BLUE = 12, 13, 14, 15

ORANGE_HAIR = 7
W, H = 24, 32

# canonical feature geometry
EYE_Y = 16
LEX, REX = 8, 14       # left/right eye x start (4 px wide each)
NOSE_X, NOSE_Y = 11, 19
MOUTH_Y = 23


def new():
    im = Image.new('P', (W, H), BG)
    return im, ImageDraw.Draw(im)


def px_of(im):
    return im.load()


def head(d, cx=12, top=5, bot=28, hw=8, skin=SKIN, out=BROWN, mid=MID, hi=HI):
    """Rounded head: thin outline, skin body, soft right-side shadow."""
    d.ellipse([cx - hw, top, cx + hw - 1, bot], fill=out)
    d.rectangle([cx - hw, top + 5, cx + hw - 1, bot - 6], fill=out)
    d.ellipse([cx - hw + 1, top + 1, cx + hw - 2, bot - 1], fill=skin)
    d.rectangle([cx - hw + 1, top + 5, cx + hw - 2, bot - 6], fill=skin)
    # 1px shadow hugging the right/lower edge only
    d.arc([cx - hw + 1, top + 1, cx + hw - 2, bot - 1], -60, 110, fill=mid)
    d.ellipse([cx - hw + 2, top + 2, cx + 1, top + 10], fill=hi)


def eye(d, x, y, sclera=WHITE, pupil=BLACK, lash=BROWN):
    """Small 3x2 eye: white sclera, 1px pupil, soft brown lash above."""
    d.rectangle([x, y, x + 2, y], fill=lash)
    d.rectangle([x, y + 1, x + 2, y + 1], fill=sclera)
    d.point((x + 1, y + 1), fill=pupil)


def eyes(d, y=EYE_Y, **kw):
    eye(d, LEX, y, **kw)
    eye(d, REX, y, **kw)


def brows(d, y, col=BROWN, th=1):
    d.rectangle([LEX - 1, y, LEX + 2, y + th - 1], fill=col)
    d.rectangle([REX + 1, y, REX + 4, y + th - 1], fill=col)


def nose(d, x=NOSE_X, y=NOSE_Y, h=3, col=MID, sh=BROWN, tip=HI):
    d.rectangle([x, y, x + 1, y + h - 1], fill=col)
    d.rectangle([x + 2, y + h - 2, x + 2, y + h - 1], fill=sh)
    d.point((x, y + h - 1), fill=tip)


def mouth(d, y=MOUTH_Y, x0=9, x1=14, col=MAROON, open_=False, teeth=WHITE):
    if open_:
        d.ellipse([x0, y - 1, x1, y + 2], fill=col)
        d.rectangle([x0 + 1, y, x1 - 1, y], fill=teeth)
    else:
        d.rectangle([x0, y, x1, y], fill=col)
        d.point((x0 - 1, y - 1), fill=MID)
        d.point((x1 + 1, y - 1), fill=MID)


def freckles(im, col=BROWN):
    p = im.load()
    for x, y in [(6, 19), (5, 20), (7, 21), (17, 19), (18, 20), (16, 21)]:
        p[x, y] = col


def neck(d, x0=10, x1=14, y0=26, y1=30, col=MID, sh=BROWN):
    d.rectangle([x0, y0, x1, y1], fill=col)
    d.rectangle([x0, y0, x1, y0], fill=sh)


# --------------------------------------------------------------------------
def chaves():
    """Brown cap with ear flaps, freckles, striped shirt, red suspenders."""
    im, d = new()
    neck(d, 10, 14, 24, 28)
    d.rectangle([1, 27, 22, 31], fill=WHITE)             # striped shirt
    for x in range(2, 22, 4):
        d.rectangle([x, 27, x + 1, 31], fill=OLIVE)
    d.rectangle([6, 27, 7, 31], fill=RED)                # suspenders
    d.rectangle([16, 27, 17, 31], fill=RED)
    head(d, 12, 7, 26, 8)
    d.polygon([(3, 13), (3, 8), (6, 4), (12, 3), (18, 4), (20, 8), (20, 13)],
              fill=DOLIVE)
    d.polygon([(4, 12), (4, 8), (7, 5), (12, 4), (17, 5), (19, 8), (19, 12)],
              fill=BROWN)
    d.polygon([(6, 9), (8, 6), (12, 5), (15, 6), (16, 9)], fill=MID)
    d.rectangle([3, 11, 20, 12], fill=DOLIVE)
    d.line([3, 11, 20, 11], fill=MAROON)
    d.polygon([(3, 12), (2, 18), (5, 20), (6, 13)], fill=DOLIVE)
    d.polygon([(20, 12), (21, 18), (18, 20), (17, 13)], fill=DOLIVE)
    d.polygon([(3, 13), (3, 17), (5, 18), (5, 14)], fill=BROWN)
    d.polygon([(20, 13), (20, 17), (18, 18), (18, 14)], fill=BROWN)
    brows(d, 14, BROWN)
    eyes(d, 16)
    nose(d, 11, 18, 3)
    mouth(d, 22, 10, 14)
    freckles(im)
    return im


def quico():
    """Blonde, enormous cheeks, blue sailor suit with white collar."""
    im, d = new()
    neck(d, 10, 14, 24, 28)
    d.rectangle([0, 27, 23, 31], fill=BLUE)
    d.polygon([(6, 27), (12, 31), (18, 27)], fill=WHITE)
    d.polygon([(8, 27), (12, 30), (16, 27)], fill=LBLUE)
    head(d, 12, 5, 26, 8)
    # one continuous cheek mass so nothing floats off the silhouette
    d.ellipse([1, 15, 22, 27], fill=BROWN)
    d.ellipse([1, 15, 22, 26], fill=SKIN)
    d.rectangle([4, 15, 19, 25], fill=SKIN)
    d.arc([1, 15, 22, 26], 10, 170, fill=MID)
    d.ellipse([2, 18, 6, 22], fill=HI)                   # cheek shine
    d.ellipse([17, 18, 21, 22], fill=HI)
    d.polygon([(4, 12), (4, 6), (8, 2), (12, 1), (16, 2), (19, 6), (19, 12)],
              fill=OLIVE)
    d.polygon([(5, 11), (5, 6), (8, 3), (12, 2), (16, 3), (18, 6), (18, 11)],
              fill=YELLOW)
    d.polygon([(7, 8), (9, 4), (12, 3), (15, 5)], fill=HI)
    for x in range(6, 19, 3):
        d.line([x, 10, x - 1, 12], fill=OLIVE)
    brows(d, 13, OLIVE)
    eyes(d, 15)
    nose(d, 11, 17, 3)
    mouth(d, 21, 10, 14, open_=True)
    return im


def chiquinha():
    """Dark hair, low pigtails with red bows, freckles, red dress."""
    im, d = new()
    neck(d, 10, 14, 24, 28)
    d.rectangle([1, 27, 22, 31], fill=RED)
    d.polygon([(8, 27), (12, 31), (16, 27)], fill=WHITE)
    head(d, 12, 6, 26, 8)
    d.ellipse([1, 17, 5, 25], fill=DOLIVE)               # pigtails, low
    d.ellipse([18, 17, 22, 25], fill=DOLIVE)
    d.ellipse([2, 18, 4, 23], fill=BROWN)
    d.ellipse([19, 18, 21, 23], fill=BROWN)
    d.polygon([(4, 13), (4, 7), (7, 3), (12, 2), (17, 3), (19, 7), (19, 13)],
              fill=DOLIVE)
    d.polygon([(5, 11), (5, 7), (8, 4), (12, 3), (16, 4), (18, 7), (18, 11)],
              fill=BROWN)
    d.polygon([(7, 8), (9, 5), (13, 5), (16, 7)], fill=DOLIVE)
    d.rectangle([4, 11, 6, 16], fill=BROWN)
    d.rectangle([17, 11, 19, 16], fill=BROWN)
    d.rectangle([1, 13, 5, 16], fill=RED)                # bows
    d.rectangle([18, 13, 22, 16], fill=RED)
    d.rectangle([2, 14, 4, 15], fill=DRED)
    d.rectangle([19, 14, 21, 15], fill=DRED)
    d.point((3, 14), fill=WHITE)
    d.point((20, 14), fill=WHITE)
    brows(d, 14, DOLIVE)
    eyes(d, 16)
    nose(d, 11, 18, 3)
    mouth(d, 22, 10, 13)
    freckles(im)
    return im


def madruga():
    """Grey flat cap, heavy stubble, big nose, blue sweater."""
    im, d = new()
    neck(d, 10, 14, 24, 28)
    d.rectangle([0, 27, 23, 31], fill=BLUE)
    d.polygon([(8, 27), (12, 30), (16, 27)], fill=LBLUE)
    head(d, 12, 7, 27, 8)
    d.ellipse([5, 19, 18, 28], fill=GREY)                # stubble
    d.ellipse([5, 18, 18, 24], fill=SKIN)
    d.polygon([(4, 12), (4, 8), (7, 4), (13, 3), (18, 5), (19, 9), (19, 12)],
              fill=GREY)
    d.polygon([(6, 10), (8, 5), (13, 4), (17, 6), (17, 9)], fill=WHITE)
    d.polygon([(3, 12), (20, 12), (21, 14), (2, 14)], fill=DOLIVE)
    d.line([2, 14, 21, 14], fill=MAROON)
    brows(d, 16, DOLIVE, th=1)
    eyes(d, 18)
    d.rectangle([11, 20, 12, 23], fill=MID)              # big nose
    d.point((13, 23), fill=BROWN)
    d.point((11, 23), fill=HI)
    d.rectangle([9, 26, 14, 26], fill=MAROON)
    return im


def florinda():
    """Tall blonde bouffant, pearl necklace, pink dress."""
    im, d = new()
    neck(d, 10, 14, 24, 28)
    d.rectangle([0, 28, 23, 31], fill=SKIN)
    d.rectangle([0, 27, 23, 28], fill=WHITE)
    for x in range(6, 19, 3):
        d.point((x, 29), fill=WHITE)
    head(d, 12, 7, 26, 7)
    d.polygon([(4, 14), (3, 7), (7, 1), (12, 0), (17, 1), (21, 7), (20, 14)],
              fill=OLIVE)
    d.polygon([(5, 13), (5, 7), (8, 2), (12, 1), (16, 2), (19, 7), (19, 13)],
              fill=YELLOW)
    d.polygon([(7, 9), (9, 3), (13, 3), (16, 5)], fill=HI)
    d.polygon([(4, 11), (4, 19), (6, 21), (6, 13)], fill=YELLOW)
    d.polygon([(19, 11), (19, 19), (17, 21), (17, 13)], fill=YELLOW)
    d.line([4, 18, 6, 21], fill=OLIVE)
    d.line([19, 18, 17, 21], fill=OLIVE)
    brows(d, 14, OLIVE)
    eyes(d, 16)
    nose(d, 11, 18, 3)
    mouth(d, 22, 10, 13, col=RED)
    d.point((9, 22), fill=DRED)
    d.point((14, 22), fill=DRED)
    return im


def barriga():
    """Bald on top, hair low at the sides, thick moustache, tan suit."""
    im, d = new()
    neck(d, 9, 15, 23, 27)
    d.rectangle([0, 26, 23, 31], fill=BROWN)
    d.polygon([(7, 26), (12, 31), (17, 26)], fill=WHITE)
    d.rectangle([11, 27, 13, 31], fill=DRED)
    head(d, 12, 3, 27, 9)
    d.ellipse([5, 5, 18, 15], fill=HI)                   # bald dome
    d.arc([4, 4, 19, 16], 200, 340, fill=MID)
    d.ellipse([3, 15, 6, 20], fill=GREY)                 # small tufts
    d.ellipse([17, 15, 20, 20], fill=GREY)
    d.ellipse([3, 16, 5, 19], fill=DOLIVE)
    d.ellipse([18, 16, 20, 19], fill=DOLIVE)
    brows(d, 15, DOLIVE, th=1)
    eyes(d, 17)
    nose(d, 11, 19, 3)
    d.rectangle([7, 22, 16, 23], fill=DOLIVE)            # moustache
    d.rectangle([8, 22, 15, 22], fill=BLACK)
    d.rectangle([10, 25, 13, 25], fill=MAROON)
    return im


def girafales():
    """Long head, red hair and moustache, brown suit, red tie."""
    im, d = new()
    neck(d, 10, 14, 25, 29)
    d.rectangle([0, 28, 23, 31], fill=BROWN)
    d.polygon([(8, 28), (12, 31), (16, 28)], fill=WHITE)
    d.rectangle([11, 29, 13, 31], fill=RED)
    head(d, 12, 4, 28, 7)
    d.polygon([(5, 10), (5, 6), (8, 2), (13, 2), (18, 5), (19, 10)], fill=DRED)
    d.polygon([(6, 9), (7, 4), (12, 3), (16, 4), (18, 8)], fill=RED)
    d.polygon([(9, 6), (11, 4), (14, 5), (13, 7)], fill=ORANGE_HAIR)
    for hx in (7, 10, 13, 16):                           # strand breaks
        d.line([hx, 4, hx - 1, 9], fill=DRED)
    d.polygon([(5, 9), (5, 15), (7, 15), (7, 10)], fill=DRED)   # sideburns
    d.polygon([(19, 9), (19, 15), (17, 15), (17, 10)], fill=DRED)
    d.line([5, 8, 8, 5], fill=RED)
    d.line([19, 8, 16, 5], fill=RED)
    brows(d, 14, DRED, th=1)
    eyes(d, 16)
    nose(d, 11, 18, 4)
    d.rectangle([6, 23, 17, 24], fill=DRED)              # big moustache
    d.rectangle([7, 23, 16, 23], fill=RED)
    d.point((6, 22), fill=DRED)
    d.point((17, 22), fill=DRED)
    d.rectangle([10, 26, 13, 26], fill=MAROON)
    return im


def nhonho():
    """Very round kid, dark bowl cut, white shirt, red bow tie."""
    im, d = new()
    neck(d, 9, 15, 24, 28)
    d.rectangle([0, 27, 23, 31], fill=WHITE)
    d.polygon([(8, 28), (12, 30), (8, 31)], fill=RED)
    d.polygon([(16, 28), (12, 30), (16, 31)], fill=RED)
    d.rectangle([11, 29, 13, 31], fill=DRED)
    head(d, 12, 4, 27, 9)
    d.ellipse([3, 20, 8, 26], fill=MID)                  # chubby cheeks
    d.ellipse([15, 20, 20, 26], fill=MID)
    d.ellipse([3, 20, 7, 25], fill=SKIN)
    d.ellipse([16, 20, 20, 25], fill=SKIN)
    d.polygon([(3, 13), (3, 7), (7, 2), (12, 1), (17, 2), (20, 7), (20, 13)],
              fill=BLACK)
    d.polygon([(5, 10), (8, 4), (12, 3), (16, 5), (17, 9)], fill=MAROON)
    d.rectangle([3, 12, 20, 13], fill=BLACK)
    d.line([3, 13, 20, 13], fill=MAROON)
    brows(d, 15, MAROON)
    eyes(d, 17)
    nose(d, 11, 19, 3)
    mouth(d, 23, 10, 14, open_=True)
    return im


BUILDERS = [chaves, quico, chiquinha, madruga,
            barriga, girafales, nhonho, florinda]
NAMES = ['CHAVES', 'QUICO', 'CHIQUINHA', 'MADRUGA',
         'BARRIGA', 'GIRAFALES', 'NHONHO', 'FLORINDA']


def build_all():
    """-> list of 8 index-matrices (32 rows x 24 cols)"""
    out = []
    for f in BUILDERS:
        im = f()
        p = im.load()
        out.append([[p[x, y] for x in range(W)] for y in range(H)])
    return out
