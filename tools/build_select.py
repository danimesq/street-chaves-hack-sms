import _env  # noqa: F401
"""Insert the Chaves cast into the SMS PLAYER SELECT face grid."""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from selectgfx import write_face, read_face, PAL1, CHAVES_ORDER
from chaves_faces import build_all, NAMES
from PIL import Image, ImageDraw


def build(src_rom='romwork/chaves.sms', dst_rom='romwork/chaves.sms',
          preview='work/select_faces.png'):
    rom = bytearray(open(src_rom, 'rb').read())
    faces = build_all()
    assert NAMES == CHAVES_ORDER, (NAMES, CHAVES_ORDER)
    for slot, mat in enumerate(faces):
        write_face(rom, slot, mat)
    open(dst_rom, 'wb').write(bytes(rom))

    if preview:
        Z = 8
        sheet = Image.new('RGB', (4 * (24 * Z + 10) + 10,
                                  2 * (32 * Z + 24) + 10), (18, 18, 18))
        d = ImageDraw.Draw(sheet)
        for s in range(8):
            im = read_face(bytes(rom), s).resize((24 * Z, 32 * Z), Image.NEAREST)
            r, c = divmod(s, 4)
            x = 10 + c * (24 * Z + 10)
            y = 10 + r * (32 * Z + 24)
            d.text((x, y), '%d %s' % (s, NAMES[s]), fill=(255, 220, 60))
            sheet.paste(im, (x, y + 18))
        sheet.save(preview)
    return dst_rom


if __name__ == '__main__':
    print('wrote', build())
