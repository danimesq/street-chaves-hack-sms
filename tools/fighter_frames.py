import _env  # noqa: F401
"""Read and render the Master System fighter animation frames.

A frame is two separate assets, joined by two parallel tables of 3-byte far
pointers (lo, hi, bank):

    tile block   [u16 count] [count x 32 B tiles]
    layout block [12 B descriptor] [rows*cols x 2 B map]

The descriptor is the same one the portraits and the win banners use:

    <i16 -cols*8> <i16 yoff> <rows-1> <cols-1> <height px> <width px> <4 B>

and a map cell is <tile index> <attribute>, where index 0 means "no sprite".
At run time the engine copies the tile block to RAM at $CD78, uploads it to
VRAM, and walks the map to build the sprite attribute table at $D47C/$D4FC --
so the map index is simply an offset into the frame's own tile list.

The fighter object holds the tile pointer at IX+$14..$16 and the layout
pointer at IX+$11..$13; the loader is at $2BAF and the sprite builder at
$29E1.
"""
import os
import pickle
import struct

# (tile pointer table, layout pointer table, frame count) in ROM slot order.
# Each fighter's directory is self contained: the tile pointer table, then the
# layout blocks packed back to back, then the layout pointer table.
FIGHTERS = [
    (0x04564C, 0x046A1D, 53),
    (0x05932A, 0x05AC55, 59),
    (0x06CD84, 0x06E368, 46),
    (0x07DB6E, 0x07EF3B, 53),
    (0x090A84, 0x09214A, 56),
    (0x0A1108, 0x0A259B, 45),
    (0x0B1F2C, 0x0B34A9, 45),
    (0x0C4000, 0x0C55D9, 47),
]
FIGHTER0_TILES, FIGHTER0_LAYOUT, FRAMES0 = FIGHTERS[0]


def far(rom, a):
    """Decode a 3-byte far pointer into a flat ROM offset."""
    return rom[a + 2] * 0x4000 + ((rom[a] | (rom[a + 1] << 8)) - 0x8000)


def read_frame(rom, tile_tab, lay_tab, k):
    ta = far(rom, tile_tab + k * 3)
    la = far(rom, lay_tab + k * 3)
    count = rom[ta] | (rom[ta + 1] << 8)
    tiles = ta + 2
    xo, yo = struct.unpack('<hh', rom[la:la + 4])
    rows, cols = rom[la + 4] + 1, rom[la + 5] + 1
    h, w = rom[la + 6], rom[la + 7]
    mp = la + 12
    grid = [[rom[mp + (r * cols + c) * 2] for c in range(cols)]
            for r in range(rows)]
    attr = [[rom[mp + (r * cols + c) * 2 + 1] for c in range(cols)]
            for r in range(rows)]
    return dict(index=k, tiles=tiles, count=count, rows=rows, cols=cols,
                grid=grid, attr=attr, xoff=xo, yoff=yo, w=w, h=h,
                tile_at=ta, layout_at=la)


def fight_palette():
    """Sprite palette (CRAM bank 1) captured from a live match."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        '..', 'work', 'fight_cram.pkl')
    cram = pickle.load(open(path, 'rb'))
    out = []
    for i in range(16):
        v = cram[16 + i]
        out.append(((v & 3) * 85, ((v >> 2) & 3) * 85, ((v >> 4) & 3) * 85))
    return out


def render(rom, fr, pal, bg=(24, 24, 32)):
    from PIL import Image
    im = Image.new('RGB', (fr['cols'] * 8, fr['rows'] * 8), bg)
    px = im.load()
    for r in range(fr['rows']):
        for c in range(fr['cols']):
            idx = fr['grid'][r][c]
            if idx == 0 or idx >= fr['count']:
                continue
            off = fr['tiles'] + idx * 32
            for y in range(8):
                b = rom[off + y * 4:off + y * 4 + 4]
                for x in range(8):
                    m = 0x80 >> x
                    v = ((1 if b[0] & m else 0) | (2 if b[1] & m else 0) |
                         (4 if b[2] & m else 0) | (8 if b[3] & m else 0))
                    if v:
                        px[c * 8 + x, r * 8 + y] = pal[v]
    return im


def all_frames(rom, tile_tab=FIGHTER0_TILES, lay_tab=FIGHTER0_LAYOUT,
               n=FRAMES0):
    return [read_frame(rom, tile_tab, lay_tab, k) for k in range(n)]


def contact_sheet(rom, frames, path, zoom=2, cols=11):
    from PIL import Image, ImageDraw
    pal = fight_palette()
    cw = max(f['cols'] for f in frames) * 8 * zoom + 8
    ch = max(f['rows'] for f in frames) * 8 * zoom + 18
    rows = (len(frames) + cols - 1) // cols
    sh = Image.new('RGB', (cols * cw, rows * ch), (14, 14, 20))
    d = ImageDraw.Draw(sh)
    for i, f in enumerate(frames):
        im = render(rom, f, pal)
        im = im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
        ox, oy = (i % cols) * cw + 4, (i // cols) * ch + 14
        sh.paste(im, (ox, oy))
        d.text((ox, oy - 12), '%d  %dx%d' % (f['index'], f['rows'], f['cols']),
               fill=(190, 190, 210))
    sh.save(path)
    return sh.size


if __name__ == '__main__':
    rom = open('release/Street Chaves 2 (SMS).sms', 'rb').read()
    fr = all_frames(rom)
    print('fighter 0: %d frames, %d tiles total'
          % (len(fr), sum(f['count'] for f in fr)))
    print(contact_sheet(rom, fr, 'work/fighter0_frames.png'))
