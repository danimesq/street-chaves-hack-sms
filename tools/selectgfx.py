import _env  # noqa: F401
"""Read/write the SMS SF2' PLAYER SELECT face grid.

The 8 grid faces live in one contiguous tile block in ROM:

    ROM 0x029B8E  ->  VRAM 0x26E0  (tile 0x137), 108 tiles

Each face is 3 columns x 4 rows of 8x8 tiles (24x32 px) and every face owns 12
*distinct* tiles -- nothing is shared between faces -- so each one can be
replaced independently.  All face cells carry palette bit 0x800, i.e. they are
drawn with CRAM bank 1 (the skin-tone palette).

Screen layout (name table rows/cols):

    faces : rows 5..12, cols 11..22   (4 across x 2 down)
    1P    : rows 5..6,  cols  9..10
    2P    : rows 5..6,  cols 23..25
    blank : tile 0x159
"""
from PIL import Image

GRID_ROM = 0x029B8E      # first tile of the 108-tile block
GRID_FIRST_TILE = 0x137  # VRAM tile index of GRID_ROM
FACE_W, FACE_H = 3, 4    # tiles

# tile index of every face cell, [face][row][col]; derived from the live
# name table at the PLAYER SELECT screen (verified, see README).
FACE_TILES = {
    (0, 0): [[0x139, 0x13A, 0x13B], [0x14A, 0x14B, 0x14C],
             [0x15A, 0x15B, 0x15C], [0x166, 0x167, 0x168]],
    (0, 1): [[0x13C, 0x13D, 0x13E], [0x14D, 0x14E, 0x14F],
             [0x15D, 0x15E, 0x15F], [0x169, 0x16A, 0x16B]],
    (0, 2): [[0x13F, 0x140, 0x141], [0x150, 0x151, 0x152],
             [0x160, 0x161, 0x162], [0x16C, 0x16D, 0x16E]],
    (0, 3): [[0x142, 0x143, 0x144], [0x153, 0x154, 0x155],
             [0x163, 0x164, 0x165], [0x16F, 0x170, 0x171]],
    (1, 0): [[0x172, 0x173, 0x174], [0x17E, 0x17F, 0x180],
             [0x18A, 0x18B, 0x18C], [0x196, 0x197, 0x198]],
    (1, 1): [[0x175, 0x176, 0x177], [0x181, 0x182, 0x183],
             [0x18D, 0x18E, 0x18F], [0x199, 0x19A, 0x19B]],
    (1, 2): [[0x178, 0x179, 0x17A], [0x184, 0x185, 0x186],
             [0x190, 0x191, 0x192], [0x19C, 0x19D, 0x19E]],
    (1, 3): [[0x17B, 0x17C, 0x17D], [0x187, 0x188, 0x189],
             [0x193, 0x194, 0x195], [0x19F, 0x1A0, 0x1A1]],
}

# slot order on screen -> who lives there in the base ROM / in our port
BASE_ORDER = ['RYU', 'KEN', 'CHUNLI', 'GUILE',
              'BISON', 'SAGAT', 'BALROG', 'BLANKA']
CHAVES_ORDER = ['CHAVES', 'QUICO', 'CHIQUINHA', 'MADRUGA',
                'BARRIGA', 'GIRAFALES', 'NHONHO', 'FLORINDA']

# CRAM bank 1 as the select screen sets it (SMS --BBGGRR bytes)
CRAM1 = [0x10, 0x3F, 0x2A, 0x00, 0x2F, 0x0F, 0x2B, 0x0B,
         0x0A, 0x06, 0x05, 0x03, 0x02, 0x01, 0x39, 0x34]


def cram_to_rgb(cram):
    out = []
    for b in cram:
        out.append((((b >> 0) & 3) * 85, ((b >> 2) & 3) * 85, ((b >> 4) & 3) * 85))
    return out


PAL1 = cram_to_rgb(CRAM1)


def tile_rom_off(tile_index):
    return GRID_ROM + (tile_index - GRID_FIRST_TILE) * 32


def decode_tile(rom, off):
    """-> 8x8 list of palette indices"""
    rows = []
    for y in range(8):
        b0, b1, b2, b3 = rom[off + y * 4: off + y * 4 + 4]
        row = []
        for x in range(8):
            m = 0x80 >> x
            row.append((1 if b0 & m else 0) | (2 if b1 & m else 0) |
                       (4 if b2 & m else 0) | (8 if b3 & m else 0))
        rows.append(row)
    return rows


def encode_tile(pix):
    """8x8 palette indices -> 32 bytes SMS 4bpp planar"""
    out = bytearray()
    for y in range(8):
        b = [0, 0, 0, 0]
        for x in range(8):
            c = pix[y][x] & 0xF
            m = 0x80 >> x
            for p in range(4):
                if c & (1 << p):
                    b[p] |= m
        out += bytes(b)
    return bytes(out)


def read_face(rom, slot, pal=PAL1):
    """slot 0..7 -> 24x32 RGB Image"""
    r, c = divmod(slot, 4)
    tiles = FACE_TILES[(r, c)]
    im = Image.new('RGB', (FACE_W * 8, FACE_H * 8))
    px = im.load()
    for ty in range(FACE_H):
        for tx in range(FACE_W):
            d = decode_tile(rom, tile_rom_off(tiles[ty][tx]))
            for y in range(8):
                for x in range(8):
                    px[tx * 8 + x, ty * 8 + y] = pal[d[y][x]]
    return im


def write_face(rom, slot, idx_img):
    """idx_img: 24x32 list-of-rows of palette indices (0..15). Mutates rom."""
    r, c = divmod(slot, 4)
    tiles = FACE_TILES[(r, c)]
    for ty in range(FACE_H):
        for tx in range(FACE_W):
            pix = [[idx_img[ty * 8 + y][tx * 8 + x] for x in range(8)]
                   for y in range(8)]
            off = tile_rom_off(tiles[ty][tx])
            rom[off:off + 32] = encode_tile(pix)


def quantise(im, pal=PAL1, allow=None):
    """RGB Image -> list-of-rows of nearest palette indices."""
    im = im.convert('RGB')
    w, h = im.size
    px = im.load()
    choices = list(range(16)) if allow is None else list(allow)
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            r, g, b = px[x, y]
            best, bd = choices[0], 1 << 30
            for i in choices:
                pr, pg, pb = pal[i]
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if d < bd:
                    bd, best = d, i
            row.append(best)
        out.append(row)
    return out
