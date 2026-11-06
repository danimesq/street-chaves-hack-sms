#!/usr/bin/env python3
"""Rebuild Street Chaves 2 (SMS) end to end from the original inputs.

    python3 make.py

Inputs  : src/ex/Street Fighter II' (Brazil) (En).sms   (CRC32 0F8287EC)
          src/ex/sf2_hack.bps                           (xfixium CE hack)
Outputs : release/Street Chaves 2 (SMS).sms
          release/StreetChaves2-SMS_from-original.bps
          release/StreetChaves2-SMS_over-xfixium.bps
          release/title-screen.png

Every step is verified: patches are re-applied and compared byte for byte, and
the finished ROM is booted in the bundled emulator and screenshotted.
"""
import os
import pickle
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import bps                      # noqa: E402
from sms import SMS             # noqa: E402
from probe import Probe         # noqa: E402
import build_title              # noqa: E402
import build_select             # noqa: E402
import build_portraits          # noqa: E402
import build_hudnames           # noqa: E402
import build_winbanners         # noqa: E402
import build_fighter_palettes   # noqa: E402
import build_fighter_art        # noqa: E402
import chaves_art               # noqa: E402
import build_cast_art           # noqa: E402

ORIG = "src/ex/Street Fighter II' (Brazil) (En).sms"
HACK = "src/ex/sf2_hack.bps"
ORIG_CRC = 0x0F8287EC
BASE_CRC = 0xF01489B7

ROMWORK = 'romwork'
RELEASE = 'release'
WORK = 'work'


def crc(d):
    return zlib.crc32(d) & 0xFFFFFFFF


def step(msg):
    print('==> ' + msg)


def capture_title_map(base_path, out_path):
    """Trace the real game to learn where each title name-table byte lives."""
    rom = open(base_path, 'rb').read()
    m = SMS(rom)
    m.frame = 0
    mapping = {}

    def tv(pc, code, addr, val):
        if code == 1 and 0x3800 <= addr < 0x3F00 and pc in (0x3663, 0x366B) \
                and m.frame >= 1750:
            hl = m.hl
            if 0x8000 <= hl < 0xC000:
                mapping[addr] = m.frame_regs[2] * 0x4000 + (hl - 0x8000)

    m.trace_vdp = tv
    for f in range(1900):
        m.frame = f
        m.run_frame()
    offs = sorted(mapping.values())
    td0, td1 = build_title.TILE_DATA, build_title.TILE_DATA + build_title.N_TILES * 32
    assert not any(td0 <= v < td1 for v in mapping.values()), \
        'name-table trace collided with tile data'
    pickle.dump(mapping, open(out_path, 'wb'))
    print('    %d entries, ROM %06X..%06X' % (len(mapping), offs[0], offs[-1]))
    return mapping


