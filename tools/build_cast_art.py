"""Write the seven non-Chaves fighters' frames into the ROM.

Slot 0 keeps its own path (tools/chaves_art.py) so its already-verified output
stays bit-identical; this handles the rest from the solved assignment in
work/cast_assign.pkl, which records, per fighter, the global scale and the
pose chosen for every non-effect frame.

Each fighter gets its own scale.  That is not an inconsistency: the rule is
that a fighter must not change size between its own frames, and the SNES
sprites differ in height by nearly a third -- Barriga is 86px where Quico is
68 -- while the stock frame grids they have to fit inside differ too.  One
scale per fighter, chosen as the largest that fits every one of that
fighter's frames, is the right unit.
"""
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: F401,E402
import build_fighter_art as bfa  # noqa: E402
import cast  # noqa: E402
import cast_colour as cc  # noqa: E402
import chaves_art as ca  # noqa: E402

ASSIGN = 'work/cast_assign.pkl'
POSES = 'work/poses'


def build(src_rom, dst_rom, base_rom, assign=ASSIGN, pose_dir=POSES):
    """-> [(who, slot, nframes, tiles, tight)].  Geometry is read from the
    untouched base ROM so the anchors stay the stock art's own foot line and
    body centre however many times this runs."""
    base = open(base_rom, 'rb').read()
    chosen = pickle.load(open(assign, 'rb'))
    report = []
    cur = src_rom
    for who, (scale, poses) in sorted(chosen.items()):
        c = cast.SLOTS[who]
        art = ca.frames(base, c['tiles'], c['layout'], poses=poses,
                        pose_dir=pose_dir, cmap=cc.COLOUR_MAPS[who], scale=scale)
        rep = bfa.build(
            src_rom=cur, dst_rom=dst_rom,
            frames={f: (cells, strip) for f, (cells, strip, _g) in art.items()},
            tile_table=c['tiles'], layout_table=c['layout'],
            sprite_pal=c['pal'],
            sprite_set=[0x00, 0x00] + cc.SPRITE_SETS[who])
        cur = dst_rom
        tiles = tight = 0
        for r in rep:
            if r[0] == 'palette':
                continue
            f, tp, lp, used, budget, rr, ccol = r
            assert used <= budget, '%s frame %d overflowed' % (who, f)
            tiles += used
            tight += (used == budget)
        report.append((who, c['slot'], len(art), tiles, tight, scale))
    return report
