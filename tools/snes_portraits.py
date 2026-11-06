import _env  # noqa: F401
"""The eight real 56x80 select-screen portraits, extracted from the SNES ROM.

They were captured by running the SNES ROM itself under a headless LakeSnes
build (`emu/snestrace`), walking the cursor across the PLAYER SELECT grid and
dumping the framebuffer at every stop.  The portrait sits at screen (8,144)
and is exactly 56x80 -- the same width as the Master System bust and exactly
the height of its art area below the two-tile name band.

This module only holds the colour translation from the SNES portrait palette
to the 16 colours of SMS CRAM bank 1.  Nearest-RGB alone muddles the dark
blue-grey suit shadows into olive and collapses the skin ramp, so the mapping
is explicit.
"""
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'work', 'snesport')

PW, BUST_H = 56, 80

# SMS CRAM bank 1 indices
BG, WHITE, GREY, BLACK = 0, 1, 2, 3
PALEYEL, YELLOW, PINK, ORANGE = 4, 5, 6, 7
OLIVE, BROWN, DKOLIVE, RED = 8, 9, 10, 11
DKRED, MAROON, LTBLUE, BLUE = 12, 13, 14, 15

# SNES rgb -> SMS bank-1 index.
CMAP = {
    # background
    (0, 0, 107): BG,
    # skin ramp: highlight, light, mid, dark, outline.  Orange reads as tanned
    # skin where pink reads as sunburn, and the hard maroon step keeps the
    # features legible once the art is down to 16 colours.
    (255, 214, 148): PALEYEL,
    (247, 173, 99): ORANGE,
    (206, 115, 57): BROWN,
    (173, 115, 66): BROWN,
    (173, 90, 49): MAROON,
    (173, 90, 41): MAROON,
    (132, 66, 33): MAROON,
    (66, 33, 24): MAROON,
    # hair / black
    (0, 0, 0): BLACK,
    (24, 33, 57): BG,
    # whites and tans
    (255, 255, 247): WHITE,
    (255, 247, 222): WHITE,
    (222, 189, 107): PALEYEL,
    # greens (Chaves' cap, Chiquinha's dress).  Bank 1 has no true green, so
    # the olive pair carries it; a yellow highlight would turn the cap yellow.
    (222, 222, 90): OLIVE,
    (140, 198, 74): OLIVE,
    (115, 156, 57): DKOLIVE,
    (57, 107, 41): BLACK,
    (57, 115, 33): BLACK,
    (16, 57, 24): BLACK,
    # blues (Madruga's cap, the suits)
    (173, 214, 247): LTBLUE,
    (148, 214, 239): LTBLUE,
    (107, 148, 189): BLUE,
    (41, 107, 173): BLUE,
    (24, 66, 206): BLUE,
    (49, 82, 132): BG,
    (82, 99, 132): BG,
    (74, 82, 115): BG,
    (66, 82, 115): BG,
    (66, 74, 107): BG,
    (115, 123, 140): GREY,
    # reds
    (231, 74, 8): ORANGE,
    (222, 16, 24): RED,
    (231, 16, 24): RED,
    (214, 24, 24): RED,
    (132, 24, 41): DKRED,
    (222, 74, 123): PINK,
    (247, 115, 148): PINK,
    (255, 148, 189): PINK,
    # yellow
    (255, 222, 24): YELLOW,
}

_FALLBACK_W = (3, 6, 2)


def _nearest(rgb, pal):
    wr, wg, wb = _FALLBACK_W
    r, g, b = rgb
    best, bd = 0, 1 << 40
    for i, (pr, pg, pb) in enumerate(pal):
        d = wr * (r - pr) ** 2 + wg * (g - pg) ** 2 + wb * (b - pb) ** 2
        if d < bd:
            bd, best = d, i
    return best


def bust(name, pal):
    """-> BUST_H rows of PW palette indices for one character."""
    path = os.path.join(SRC, name.upper() + '.png')
    im = Image.open(path).convert('RGB')
    assert im.size == (PW, BUST_H), '%s is %s, expected %s' % (
        path, im.size, (PW, BUST_H))
    px = im.load()
    out = []
    for y in range(BUST_H):
        row = []
        for x in range(PW):
            c = px[x, y]
            row.append(CMAP.get(c) if c in CMAP else _nearest(c, pal))
        out.append(row)
    return out
