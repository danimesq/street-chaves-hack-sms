"""Replace stock fighter frames with authentic art ripped from the SNES hack.

HOW A FRAME IS STORED (see README):
    tile block    [u16 count][count x 32B planar 4bpp tiles]   ptr: tile_table + f*3
    layout block  [12B descriptor][rows*cols x 2B map]         ptr: layout_table + f*3
    map cell      <tile index into THIS frame's list> <attr>;  index 0 = no sprite

IN-PLACE CONSTRAINT.  Frame blocks are packed back-to-back, so neither block may
grow.  We rewrite tiles and the map but never the 12B descriptor, which carries
the x/y offsets and the grid shape the engine uses for positioning.

THE INDEX-ROLE CONTRACT.  A fighter's tiles are drawn twice with two different
16-colour sets: one fighter is composited into the BACKGROUND layer, the other
is emitted as hardware SPRITES.  The background set lives at the head of the
fighter's tile bank and is SHARED WITH THE STAGE -- writing it turns the bamboo
fence red, so it is read-only for us.  New art must therefore pick palette
indices that already mean the right thing in the stock background set:

    idx 2,3   -> 02 03  dark red / red      -> Chaves' shirt
    idx 4,5   -> 05 1A  olive / khaki       -> Chaves' cap
    idx 6,7   -> 2F 3F  pale / white        -> trousers
    idx 8-11  -> 01 16 1B 2F  skin ramp     -> skin (identical in both sets)

Obeying that contract means the background-drawn Chaves comes out correct for
free.  The sprite set is fighter-exclusive and editable, so we give it the same
ROLES in punchier colours -- a green cap and an orange shirt -- which keeps the
P1/P2 colour-alt distinction the engine was designed around.
"""
import struct

SLOT = 0
TILE_TABLE   = 0x04564C
LAYOUT_TABLE = 0x046A1D
SPRITE_PAL   = 0x046ADC

# Sprite-side colour set: same index roles as the background set, bolder hues.
#            0  1    2(shirt dk) 3(shirt) 4(cap dk) 5(cap) 6(trou) 7(hi)  8  9 10 11 (skin)
SPRITE_SET = [0x00, 0x00, 0x01, 0x07,     0x04,     0x08,  0x2F,   0x3F, 0x01, 0x16, 0x1B, 0x2F]


def _far(rom, p):
    lo, hi, bk = rom[p], rom[p + 1], rom[p + 2]
    return bk * 0x4000 + ((lo | hi << 8) - 0x8000)


def build(src_rom, dst_rom, frames, tile_table=None, layout_table=None,
          sprite_pal=None, sprite_set=None):
    """frames: {frame_index: (cells, strip)} -- cells is rows x cols of strip
    indices, strip is a list of 32-byte tiles with strip[0] blank."""
    tile_table = TILE_TABLE if tile_table is None else tile_table
    layout_table = LAYOUT_TABLE if layout_table is None else layout_table
    sprite_pal = SPRITE_PAL if sprite_pal is None else sprite_pal
    sprite_set = SPRITE_SET if sprite_set is None else sprite_set
    rom = bytearray(open(src_rom, 'rb').read())
    report = []

    for f, (cells, strip) in sorted(frames.items()):
        tp = _far(rom, tile_table + f * 3)
        lp = _far(rom, layout_table + f * 3)
        have = struct.unpack('<H', rom[tp:tp + 2])[0]
        rows, cols = rom[lp + 4] + 1, rom[lp + 5] + 1

        if len(strip) > have:
            raise ValueError('frame %d: %d tiles exceeds the %d-tile block'
                             % (f, len(strip), have))
        if len(cells) != rows or any(len(r) != cols for r in cells):
            raise ValueError('frame %d: art is %dx%d but the frame grid is %dx%d'
                             % (f, len(cells), len(cells[0]), rows, cols))
        if max(max(r) for r in cells) >= have:
            raise ValueError('frame %d: map references a tile past the block' % f)
        if strip[0] != bytes(32):
            raise ValueError('frame %d: strip[0] must be the blank tile' % f)

        # tiles -- keep the declared count so the block keeps its exact size
        for i, t in enumerate(strip):
            rom[tp + 2 + i * 32: tp + 2 + (i + 1) * 32] = t
        for i in range(len(strip), have):          # pad the tail with blanks
            rom[tp + 2 + i * 32: tp + 2 + (i + 1) * 32] = bytes(32)

        # map -- descriptor at lp..lp+12 is left exactly as it was
        m = bytearray()
        for r in cells:
            for idx in r:
                m += bytes((idx, 0x00))
        rom[lp + 12: lp + 12 + rows * cols * 2] = m

        report.append((f, tp, lp, len(strip), have, rows, cols))

    before = bytes(rom[sprite_pal:sprite_pal + 12])
    rom[sprite_pal:sprite_pal + 12] = bytes(sprite_set)
    report.append(('palette', sprite_pal, before, bytes(sprite_set)))

    open(dst_rom, 'wb').write(rom)
    return report
