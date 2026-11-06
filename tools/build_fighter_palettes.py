import _env  # noqa: F401
"""Recolour the in-match fighters to the Chaves cast.

Street Fighter II on the Master System draws the two fighters through
*different* paths: one is composited into the background layer (that is what
the tile-merge routine at $313F is for) and the other is drawn as hardware
sprites. The Master System has one background palette and one sprite palette,
so each fighter carries two colour sets:

    background side : 16 bytes, near the start of the fighter's tile bank
    sprite side     : 12 bytes, just past the fighter's layout pointer table

The sprite set belongs to the fighter alone, so it is safe to rewrite. The
background set is NOT: it is shared with the stage, which draws its own
scenery out of the same entries 2..11. Repainting it turns the bamboo fence
red along with the fighter, so the background side is left stock here. Giving
that fighter Chaves colours means remapping pixel indices inside his tiles
instead of touching the palette -- the next job, not this one.

Both sets use the same index layout, which is what makes a palette swap worth
doing at all: one twelve-byte write restyles all of a fighter's frames at once.

    0, 1    transparent and the black outline
    2, 3    headband / head accessory
    4 - 7   the outfit, dark to light
    8 - 11  skin, dark to light

Colours are Master System CRAM bytes, 0b00BBGGRR with two bits per channel.

Only slot 0 is remapped so far: Ryu becomes Chaves, red shirt and green cap.
The other seven need their index roles checked individually first -- Blanka's
set, for instance, is not a skin ramp at all -- so they are left stock rather
than guessed at.
"""

# (background palette, sprite palette) for each fighter slot.  The background
# address is recorded for reference only; it is deliberately not written.
SLOTS = {
    0: (0x038C00, 0x046ADC),
}

# slot -> new entries 2..11 of the sprite set.
# Chaves: green cap, red shirt, skin left as it was.
RECOLOUR = {
    0: [0x04, 0x08,                     # cap, shadow and light
        0x01, 0x02, 0x03, 0x07,         # shirt, dark to light
        0x01, 0x06, 0x1B, 0x2F],        # skin
}


def build(src_rom='romwork/chaves.sms', dst_rom='romwork/chaves.sms'):
    rom = bytearray(open(src_rom, 'rb').read())
    report = []
    for slot, (bg_at, spr_at) in SLOTS.items():
        spr_new = RECOLOUR[slot]
        assert len(spr_new) == 10
        before = bytes(rom[spr_at:spr_at + 12])
        # entries 0 and 1 (transparent, outline) stay put
        rom[spr_at + 2:spr_at + 12] = bytes(spr_new)
        report.append((slot, bg_at, spr_at, before,
                       bytes(rom[spr_at:spr_at + 12])))
    open(dst_rom, 'wb').write(bytes(rom))
    return report


if __name__ == '__main__':
    for slot, bg, spr, old, new in build():
        print('  slot %d  sprite palette %06X (bg set %06X left stock)'
              % (slot, spr, bg))
        print('     %s' % ' '.join('%02X' % v for v in old))
        print('  -> %s' % ' '.join('%02X' % v for v in new))
