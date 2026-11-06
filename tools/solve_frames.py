"""Choose a pose and a global scale for every fighter frame.

Three things fight each other:

  * a frame's art must fit its grid, which varies from 32x48 to 64x72;
  * it must pack into the frame's tile budget, which varies from 16 to 36,
    and cannot grow because frame blocks are stored back to back;
  * the scale must be the SAME for every frame, or Chaves changes size as
    the animation cycles.

So the scale is a single global unknown, and each frame has a short ranked
list of candidate poses.  Walk the scale down from the top; at each step give
every frame the best-ranked candidate that fits both constraints; stop at the
first scale where every frame has one.  Frames whose art is an effect rather
than a character -- the electrocution and burning animations, which are drawn
as flame and spark shapes -- are excluded by the caller, because any pose
substituted for them destroys the effect.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: F401,E402
from PIL import Image  # noqa: E402
import chaves_art as ca  # noqa: E402


def _far(rom, p):
    lo, hi, bk = rom[p], rom[p + 1], rom[p + 2]
    return bk * 0x4000 + ((lo | hi << 8) - 0x8000)


def frame_spec(rom, tile_table, layout_table, f):
    rows, cols, (x0, y0, x1, y1) = ca.stock_ink(rom, tile_table, layout_table, f)
    tp = _far(rom, tile_table + f * 3)
    budget = struct.unpack('<H', rom[tp:tp + 2])[0]
    return dict(rows=rows, cols=cols, cx=(x0 + x1) // 2, bottom=y1, budget=budget)


def _scaled_indices(cut, scale, flip=True, cmap=None):
    """Pose -> (index grid, w, h) at one scale.  Done once per (pose, scale) so
    the nudge search only repeats the cheap tile packing."""
    if flip:
        cut = cut.transpose(Image.FLIP_LEFT_RIGHT)
    nw = max(1, round(cut.width * scale))
    nh = max(1, round(cut.height * scale))
    small = cut.resize((nw, nh), Image.LANCZOS)
    px = small.load()
    cmap = ca.COLOUR_MAP if cmap is None else cmap
    known = list(cmap)
    g = [[0] * nw for _ in range(nh)]
    for y in range(nh):
        for x in range(nw):
            r, gg, b, a = px[x, y]
            if a < 128:
                continue
            near = min(known, key=lambda c: (c[0] - r) ** 2 + (c[1] - gg) ** 2 + (c[2] - b) ** 2)
            g[y][x] = cmap[near]
    return g, nw, nh


def _place_and_pack(src, nw, nh, spec, dx):
    tw, th = spec['cols'] * 8, spec['rows'] * 8
    if nw > tw or nh > th:
        return None
    grid = [[0] * tw for _ in range(th)]
    ox = max(0, min(tw - nw, spec['cx'] + dx - nw // 2))
    oy = max(0, min(th - nh, spec['bottom'] + 1 - nh))
    for y in range(nh):
        row = src[y]
        for x in range(nw):
            if row[x]:
                grid[oy + y][ox + x] = row[x]
    grid = ca._despeckle(grid, tw, th)
    cells, strip = ca._pack(grid, spec['rows'], spec['cols'])
    return cells, strip, grid


def solve(rom, tile_table, layout_table, candidates, cuts, cmap=None,
          scales=(0.80, 0.78, 0.76, 0.74, 0.72, 0.70, 0.68, 0.66),
          nudges=range(-3, 4)):
    """candidates: {frame: [pose names, best first]}.  cuts: {pose: RGBA image}.
    -> (scale, {frame: (pose, cells, strip, grid)}) or (None, failures)."""
    specs = {f: frame_spec(rom, tile_table, layout_table, f) for f in candidates}
    for S in scales:
        cache = {}
        chosen, missing = {}, []
        for f, names in candidates.items():
            spec = specs[f]
            pick = None
            for nm in names:
                if (nm, S) not in cache:
                    cache[(nm, S)] = _scaled_indices(cuts[nm], S, cmap=cmap)
                src, nw, nh = cache[(nm, S)]
                best = None
                for dx in nudges:
                    r = _place_and_pack(src, nw, nh, spec, dx)
                    if r is None:
                        break
                    if best is None or len(r[1]) < len(best[1]):
                        best = r
                if best is None or len(best[1]) > spec['budget']:
                    continue
                pick = (nm,) + best
                break
            if pick is None:
                missing.append(f)
            else:
                chosen[f] = pick
        if not missing:
            return S, chosen
        last = (S, missing)
    return None, last
