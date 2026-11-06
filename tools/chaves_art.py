"""Turn SNES Chaves rips into SMS tiles for fighter frames.

Source: headless-emulator dumps of a live CHAVES vs CHIQUINHA match
(emu/sc3.txt, emu/sc4.txt).  snes_obj rebuilds the sprite layer and filters it
to OBJ palette 4, which is Chaves alone, giving a tight RGBA cutout per pose.

COLOURS.  The 15 source colours were identified body-part by body-part (see
work/chaves_colour_map.png, which highlights each one in isolation) and are
hand-assigned to SMS palette indices below.  A nearest-colour quantiser is NOT
good enough: skin shadows are brownish-orange and keep landing on the shirt
reds, and olive body shading keeps landing on the cap greens, which scatters
green and red confetti over the whole sprite.

The index assignment is dictated by the stock BACKGROUND colour set, which we
cannot change (it is shared with the stage -- see build_fighter_art.py):

    idx 1   black            idx 6,7   pale / white -> trousers
    idx 2,3 dark red / red   idx 8-11  skin ramp
    idx 4,5 olive / khaki -> cap

PLACEMENT.  A frame's 12-byte descriptor holds two offset pairs.  Rendering the
stock frames at each in turn settles which the engine really uses: placed by
xoff/yoff (+0/+2) the stock feet sit on one line across frames 0-4 and the body
centre holds to within a pixel, while xadj/xadj (+8/+10) leaves frame 4
floating 8px up and 7px off to the side.  So new art is anchored to the stock
art's own ink box -- same foot line, same body centre -- which keeps a frame
landing wherever the engine already expected it, including the odd ones like
frame 4 that are a column wider and sit right of centre in their grid.

SCALE is fixed across every frame.  Chaves is a child and does not fill Ryu's
box; letting each pose scale to fit its own grid would make him pulse in size
as the animation cycles.
"""
import struct
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: F401,E402
from PIL import Image  # noqa: E402

SCALE = 0.76          # 71px SNES Chaves -> 54px, against Ryu's 64px box.
                      # ONE scale for every frame: letting each pose fit its own
                      # grid would make Chaves pulse in size as animations cycle.
                      # This is the largest value at which all 49 frames fit both
                      # their grid and their tile budget (see tools/solve_frames.py).
                      # The straight punch binds it -- his arm reaches 73px on the
                      # SNES and frame 9's grid is only 56px wide: 56/73 = 0.767.

POSE_DIR = 'work/poses'

# Frames whose art is an EFFECT rather than a character: the electrocution
# sparks and the three burning frames are drawn as spark and flame shapes with
# the body only implied.  Any pose substituted for them destroys the effect, so
# they deliberately keep their stock art.
EFFECT_FRAMES = {42, 44, 45, 46}

# source RGB -> SMS palette index, read off work/chaves_colour_map.png
COLOUR_MAP = {
    (24, 24, 24): 1,                            # black accents, eye, belt
    (156, 49, 8): 2, (205, 24, 24): 2,          # shirt, shadow side
    (230, 82, 16): 3,                           # shirt, lit side
    (24, 65, 24): 4, (65, 115, 41): 4,          # cap, shadow side
    (148, 172, 74): 5,                          # cap, lit side
    (255, 222, 172): 6,                         # trousers
    (255, 246, 213): 7,                         # highlights
    (90, 49, 24): 8,                            # outline
    (156, 82, 41): 9, (180, 139, 74): 9,        # skin dark, shoes
    (222, 139, 82): 10, (255, 189, 123): 10,    # skin mid
    (230, 197, 123): 11,                        # skin light
}

