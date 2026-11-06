"""Rebuild the SNES sprite (OBJ) layer from a headless emulator dump.

Each `shot NAME` in a snestrace script writes NAME.{ppm,vram,cgram,oam,ppu}.
This walks the OAM table and redraws only the sprites, on a transparent
background, so a single character can be lifted out of a live match by
filtering on his OBJ palette -- Chaves is palette 4, Chiquinha 6, the HUD 0.
"""
import os
import re


def load(dump_dir, name):
    base = os.path.join(dump_dir, name)
    vram = open(base + '.vram', 'rb').read()
    cgram = open(base + '.cgram', 'rb').read()
    oam = open(base + '.oam', 'rb').read()
    ppu = open(base + '.ppu').read()
    cfg = dict(re.findall(r'(\w+)\s+([0-9a-fA-F]+)', ppu))
    return vram, cgram, oam, cfg


def render(dump_dir, name, palettes=None, size=(256, 224)):
    """-> (pixels dict {(x, y): (r, g, b)}, bounding box or None)."""
    from PIL import Image
    vram, cgram, oam, cfg = load(dump_dir, name)
    a1 = int(cfg.get('objTileAdr1', '6000'), 16)
    a2 = int(cfg.get('objTileAdr2', '7000'), 16)

    W, H = size
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px = img.load()
    minx, miny, maxx, maxy = W, H, -1, -1

    for i in range(127, -1, -1):          # back to front: low index wins
        b = oam[i * 4:i * 4 + 4]
        hi = oam[512 + i // 4] >> ((i % 4) * 2)
        x = b[0] | ((hi & 1) << 8)
        if x >= 256:
            x -= 512
        y = b[1]
        if y >= 224:
            y -= 256
        tile = b[2] | ((b[3] & 1) << 8)
        pal = (b[3] >> 1) & 7
        hf, vf = (b[3] >> 6) & 1, (b[3] >> 7) & 1
        big = (hi >> 1) & 1
        if palettes is not None and pal not in palettes:
            continue
        n = 2 if big else 1               # objSize 0 -> 8x8 / 16x16

        for ty in range(n):
            for tx in range(n):
                t = (tile + ty * 16 + tx) & 0x1FF
                addr = (a1 if t < 256 else a2) * 2 + (t & 0xFF) * 32
                for ry in range(8):
                    p0, p1 = vram[addr + ry * 2], vram[addr + ry * 2 + 1]
                    p2, p3 = vram[addr + 16 + ry * 2], vram[addr + 16 + ry * 2 + 1]
                    for rx in range(8):
                        s = 7 - rx
                        c = ((p0 >> s & 1) | ((p1 >> s & 1) << 1)
                             | ((p2 >> s & 1) << 2) | ((p3 >> s & 1) << 3))
                        if not c:
                            continue
                        ox = tx * 8 + rx if not hf else (n * 8 - 1) - (tx * 8 + rx)
                        oy = ty * 8 + ry if not vf else (n * 8 - 1) - (ty * 8 + ry)
                        X, Y = x + ox, y + oy
                        if not (0 <= X < W and 0 <= Y < H):
                            continue
                        e = 128 + pal * 16 + c
                        v = cgram[e * 2] | cgram[e * 2 + 1] << 8
                        px[X, Y] = ((v & 31) * 255 // 31,
                                    ((v >> 5) & 31) * 255 // 31,
                                    ((v >> 10) & 31) * 255 // 31, 255)
                        minx, maxx = min(minx, X), max(maxx, X)
                        miny, maxy = min(miny, Y), max(maxy, Y)

    if maxx < 0:
        return img, None
    return img, (minx, miny, maxx + 1, maxy + 1)


def cutout(dump_dir, name, palette=4):
    """Just the one character, cropped tight."""
    img, box = render(dump_dir, name, palettes={palette})
    return img.crop(box) if box else None
