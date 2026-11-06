import _env  # noqa: F401
"""Replace the Street Fighter II title logo with a Street Chaves logo.

Rewrites both the tile pixel data (ROM 0x024466, 296 tiles) and the name-table
stream (located by tracing the real game), so the logo is not constrained to the
silhouette of the original artwork.  Rows 16-21 (CHAMPION EDITION / GAME START /
OPTION MODE) keep their tiles so the menu stays intact.
"""
import pickle
import struct
from PIL import Image, ImageDraw, ImageFont

TILE_DATA = 0x024466          # first of 296 title tiles
TILE_COUNT_HDR = 0x024464
BASE_TILE = 0x10              # VRAM tile index of the first title tile
N_TILES = 296
BLANK = 0x10                  # tile index that must stay empty

# GAME START (row 19) and OPTION MODE (row 21) keep their tiles so the menu and
# its cursor stay pixel-identical; everything else is ours to reallocate.
RESERVED = {0x10, 0x119, 0x11A} | set(range(0x12E, 0x138))
POOL = [t for t in range(0x11, 0x138) if t not in RESERVED]

LOGO_ROWS = range(1, 18)      # rows 1-15 logo, rows 16-17 subtitle
LOGO_COLS = range(2, 31)

FONT_DIR = '/home/user/assets/fonts/'

# CRAM palette of the title screen (SMS colour bytes)
TITLE_CRAM = [0x10, 0x00, 0x3F, 0x2F, 0x1F, 0x0F, 0x0B, 0x39,
              0x38, 0x2C, 0x1E, 0x0D, 0x25, 0x03, 0x00, 0x00]


def cram_rgb(c):
    return ((c & 3) * 85, ((c >> 2) & 3) * 85, ((c >> 4) & 3) * 85)


def text_mask(draw_size, text, font, pos, anchor='mm'):
    img = Image.new('L', draw_size, 0)
    d = ImageDraw.Draw(img)
    d.text(pos, text, font=font, fill=255, anchor=anchor)
    return img


def draw_outlined(canvas, text, font, cx, cy, fill, outline, shadow=None,
                  thickness=2, slant=0.0):
    """Draw text as palette indices with an outline, optionally sheared."""
    W, H = canvas.size
    pad = 40
    tmp = Image.new('L', (W + pad * 2, H + pad * 2), 0)
    d = ImageDraw.Draw(tmp)
    d.text((cx + pad, cy + pad), text, font=font, fill=255, anchor='mm')
    if slant:
        tmp = tmp.transform(tmp.size, Image.AFFINE, (1, slant, -slant * H / 2, 0, 1, 0),
                            resample=Image.BILINEAR)
    core = tmp.point(lambda v: 255 if v > 110 else 0)
    ring = core.copy()
    for dx in range(-thickness, thickness + 1):
        for dy in range(-thickness, thickness + 1):
            if dx or dy:
                ring = Image.composite(Image.new('L', ring.size, 255), ring,
                                       core.transform(
                                           ring.size, Image.AFFINE,
                                           (1, 0, -dx, 0, 1, -dy)))
    px = canvas.load()
    rp = ring.load()
    cp = core.load()
    if shadow is not None:
        for y in range(H):
            for x in range(W):
                if cp[x + pad - 2, y + pad - 3]:
                    px[x, y] = shadow
    for y in range(H):
        for x in range(W):
            if rp[x + pad, y + pad]:
                px[x, y] = outline
    for y in range(H):
        for x in range(W):
            if cp[x + pad, y + pad]:
                px[x, y] = fill


def vertical_shade(canvas, region, idx_top, idx_mid, idx_bot, match):
    """Re-colour `match` pixels with a 3-band vertical gradient."""
    x0, y0, x1, y1 = region
    px = canvas.load()
    span = max(y1 - y0, 1)
    for y in range(y0, y1):
        f = (y - y0) / span
        c = idx_top if f < 0.33 else (idx_mid if f < 0.72 else idx_bot)
        for x in range(x0, x1):
            if px[x, y] == match:
                px[x, y] = c


def fit_font(path, text, max_w, start=70, floor=10):
    """Largest size whose rendered text fits in max_w pixels."""
    for s in range(start, floor, -1):
        f = ImageFont.truetype(path, s)
        box = f.getbbox(text)
        if (box[2] - box[0]) <= max_w:
            return f
    return ImageFont.truetype(path, floor)