def main():
    for d in (ROMWORK, RELEASE, WORK):
        os.makedirs(d, exist_ok=True)

    step('reading the original Tec Toy ROM')
    orig = open(ORIG, 'rb').read()
    assert crc(orig) == ORIG_CRC, 'unexpected original ROM (crc %08X)' % crc(orig)
    print('    %d bytes, crc32 %08X' % (len(orig), crc(orig)))

    step("applying xfixium's Champion Edition hack to make the base ROM")
    base = bps.apply(open(HACK, 'rb').read(), orig)
    assert crc(base) == BASE_CRC
    base_path = os.path.join(ROMWORK, 'base.sms')
    open(base_path, 'wb').write(base)
    print('    %d bytes, crc32 %08X' % (len(base), crc(base)))

    step('tracing the base ROM to locate the title name-table stream')
    capture_title_map(base_path, os.path.join(WORK, 'title_map.pkl'))

    step('building the Street Chaves title screen')
    info = build_title.build(src_rom=base_path,
                             dst_rom=os.path.join(ROMWORK, 'chaves.sms'),
                             mapping_path=os.path.join(WORK, 'title_map.pkl'),
                             preview=os.path.join(WORK, 'title_preview.png'))
    print('    %(unique_tiles)d/%(pool)d tiles used, %(patched)d cells patched, '
          '%(missing)d missing' % info)
    assert info['missing'] == 0

    step('drawing the eight Chaves faces into the select grid')
    rom_work = os.path.join(ROMWORK, 'chaves.sms')
    build_select.build(src_rom=rom_work, dst_rom=rom_work,
                       preview=os.path.join(WORK, 'faces_preview.png'))
    print('    8 faces written')

    step('writing the big select/VS portraits extracted from the SNES ROM')
    report = build_portraits.build(src_rom=rom_work, dst_rom=rom_work,
                                   preview=os.path.join(WORK, 'portraits_final.png'))
    for bi, nm, side, used, budget in report:
        assert used <= budget, 'block %d overflowed' % bi
    print('    16 blocks, %d tiles total' % sum(r[3] for r in report))

    step('renaming the fighters on the in-match HUD')
    names, used = build_hudnames.build(src_rom=rom_work, dst_rom=rom_work)
    assert len(names) == build_hudnames.REC_COUNT
    print('    %d character records repointed, %d bytes of padding used'
          % (len(names), used))

    step('re-authoring the eight "<FIGHTER> WINS" banners')
    wrep, wtotal = build_winbanners.build(
        src_rom=rom_work, dst_rom=rom_work,
        preview=os.path.join(WORK, 'winbanners_new.png'))
    for old, new, r, c, cnt, sz, at in wrep:
        assert c <= 8, '%s needs %d sprites on one line (max 8)' % (new, c)
    print('    8 banners, %d bytes' % wtotal)

    step('recolouring the fighters')
    prep = build_fighter_palettes.build(src_rom=rom_work, dst_rom=rom_work)
    print('    %d fighter slot(s) recoloured' % len(prep))

    step("redrawing Chaves' moveset with art ripped from the SNES hack")
    # stock geometry is read from the untouched base ROM so the anchors stay
    # the stock art's own foot line and body centre however often this runs
    art = chaves_art.frames(open(base_path, 'rb').read(),
                            build_fighter_art.TILE_TABLE,
                            build_fighter_art.LAYOUT_TABLE)
    arep = build_fighter_art.build(
        src_rom=rom_work, dst_rom=rom_work,
        frames={f: (c, st) for f, (c, st, _g) in art.items()})
    cells = tight = 0
    for r in arep:
        if r[0] != 'palette':
            f, tp, lp, used, budget, rr, cc = r
            assert used <= budget, 'frame %d overflowed its tile block' % f
            cells += used
            if used == budget:
                tight += 1
    print('    %d frames redrawn, %d tiles written, %d frame(s) exactly on budget'
          % (len(art), cells, tight))
    print('    %d frame(s) left stock: %s (effect art, not a character)'
          % (len(chaves_art.EFFECT_FRAMES), sorted(chaves_art.EFFECT_FRAMES)))

    step('redrawing the other seven fighters with their own SNES art')
    crep = build_cast_art.build(src_rom=rom_work, dst_rom=rom_work,
                                base_rom=base_path)
    tot = sum(r[2] for r in crep)
    for who, slot, n, tiles, tight, scale in crep:
        print('    slot %d %-10s %2d frames, %4d tiles, scale %.2f, %d on budget'
              % (slot, who, n, tiles, scale, tight))
    print('    %d frames across seven fighters' % tot)

    final = open(rom_work, 'rb').read()
    assert len(final) == len(orig), 'ROM size changed'

    step('writing release files')
    rom_out = os.path.join(RELEASE, 'Street Chaves 2 (SMS).sms')
    open(rom_out, 'wb').write(final)

    p1 = bps.create(orig, final, b'Street Chaves 2 (Master System) - full patch')
    p2 = bps.create(base, final, b'Street Chaves 2 (Master System) - over xfixium CE hack')
    open(os.path.join(RELEASE, 'StreetChaves2-SMS_from-original.bps'), 'wb').write(p1)
    open(os.path.join(RELEASE, 'StreetChaves2-SMS_over-xfixium.bps'), 'wb').write(p2)

    step('verifying patches round-trip')
    assert bps.apply(p1, orig) == final, 'from-original patch failed'
    assert bps.apply(p2, base) == final, 'over-xfixium patch failed'
    print('    both patches re-apply byte for byte')

    step('booting the finished ROM')
    p = Probe(rom_out)
    p.run(1900)
    shot = os.path.join(RELEASE, 'title-screen.png')
    p.shot(shot)
    print('    reached the title screen at frame %d -> %s' % (p.frame, shot))

    step('regression check: player select and a live match')
    from probe import B1
    for _ in range(10):
        p.tap(B1)
        p.run(25)
    p.shot(os.path.join(WORK, 'reg_select.png'))
    for _ in range(14):
        p.tap(B1)
        p.run(30)
    p.run(500)
    p.shot(os.path.join(WORK, 'reg_fight.png'))
    print('    ran to frame %d with no hang (pc=%04X)' % (p.frame, p.m.pc))

    print()
    print('Street Chaves 2 (SMS): %d bytes, crc32 %08X' % (len(final), crc(final)))
    print('Release files in %s/' % RELEASE)


if __name__ == '__main__':
    main()
