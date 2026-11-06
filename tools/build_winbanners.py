import _env  # noqa: F401
"""Re-author the eight "<FIGHTER> WINS" banners shown after a round.

The banners use the same block format as the big select/VS portraits:

    [u16 count] [count x 32 B tiles] [12 B descriptor] [rows*cols x 2 B map]
    descriptor = <i16 -cols*8> <i16 -8> <height px> <width px> 00 00 00 00
    map cell   = <strip index> <0x08>

and are reached through a 19-entry message table at 0x005417, stride 6, each
entry being two 3-byte far pointers (lo, hi, bank): one to the count word and
one to the descriptor.  Entries 5..12 are the win banners, in the ROM's own
fighter order.

Two constraints shape the layout:

* The banners are drawn as *sprites*, and the Master System VDP only draws
  eight sprites per scanline.  Blank cells emit no sprite, which is why the
  stock game can ship nine-cell banners like TIME OVER -- they only ever
  contain eight letters.  So a name row may hold at most eight glyphs, i.e.
  64 pixels.
* CHIQUINHA and GIRAFALES are nine letters.  They are made to fit by laying
  the row out proportionally rather than one letter per cell: 'I' is only five
  pixels of ink, and single-pixel kerning is applied at as many joins as
  needed.  Short names come out pixel-identical to one-glyph-per-cell, because
  every other glyph is a full eight pixels wide.

The glyph set is harvested from the stock message blocks (work/glyphs.pkl).
The font has no Q, so one is drawn here from the O.
"""
import os
import pickle
import struct

TABLE = 0x005417        # message table
STRIDE = 6
FIRST = 5               # table index of the first win banner
FREE = 0x005D20         # padding after the HUD name strings
FREE_END = 0x007FF0
MAXW = 64               # eight sprites per scanline

# ROM fighter order of the win banners, and the Chaves name for each
ORDER = ['CHAVES', 'QUICO', 'CHIQUINHA', 'MADRUGA',
         'BARRIGA', 'GIRAFALES', 'NHONHO', 'FLORINDA']
ORIGINAL = ['RYU', 'KEN', 'CHUNLI', 'GUILE', 'BISON', 'SAGAT', 'BALROG', 'BLANKA']

# Q, drawn from the O with a tail across the bottom right.
# . = transparent, letters are palette indices (C=12, D=13, E=14, F=15).
Q_ART = [
    '.DDDDDC.',
    'DDCCCDDC',
    'DDC..DFC',
    'DFC..FFC',
    'FFC..FEC',
    'FEC.CEEC',
    'CEEEEFEC',
    '.CCCCCEC',
]


def art_to_tile(rows):
    """8 rows of 8 characters -> a 32 byte Master System 4bpp tile."""
    out = bytearray(32)
    for y, row in enumerate(rows):
        b = [0, 0, 0, 0]
        for x, ch in enumerate(row):
            v = 0 if ch == '.' else int(ch, 16)
            for p in range(4):
                if v >> p & 1:
                    b[p] |= 0x80 >> x
        out[y * 4:y * 4 + 4] = bytes(b)
    return bytes(out)


def tile_to_grid(d):
    g = []
    for y in range(8):
        b = d[y * 4:y * 4 + 4]
        g.append([sum(((b[p] >> (7 - x)) & 1) << p for p in range(4))
                  for x in range(8)])
    return g


def load_glyphs():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        '..', 'work', 'glyphs.pkl')
    g = {k: bytes(v) for k, v in pickle.load(open(path, 'rb')).items()}
    g['Q'] = art_to_tile(Q_ART)
    return g


def ink_box(grid):
    cols = [x for x in range(8) if any(grid[y][x] for y in range(8))]
    return (cols[0], cols[-1]) if cols else (0, -1)


def layout(name, glyphs):
    """Place each glyph's ink box end to end, kerning until the row fits."""
    gs = [tile_to_grid(glyphs[c]) for c in name]
    boxes = [ink_box(g) for g in gs]
    widths = [b - a + 1 for a, b in boxes]
    n = len(name)
    kern = [0] * max(n - 1, 0)
    over = sum(widths) - MAXW
    if over > 0:
        # Tightening a join overlaps the left glyph's last ink column with the
        # right glyph's first one.  Score every join by how many rows would
        # collide and spend the kerning on the cheapest joins first, so the
        # squeeze lands where it damages the letterforms least.
        cost = []
        for k in range(n - 1):
            a1 = boxes[k][1]
            b0 = boxes[k + 1][0]
            clash = sum(1 for y in range(8) if gs[k][y][a1] and gs[k + 1][y][b0])
            cost.append((clash, k))
        cost.sort()
        if over > len(cost):
            raise AssertionError('%s cannot be kerned into %d px' % (name, MAXW))
        for _, k in cost[:over]:
            kern[k] = -1
    pen = 0
    placed = []
    for k, (g, (a, _)) in enumerate(zip(gs, boxes)):
        placed.append((g, pen - a, a))
        pen += widths[k] + (kern[k] if k < len(kern) else 0)
    return placed, pen


def draw_row(canvas, name, glyphs, width_px):
    placed, w = layout(name, glyphs)
    x0 = (width_px - w) // 2
    for g, off, a in placed:
        for y in range(8):
            for x in range(8):
                v = g[y][x]
                if v:
                    X = x0 + off + x
                    if 0 <= X < width_px:
                        canvas[y][X] = v
    return w