def make_logo():
    """Return a 256x192 'L' image whose pixel values are palette indices."""
    canvas = Image.new('L', (256, 192), 0)
    mb = FONT_DIR + 'Montserrat-BoldItalic.ttf'
    # usable area is cols 2..30 -> x 16..247, rows 1..15 -> y 8..127
    f_small = fit_font(mb, 'STREET', 110, start=34)
    f_big = fit_font(mb, 'CHAVES', 168, start=62)
    f_num = ImageFont.truetype(mb, 44)
    f_sub = fit_font(FONT_DIR + 'DejaVuSans-Bold.ttf', 'EDICAO CAMPEAO', 150,
                     start=18)

    # STREET  (upper, cool blue like the original logo)
    draw_outlined(canvas, 'STREET', f_small, 112, 30,
                  fill=7, outline=1, thickness=2)
    vertical_shade(canvas, (0, 10, 256, 48), 2, 7, 8, 7)

    # CHAVES  (main word, warm yellow/orange)
    draw_outlined(canvas, 'CHAVES', f_big, 112, 82,
                  fill=5, outline=1, shadow=13, thickness=3)
    vertical_shade(canvas, (0, 50, 256, 118), 3, 5, 6, 5)

    # the "2", sitting to the right of CHAVES
    draw_outlined(canvas, '2', f_num, 218, 78, fill=2, outline=1, thickness=2)

    # subtitle on rows 16-17
    draw_outlined(canvas, 'EDICAO CAMPEAO', f_sub, 128, 136,
                  fill=6, outline=1, thickness=1)
    return canvas


def tile_of(img, cx, cy):
    px = img.load()
    return tuple(px[cx * 8 + x, cy * 8 + y] for y in range(8) for x in range(8))


def encode_tile(pix):
    out = bytearray()
    for y in range(8):
        b = [0, 0, 0, 0]
        for x in range(8):
            v = pix[y * 8 + x]
            for p in range(4):
                if v & (1 << p):
                    b[p] |= 0x80 >> x
        out += bytes(b)
    return bytes(out)


def build(src_rom='romwork/base.sms', dst_rom='romwork/chaves.sms',
          mapping_path='work/title_map.pkl', preview='work/title_preview.png'):
    rom = bytearray(open(src_rom, 'rb').read())
    mapping = pickle.load(open(mapping_path, 'rb'))
    assert struct.unpack('<H', rom[TILE_COUNT_HDR:TILE_COUNT_HDR + 2])[0] == N_TILES

    logo = make_logo()

    # preview with the real console palette
    pal = Image.new('P', (256, 192))
    flat = []
    for c in TITLE_CRAM:
        flat += list(cram_rgb(c))
    flat += [0] * (768 - len(flat))
    pal.putpalette(flat)
    pal.paste(logo, (0, 0))
    pal.convert('RGB').resize((512, 384), Image.NEAREST).save(preview)

    # ---- tile + dedupe the logo region -------------------------------
    uniq = {}
    order = []
    cellmap = {}
    blankpix = tuple([0] * 64)
    for cy in LOGO_ROWS:
        for cx in LOGO_COLS:
            t = tile_of(logo, cx, cy)
            if t == blankpix:
                cellmap[(cx, cy)] = BLANK
                continue
            if t not in uniq:
                if len(order) >= len(POOL):
                    raise RuntimeError('out of tile slots: need more than %d'
                                       % len(POOL))
                uniq[t] = POOL[len(order)]
                order.append(t)
            cellmap[(cx, cy)] = uniq[t]
    used = len(order)

    # ---- write tile pixel data ---------------------------------------
    for t, idx in uniq.items():
        off = TILE_DATA + (idx - BASE_TILE) * 32
        rom[off:off + 32] = encode_tile(t)

    # ---- write the name-table stream ---------------------------------
    patched = 0
    missing = 0
    for (cx, cy), tile in cellmap.items():
        v = 0x3800 + (cy * 32 + cx) * 2
        if v in mapping and (v + 1) in mapping:
            # the trace recorded HL *after* its INC, so step back one byte
            lo_off = mapping[v] - 1
            hi_off = mapping[v + 1] - 1
            total = tile - BASE_TILE
            lo = total & 0xFF
            # the game does  low = lo + BASE_TILE  then  high = hi + carry
            carry = 1 if lo + BASE_TILE > 0xFF else 0
            rom[lo_off] = lo
            rom[hi_off] = ((tile >> 8) & 1) - carry
            patched += 1
        else:
            missing += 1

    open(dst_rom, 'wb').write(bytes(rom))
    return dict(unique_tiles=used, pool=len(POOL), cells=len(cellmap),
                patched=patched, missing=missing)


if __name__ == '__main__':
    print(build())
