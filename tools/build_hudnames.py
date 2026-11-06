import _env  # noqa: F401
"""Rename the fighters on the in-match HUD.

Above each health bar the game spells the fighter's name one 8x8 glyph at a
time out of an A-Z font at ROM 0x0046CA (and a second copy at 0x004E2C), using
a NUL-terminated ASCII string.  The eight original strings are packed at
0x003FB5:

    RYU\\0BISON\\0SAGAT\\0CHUNLI\\0BLANKA\\0KEN\\0GUILE\\0BALROG\\0

They are reached through a table of thirteen 23-byte character records that
starts at 0x003E97; each record holds its name pointer at +5, so the pointers
sit at 0x003E9C + k*23.  Several characters own two records, which is why
thirteen records cover eight names.

The Chaves names are longer than the originals (57 characters against 39), so
they cannot be written over the top.  They go into the large run of padding at
0x005CD3 instead -- still inside the first 32 KB, which the Z80 sees 1:1 at
slot 0/1, so the 16-bit pointers stay valid -- and the records are repointed.

The font has no space or full stop, so every name has to be a single word.
"""
import os

REC0 = 0x003E9C        # first name pointer
REC_STRIDE = 23
REC_COUNT = 13
FREE = 0x005CD3        # 8,989 bytes of 0x00 padding, ends at the SMS header
FREE_END = 0x007FF0

# original HUD string -> Chaves replacement
RENAME = {
    'RYU': 'CHAVES',
    'KEN': 'QUICO',
    'CHUNLI': 'CHIQUINHA',
    'GUILE': 'MADRUGA',
    'BISON': 'BARRIGA',
    'SAGAT': 'GIRAFALES',
    'BALROG': 'NHONHO',
    'BLANKA': 'FLORINDA',
}


def read_cstr(rom, off, limit=24):
    out = []
    while len(out) < limit and rom[off] != 0:
        out.append(chr(rom[off]))
        off += 1
    return ''.join(out)


def build(src_rom='romwork/chaves.sms', dst_rom='romwork/chaves.sms'):
    rom = bytearray(open(src_rom, 'rb').read())

    # the padding we are about to use really must be padding
    assert all(b == 0 for b in rom[FREE:FREE_END]), 'free space is not free'

    # lay the new strings out once, de-duplicated
    offsets = {}
    cur = FREE
    for new in dict.fromkeys(RENAME.values()):
        assert new.isalpha() and new.isupper(), new
        offsets[new] = cur
        rom[cur:cur + len(new)] = new.encode('ascii')
        rom[cur + len(new)] = 0
        cur += len(new) + 1
    assert cur < FREE_END, 'names overflowed the padding'

    report = []
    for k in range(REC_COUNT):
        pa = REC0 + k * REC_STRIDE
        ptr = rom[pa] | (rom[pa + 1] << 8)
        old = read_cstr(rom, ptr)
        assert old in RENAME, 'record %d points at %04X (%r), not a known name' % (
            k, ptr, old)
        new = RENAME[old]
        dst = offsets[new]
        rom[pa] = dst & 0xFF
        rom[pa + 1] = dst >> 8
        report.append((k, old, new, dst))

    open(dst_rom, 'wb').write(bytes(rom))
    return report, cur - FREE


if __name__ == '__main__':
    rep, used = build()
    for k, old, new, dst in rep:
        print('  record %2d  %-7s -> %-9s @ %04X' % (k, old, new, dst))
    print('  %d bytes of padding used at %04X' % (used, FREE))