def make_block(name, glyphs):
    """Render '<NAME>' over 'WINS' and encode it as a block."""
    _, namew = layout(name, glyphs)
    _, winw = layout('WINS', glyphs)
    width_px = max(namew, winw)
    cols = (width_px + 7) // 8
    width_px = cols * 8
    rows = 2
    canvas = [[0] * width_px for _ in range(16)]
    top = [[0] * width_px for _ in range(8)]
    bot = [[0] * width_px for _ in range(8)]
    nw = draw_row(top, name, glyphs, width_px)
    ww = draw_row(bot, 'WINS', glyphs, width_px)
    for y in range(8):
        canvas[y] = top[y]
        canvas[8 + y] = bot[y]

    # Strip index 0 is reserved: the engine emits no sprite for a cell whose
    # map index is 0, which is how the stock banners leave gaps (and how they
    # keep nine-cell messages down to eight sprites a line).  Every stock block
    # therefore starts with a blank tile, so ours must too -- otherwise the
    # first letter of the name is silently dropped.
    blank = bytes(32)
    strip, index, grid = [blank], {blank: 0}, []
    for r in range(rows):
        row = []
        for c in range(cols):
            cell = []
            for y in range(8):
                b = [0, 0, 0, 0]
                for x in range(8):
                    v = canvas[r * 8 + y][c * 8 + x]
                    for p in range(4):
                        if v >> p & 1:
                            b[p] |= 0x80 >> x
                cell.extend(b)
            cell = bytes(cell)
            if cell not in index:
                index[cell] = len(strip)
                strip.append(cell)
            row.append(index[cell])
        grid.append(row)

    body = bytearray()
    body += struct.pack('<H', len(strip))
    for t in strip:
        body += t
    desc_at = len(body)
    body += struct.pack('<hh', -cols * 8, -8)
    body += bytes([rows - 1, cols - 1, rows * 8, max(nw, ww), 0, 0, 0, 0])
    for r in range(rows):
        for c in range(cols):
            body += bytes([grid[r][c], 0x08])
    return dict(name=name, rows=rows, cols=cols, count=len(strip),
                body=bytes(body), desc_off=desc_at, canvas=canvas,
                width=width_px)


def build(src_rom='romwork/chaves.sms', dst_rom='romwork/chaves.sms',
          preview=None):
    rom = bytearray(open(src_rom, 'rb').read())
    glyphs = load_glyphs()
    blocks = [make_block(n, glyphs) for n in ORDER]
    total = sum(len(b['body']) for b in blocks)
    assert FREE + total < FREE_END, 'banners overflow the padding'
    assert all(v == 0 for v in rom[FREE:FREE + total]), 'free space is not free'

    cur = FREE
    report = []
    for i, b in enumerate(blocks):
        rom[cur:cur + len(b['body'])] = b['body']
        count_at = cur
        desc_at = cur + b['desc_off']
        z1 = 0x8000 + (count_at - 0x4000)
        z2 = 0x8000 + (desc_at - 0x4000)
        assert 0x8000 <= z1 < 0xC000 and 0x8000 <= z2 < 0xC000
        e = TABLE + (FIRST + i) * STRIDE
        rom[e:e + 6] = bytes([z1 & 0xFF, z1 >> 8, 0x01,
                              z2 & 0xFF, z2 >> 8, 0x01])
        report.append((ORIGINAL[i], b['name'], b['rows'], b['cols'],
                       b['count'], len(b['body']), count_at))
        cur += len(b['body'])

    open(dst_rom, 'wb').write(bytes(rom))
    if preview:
        save_preview(blocks, preview)
    return report, total


def save_preview(blocks, path):
    from PIL import Image, ImageDraw
    pal = [0, 0, 0] + [255, 255, 255, 205, 205, 205, 120, 120, 120,
                       255, 235, 140, 255, 205, 0, 255, 150, 170, 255, 140, 40,
                       170, 170, 60, 160, 90, 35, 100, 100, 30, 225, 45, 45,
                       160, 25, 25, 115, 12, 32, 130, 205, 255, 45, 65, 210]
    pal += [0] * (768 - len(pal))
    Z = 4
    imgs = []
    for b in blocks:
        im = Image.new('P', (b['width'], 16))
        im.putpalette(pal)
        px = im.load()
        for y in range(16):
            for x in range(b['width']):
                px[x, y] = b['canvas'][y][x]
        imgs.append(im.convert('RGB').resize((b['width'] * Z, 16 * Z),
                                             Image.NEAREST))
    W = 250 + max(i.width for i in imgs) + 10
    H = sum(i.height + 10 for i in imgs) + 10
    sh = Image.new('RGB', (W, H), (16, 16, 22))
    d = ImageDraw.Draw(sh)
    y = 6
    for b, i in zip(blocks, imgs):
        d.text((6, y + i.height // 2 - 4),
               '%-10s %dx%d  %2d tiles  %3d B' % (b['name'], b['rows'],
                                                  b['cols'], b['count'],
                                                  len(b['body'])),
               fill=(230, 230, 240))
        sh.paste(i, (250, y))
        y += i.height + 10
    sh.save(path)


if __name__ == '__main__':
    rep, total = build(preview='work/winbanners_new.png')
    for old, new, r, c, cnt, sz, at in rep:
        print('  %-7s -> %-10s %dx%d  %2d tiles %3d B @ %06X'
              % (old, new, r, c, cnt, sz, at))
    print('  %d bytes written at %06X' % (total, FREE))
