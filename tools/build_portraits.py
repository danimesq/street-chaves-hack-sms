import _env  # noqa: F401
"""Convert the Chaves cast references into the 16 SMS portrait blocks.

Each block in the SF2' ROM is laid out as

    [u16 tile_count][tile_count * 32 B tiles][12 B descriptor][84 * 2 B map]

the descriptor being  base_tile, x, y, 0x0B (rows-1), 0x06 (cols-1), routine.
The map is a 7x12 row-major name-table stream; the writer at $365A adds the
base tile (0xC8) to the low byte and propagates the carry into the high byte,
so an entry for tile T with palette bank 1 is encoded as

    lo = (T - 0xC8) & 0xFF
    carry = 1 if lo + 0xC8 > 0xFF else 0
    hi = (0x08 | ((T >> 8) & 1)) - carry

Tile data is replaced in place and the map is rewritten, so each portrait only
has to fit inside its own block's existing tile budget.
"""
import os
import pickle
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFilter     # noqa: E402
import chaves_portraits as cp                     # noqa: E402
import snes_portraits as sp                       # noqa: E402
from selectgfx import PAL1, encode_tile           # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, 'work', 'ref')

PW, PH = 56, 96
NAME_H = 16
BUST_H = PH - NAME_H
BASE_TILE = 0xC8
COLS, ROWS = 7, 12
DESC_SIG = bytes([0xC8, 0xFF, 0xF8, 0xFF, 0x0B, 0x06])

# screen order of the 8 slots -> reference file
SLOTS = ['CHAVES', 'QUICO', 'CHIQUINHA', 'MADRUGA',
         'BARRIGA', 'GIRAFALES', 'NHONHO', 'FLORINDA']
NAMES = cp.NAMES

# perceptual-ish weights for nearest-colour matching
WR, WG, WB = 3, 6, 2


def find_blocks(rom):
    """-> list of 16 dicts describing every 7x12 portrait block."""
    out = []
    for m in re.finditer(re.escape(DESC_SIG), rom):
        meta = m.start()
        for cnt in range(20, 200):
            hdr = meta - 2 - cnt * 32
            if hdr < 0:
                break
            if (rom[hdr] | (rom[hdr + 1] << 8)) == cnt:
                out.append({'hdr': hdr, 'tiles': hdr + 2, 'count': cnt,
                            'meta': meta, 'map': meta + 12})
                break
    return out


