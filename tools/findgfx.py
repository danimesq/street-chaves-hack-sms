import _env  # noqa: F401
"""Locate 'picture-like' regions in a ROM of raw 4bpp tiles.

Sprite sheets store tiles in scrambled order; full-screen pictures (title logos,
portraits, backgrounds) store them in raster order, so neighbouring tiles line up
along their shared edges.  Scoring that edge continuity finds pictures reliably
without needing to know the game's data tables.
"""


def decode_tiles_snes(data, off, count):
    """Return list of 64-entry pixel lists for SNES 4bpp tiles."""
    out = []
    for t in range(count):
        b = off + t * 32
        px = [0] * 64
        for y in range(8):
            p0 = data[b + y * 2]
            p1 = data[b + y * 2 + 1]
            p2 = data[b + 16 + y * 2]
            p3 = data[b + 16 + y * 2 + 1]
            row = y * 8
            for x in range(8):
                m = 7 - x
                px[row + x] = ((p0 >> m) & 1) | (((p1 >> m) & 1) << 1) | \
                              (((p2 >> m) & 1) << 2) | (((p3 >> m) & 1) << 3)
        out.append(px)
    return out


def edges(tiles):
    left, right, top, bot, dens = [], [], [], [], []
    for px in tiles:
        left.append(tuple(px[y * 8] for y in range(8)))
        right.append(tuple(px[y * 8 + 7] for y in range(8)))
        top.append(tuple(px[0:8]))
        bot.append(tuple(px[56:64]))
        dens.append(sum(1 for v in px if v))
    return left, right, top, bot, dens


def _sim(a, b):
    return sum(1 for i in range(8) if a[i] == b[i]) / 8.0


def scan(data, start, end, widths=(8, 12, 16, 20, 32), height=8, step=1):
    """Yield (score, offset, width) for picture-like blocks."""
    n = (end - start) // 32
    tiles = decode_tiles_snes(data, start, n)
    left, right, top, bot, dens = edges(tiles)
    h = [_sim(right[i], left[i + 1]) for i in range(n - 1)] + [0.0]
    results = []
    for W in widths:
        v = [_sim(bot[i], top[i + W]) if i + W < n else 0.0 for i in range(n)]
        block = W * height
        for s in range(0, n - block, step * W):
            hs = vs = 0.0
            hc = vc = 0
            for r in range(height):
                base = s + r * W
                for c in range(W - 1):
                    hs += h[base + c]
                    hc += 1
                if r < height - 1:
                    for c in range(W):
                        vs += v[base + c]
                        vc += 1
            d = sum(dens[s:s + block]) / float(block * 64)
            if hc and vc and 0.25 < d < 0.995:
                score = (hs / hc) * (vs / vc)
                results.append((score, start + s * 32, W))
    results.sort(reverse=True)
    return results
