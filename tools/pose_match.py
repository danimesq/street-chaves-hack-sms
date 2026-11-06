"""Match SNES Chaves poses to the stock SMS frames they should replace.

Fifty-three frames is too many to eyeball one by one against a library of
eighty poses, so the first pass is automatic: reduce both sides to a
silhouette, normalise, and score by overlap.  The result is a proposal that
still gets reviewed on a contact sheet -- the matcher is good at gross pose
(crouched, airborne, arm out, lying down) and bad at telling two similar
guard stances apart, which is exactly the split between what it decides and
what a human should.

Normalising by the larger dimension rather than by height is deliberate: a
knockdown frame is wider than it is tall, and height normalisation would
inflate it to the size of a standing pose and match it against everything.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: F401,E402
from PIL import Image  # noqa: E402

NW, NH, FIT = 72, 60, 50      # canvas and the box the silhouette is fitted to


def mask_of(img):
    """RGBA -> tight-cropped boolean mask as a list of rows."""
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    w, h = img.size
    px = img.load()
    return [[px[x, y][3] > 127 for x in range(w)] for y in range(h)]


def normalise(mask):
    """Scale to fit FIT on the long side, bottom-centre on an NW x NH canvas."""
    h = len(mask)
    w = len(mask[0]) if h else 0
    if not w or not h:
        return None
    im = Image.new('L', (w, h))
    im.putdata([255 if v else 0 for row in mask for v in row])
    s = FIT / max(w, h)
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    im = im.resize((nw, nh), Image.BILINEAR)
    can = Image.new('L', (NW, NH), 0)
    can.paste(im, ((NW - nw) // 2, NH - nh))
    d = can.load()
    return [[d[x, y] > 110 for x in range(NW)] for y in range(NH)]


def iou(a, b):
    inter = union = 0
    for ra, rb in zip(a, b):
        for va, vb in zip(ra, rb):
            if va or vb:
                union += 1
                if va and vb:
                    inter += 1
    return inter / union if union else 0.0


def stock_mask(rom, tile_table, layout_table, f):
    """Tight silhouette of a stock frame, straight out of its tiles."""
    def far(p):
        lo, hi, bk = rom[p], rom[p + 1], rom[p + 2]
        return bk * 0x4000 + ((lo | hi << 8) - 0x8000)
    tp, lp = far(tile_table + f * 3), far(layout_table + f * 3)
    rows, cols = rom[lp + 4] + 1, rom[lp + 5] + 1
    m = rom[lp + 12:lp + 12 + rows * cols * 2]
    grid = [[False] * (cols * 8) for _ in range(rows * 8)]
    for r in range(rows):
        for c in range(cols):
            ti = m[(r * cols + c) * 2]
            if ti == 0:
                continue
            t = rom[tp + 2 + ti * 32:tp + 2 + (ti + 1) * 32]
            for y in range(8):
                b = t[y * 4:y * 4 + 4]
                for x in range(8):
                    s = 7 - x
                    if (b[0] >> s & 1) | (b[1] >> s & 1) | (b[2] >> s & 1) | (b[3] >> s & 1):
                        grid[r * 8 + y][c * 8 + x] = True
    ys = [y for y, row in enumerate(grid) if any(row)]
    xs = [x for x in range(cols * 8) if any(grid[y][x] for y in ys)]
    if not ys or not xs:
        return None
    return [row[xs[0]:xs[-1] + 1] for row in grid[ys[0]:ys[-1] + 1]]


def rank(rom, tile_table, layout_table, frame, library, top=5):
    """library: {name: png path}.  -> [(score, name)] best first."""
    sm = stock_mask(rom, tile_table, layout_table, frame)
    if sm is None:
        return []
    target = normalise(sm)
    out = []
    for name, png in library.items():
        # SMS frames are stored facing left, the SNES rip faces right
        img = Image.open(png).transpose(Image.FLIP_LEFT_RIGHT)
        n = normalise(mask_of(img))
        if n is None:
            continue
        out.append((iou(target, n), name))
    out.sort(reverse=True)
    return out[:top]