# -------------------------------------------------------------- image build
def subject_box(im):
    """Bounding box of everything that is not the flat background."""
    small = im.resize((im.width // 4, im.height // 4), Image.BILINEAR)
    bg = small.getpixel((2, 2))
    px = small.load()
    xs, ys = [], []
    for y in range(small.height):
        for x in range(small.width):
            r, g, b = px[x, y]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 40:
                xs.append(x)
                ys.append(y)
    if not xs:
        return (0, 0, im.width, im.height)
    return (min(xs) * 4, min(ys) * 4, (max(xs) + 1) * 4, (max(ys) + 1) * 4)


def crop_bust(im):
    """Crop to the 56:BUST_H aspect around the head and shoulders."""
    x0, y0, x1, y1 = subject_box(im)
    cx = (x0 + x1) // 2
    h = int((y1 - y0) * 1.04)
    w = int(h * PW / BUST_H)
    top = max(0, y0 - int(h * 0.03))
    left = cx - w // 2
    right = left + w
    if left < 0:
        left, right = 0, w
    if right > im.width:
        left, right = im.width - w, im.width
    bot = top + h
    if bot > im.height:
        pad = Image.new('RGB', (im.width, bot), im.getpixel((2, 2)))
        pad.paste(im, (0, 0))
        im = pad
    return im.crop((left, top, right, bot))


def nearest(rgb, pal=PAL1, allow=range(16)):
    r, g, b = rgb
    best, bd = 0, 1 << 40
    for i in allow:
        pr, pg, pb = pal[i]
        d = WR * (r - pr) ** 2 + WG * (g - pg) ** 2 + WB * (b - pb) ** 2
        if d < bd:
            bd, best = d, i
    return best


def render_bust(ref_name):
    """The real SNES portrait, recoloured to SMS CRAM bank 1."""
    return sp.bust(ref_name, PAL1)


def compose(slot):
    """-> 96x56 matrix of palette indices (name band + bust)."""
    canvas = Image.new('P', (PW, PH), 0)
    cp.draw_name(canvas, NAMES[slot])
    cpx = canvas.load()
    out = [[cpx[x, y] for x in range(PW)] for y in range(NAME_H)]
    out += render_bust(SLOTS[slot])
    return out


# ------------------------------------------------------------ tile fitting
def slice_tiles(mat, mirror=False):
    if mirror:
        mat = [row[::-1] for row in mat]
    cells = []
    for ty in range(ROWS):
        for tx in range(COLS):
            cells.append(tuple(tuple(mat[ty * 8 + y][tx * 8 + x] for x in range(8))
                               for y in range(8)))
    return cells


def tile_dist(a, b):
    s = 0
    for ya, yb in zip(a, b):
        for pa, pb in zip(ya, yb):
            if pa != pb:
                ca, cb = PAL1[pa], PAL1[pb]
                s += (WR * (ca[0] - cb[0]) ** 2 + WG * (ca[1] - cb[1]) ** 2 +
                      WB * (ca[2] - cb[2]) ** 2)
    return s


def fit_budget(cells, budget):
    """Deduplicate, then merge the closest tiles until <= budget remain."""
    uniq = []
    index = {}
    for c in cells:
        if c not in index:
            index[c] = len(uniq)
            uniq.append(c)
    assign = [index[c] for c in cells]
    while len(uniq) > budget:
        best = None
        for i in range(len(uniq)):
            for j in range(i + 1, len(uniq)):
                d = tile_dist(uniq[i], uniq[j])
                if best is None or d < best[0]:
                    best = (d, i, j)
        _, i, j = best
        uniq.pop(j)
        assign = [i if a == j else (a - 1 if a > j else a) for a in assign]
    return uniq, assign


def encode_map_entry(tile):
    lo = (tile - BASE_TILE) & 0xFF
    carry = 1 if lo + BASE_TILE > 0xFF else 0
    hi = (0x08 | ((tile >> 8) & 1)) - carry
    return lo & 0xFF, hi & 0xFF


def write_block(rom, blk, mat, mirror):
    cells = slice_tiles(mat, mirror)
    uniq, assign = fit_budget(cells, blk['count'])
    for k, t in enumerate(uniq):
        rom[blk['tiles'] + k * 32: blk['tiles'] + k * 32 + 32] = encode_tile(
            [list(r) for r in t])
    # unused tail tiles stay as they are; nothing points at them any more
    for i, a in enumerate(assign):
        lo, hi = encode_map_entry(BASE_TILE + a)
        o = blk['map'] + i * 2
        rom[o] = lo
        rom[o + 1] = hi
    return len(uniq)


def build(src_rom='romwork/chaves.sms', dst_rom='romwork/chaves.sms',
          preview='work/portraits_final.png'):
    rom = bytearray(open(src_rom, 'rb').read())
    blocks = find_blocks(bytes(rom))
    assert len(blocks) == 16, 'expected 16 portrait blocks, found %d' % len(blocks)
    mats = [compose(i) for i in range(8)]
    report = []
    for bi, blk in enumerate(blocks):
        slot = bi % 8
        mirror = bi >= 8
        n = write_block(rom, blk, mats[slot], mirror)
        report.append((bi, NAMES[slot], 'P2' if mirror else 'P1', n, blk['count']))
    open(dst_rom, 'wb').write(bytes(rom))

    if preview:
        Z = 4
        sheet = Image.new('RGB', (8 * (PW * Z + 8) + 8, PH * Z + 30), (18, 18, 18))
        d = ImageDraw.Draw(sheet)
        for i, mat in enumerate(mats):
            rgb = Image.new('RGB', (PW, PH))
            p = rgb.load()
            for y in range(PH):
                for x in range(PW):
                    p[x, y] = PAL1[mat[y][x]]
            rgb = rgb.resize((PW * Z, PH * Z), Image.NEAREST)
            x = 8 + i * (PW * Z + 8)
            d.text((x, 4), '%d %s' % (i, NAMES[i]), fill=(255, 220, 60))
            sheet.paste(rgb, (x, 22))
        sheet.save(preview)
    return report


if __name__ == '__main__':
    for row in build():
        print('  block %2d  %-10s %s  %3d/%3d tiles' % row)
