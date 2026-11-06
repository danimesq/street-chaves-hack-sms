import _env  # noqa: F401
"""Render big swathes of the SNES ROM as 4bpp tile strips for visual search."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw     # noqa: E402
from snesgfx import snes4bpp_to_img  # noqa: E402


def sweep(data, start, end, out, cols=16, strip_rows=100, nstrips=10, scale=1):
    """Lay the range out as vertical strips side by side, left to right."""
    bytes_per_strip = cols * strip_rows * 32
    strips = []
    off = start
    while off < end and len(strips) < nstrips:
        n = min(bytes_per_strip, end - off)
        img = snes4bpp_to_img(data, off, n // 32, cols=cols).convert('RGB')
        strips.append((off, img))
        off += bytes_per_strip
    if not strips:
        return None, off
    w = max(i.width for _, i in strips)
    h = max(i.height for _, i in strips)
    sheet = Image.new('RGB', (len(strips) * (w + 6) + 6, h + 22), (16, 16, 16))
    d = ImageDraw.Draw(sheet)
    for i, (o, img) in enumerate(strips):
        x = 6 + i * (w + 6)
        d.text((x, 4), '%06X' % o, fill=(255, 220, 60))
        sheet.paste(img, (x, 20))
    if scale != 1:
        sheet = sheet.resize((int(sheet.width * scale), int(sheet.height * scale)),
                             Image.NEAREST)
    sheet.save(out)
    return sheet.size, off