# SMS frame -> pose in POSE_DIR.  The idle and walk entries were read straight
# off the engine (the fighter object points at its current layout block, so
# sampling $C02E+$11..$13 during a match says exactly which frame is on screen);
# the attack frames were hand-matched against renders of the stock art; the
# rest were proposed by tools/pose_match.py scoring silhouette overlap, then
# reviewed on a contact sheet.  'hand_*' are the hand-picked ones.
FRAME_POSES = {
    0  : 'hand_f00',    # idle breath
    1  : 'hand_f01',    # idle breath
    2  : 'hand_f02',    # walk
    3  : 'hand_f03',    # walk
    4  : 'hand_f04',    # walk
    5  : 'ko_ko032',    # crouch into jump
    6  : 'jp_jf18',     # airborne
    7  : 'hand_f07',    # crouch
    8  : 'hand_f08',    # straight punch, wind-up
    9  : 'hand_f09',    # straight punch, extended
    10 : 'mv_cf02',     # crouch punch
    11 : 'sw_swr09',    # crouch punch, extended
    12 : 'ja_jpx13',    # jumping attack
    13 : 'ja_jpx03',    # jumping attack
    14 : 'hand_f14',    # high kick, wind-up
    15 : 'hand_f15',    # high kick, rising
    16 : 'hand_f16',    # high kick, extended
    17 : 'hand_f17',    # high kick, down
    18 : 'ko_ko039',    # kick recovery
    19 : 'ki_crd02',    # sweep, wind-up
    20 : 'ki_crd06',    # sweep, extended
    21 : 'sp_sh00',     # low guard
    22 : 'mv_cf02',     # low guard
    23 : 'jp_jf02',     # jump kick
    24 : 'ko_ko019',    # jump kick, extended
    25 : 'mv_fw04',     # recovery
    26 : 'sw_swr01',    # hit, low
    27 : 'pu_cjb04',    # crouch block
    28 : 'ko_ko039',    # hit
    29 : 'ko_ko039',    # hit
    30 : 'pu_cjb04',    # hit, head back
    31 : 'ki_crd01',    # falling
    32 : 'jp_jf08',     # on the ground
    33 : 'ki_crd01',    # getting up
    34 : 'ko_ko030',    # thrown, upside down
    35 : 'ko_ko031',    # thrown, bent over
    36 : 'pu_jab05',    # block
    37 : 'pu_jab05',    # block
    38 : 'sw_swr09',    # crouch block
    39 : 'sp_ha01',     # taunt
    40 : 'jp_jb00',     # standing
    41 : 'mv_cf02',     # crouched
    43 : 'ko_ko029',    # on the ground
    47 : 'ko_ko019',    # kick
    48 : 'jp_jb02',     # guard
    49 : 'ko_ko089',    # kick
    50 : 'jp_jf02',     # guard
    51 : 'ki_crd00',    # standing
    52 : 'jp_jf18',     # victory salute
}
def stock_ink(rom, tile_table, layout_table, f):
    """Bounding box of the stock frame's drawn pixels inside its own grid."""
    def far(p):
        lo, hi, bk = rom[p], rom[p + 1], rom[p + 2]
        return bk * 0x4000 + ((lo | hi << 8) - 0x8000)
    tp, lp = far(tile_table + f * 3), far(layout_table + f * 3)
    rows, cols = rom[lp + 4] + 1, rom[lp + 5] + 1
    m = rom[lp + 12:lp + 12 + rows * cols * 2]
    x0, y0, x1, y1 = 1 << 30, 1 << 30, -1, -1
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
                    if ((b[0] >> s & 1) | (b[1] >> s & 1) | (b[2] >> s & 1) | (b[3] >> s & 1)):
                        X, Y = c * 8 + x, r * 8 + y
                        x0, y0 = min(x0, X), min(y0, Y)
                        x1, y1 = max(x1, X), max(y1, Y)
    return rows, cols, (x0, y0, x1, y1)


def _despeckle(grid, w, h):
    """Drop single pixels that share no colour with any 4-neighbour.  Downscaling
    leaves isolated dots that cost a whole unique tile each and read as noise."""
    out = [row[:] for row in grid]
    for y in range(h):
        for x in range(w):
            v = grid[y][x]
            if v == 0:
                continue
            nb = [grid[y + dy][x + dx] for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))
                  if 0 <= y + dy < h and 0 <= x + dx < w]
            solid = [n for n in nb if n != 0]
            if v not in nb and len(solid) >= 3:
                out[y][x] = max(set(solid), key=solid.count)
    return out


def _pack(grid, rows, cols):
    """Grid of palette indices -> (cell map, deduped tile strip).  strip[0] is the
    blank tile because the engine treats map index 0 as 'emit no sprite'."""
    cells, strip, seen = [], [bytes(32)], {bytes(32): 0}
    for r in range(rows):
        row = []
        for c in range(cols):
            t = bytearray(32)
            for y in range(8):
                planes = [0, 0, 0, 0]
                for x in range(8):
                    v = grid[r * 8 + y][c * 8 + x]
                    for p in range(4):
                        if v >> p & 1:
                            planes[p] |= 0x80 >> x
                t[y * 4:y * 4 + 4] = bytes(planes)
            t = bytes(t)
            if t not in seen:
                seen[t] = len(strip)
                strip.append(t)
            row.append(seen[t])
        cells.append(row)
    return cells, strip


def render(src, rows, cols, anchor_cx, anchor_bottom, scale=SCALE, flip=True,
           cmap=None):
    """Fit one RGBA cutout into a rows x cols tile grid.

    anchor_cx / anchor_bottom are where the stock art's ink was centred and
    where its feet sat, in grid pixels; the new art is hung off the same two
    numbers.  flip: the SMS stores fighters facing left and mirrors them for
    the other side, so the SNES rip is mirrored once on the way in."""
    if flip:
        src = src.transpose(Image.FLIP_LEFT_RIGHT)
    tw, th = cols * 8, rows * 8
    scale = min(scale, tw / src.width, th / src.height)   # never outgrow the box
    nw, nh = max(1, round(src.width * scale)), max(1, round(src.height * scale))
    small = src.resize((nw, nh), Image.LANCZOS)
    px = small.load()

    cmap = COLOUR_MAP if cmap is None else cmap
    known = list(cmap)
    grid = [[0] * tw for _ in range(th)]
    ox = max(0, min(tw - nw, anchor_cx - nw // 2))
    oy = max(0, min(th - nh, anchor_bottom + 1 - nh))
    for y in range(nh):
        for x in range(nw):
            if not (0 <= oy + y < th and 0 <= ox + x < tw):
                continue
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            # LANCZOS invents in-between colours; snap back to the known 15
            # first, then look the body part up, so no new roles appear
            near = min(known, key=lambda c: (c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - b) ** 2)
            grid[oy + y][ox + x] = cmap[near]

    grid = _despeckle(grid, tw, th)
    cells, strip = _pack(grid, rows, cols)
    return cells, strip, grid


def frames(rom, tile_table, layout_table, poses=None, pose_dir=POSE_DIR,
           cmap=None, scale=SCALE):
    """-> {frame: (cells, strip, grid)} for every frame we have art for.

    A frame's tile block cannot grow, and how many unique 8x8 cells a pose
    packs into depends on exactly where it sits in the grid -- a one-pixel
    nudge can cost or save several tiles.  So small horizontal nudges are
    tried and the cheapest kept, which is always within a few pixels of the
    stock body centre.  Vertical position is never nudged: the art has to sit
    on the same line the stock frame's feet did."""
    out = {}
    for f, name in sorted((poses or FRAME_POSES).items()):
        rows, cols, (x0, y0, x1, y1) = stock_ink(rom, tile_table, layout_table, f)
        cut = Image.open(os.path.join(pose_dir, name + '.png')).convert('RGBA')
        cx = (x0 + x1) // 2
        cand = [render(cut, rows, cols, cx + dx, y1, scale=scale, cmap=cmap)
                for dx in range(-3, 4)]
        out[f] = min(cand, key=lambda r: len(r[1]))
    return out
