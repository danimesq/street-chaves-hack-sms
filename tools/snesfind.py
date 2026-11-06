import _env  # noqa: F401
"""Locate uncompressed 4bpp pictures inside the SNES ROM.

A real picture stored as linear 8x8 tiles stays continuous *across* tile
boundaries: the last pixel column of one tile resembles the first column of
the next.  Noise, code, or a picture read at the wrong width does not.  So for
a candidate offset and tile width we compare

    seam     = mean |p(x=8k-1, y) - p(x=8k, y)|        across tile joins
    interior = mean |p(x,   y) - p(x+1, y)|            inside tiles

and rank by seam / interior.  Values near 1.0 mean the width is right and the
region really is a picture; noise scores well above 1.
"""
BITS = [[(b >> (7 - i)) & 1 for i in range(8)] for b in range(256)]


def row_pixels(data, base, y, out):
    """Decode one 8-pixel row of a SNES 4bpp tile into out (list of 8)."""
    b0 = BITS[data[base + y * 2]]
    b1 = BITS[data[base + y * 2 + 1]]
    b2 = BITS[data[base + 16 + y * 2]]
    b3 = BITS[data[base + 16 + y * 2 + 1]]
    for x in range(8):
        out[x] = b0[x] | (b1[x] << 1) | (b2[x] << 2) | (b3[x] << 3)


def score(data, off, wtiles, htiles=10, sample_rows=(2, 5)):
    n = wtiles * htiles * 32
    if off + n > len(data):
        return None
    seam = seamn = inter = intern = 0
    buf = [0] * 8
    line = [0] * (wtiles * 8)
    for r in range(htiles):
        rowbase = off + r * wtiles * 32
        for y in sample_rows:
            for t in range(wtiles):
                row_pixels(data, rowbase + t * 32, y, buf)
                line[t * 8:t * 8 + 8] = buf
            for i in range(len(line) - 1):
                d = abs(line[i] - line[i + 1])
                if (i % 8) == 7:
                    seam += d
                    seamn += 1
                else:
                    inter += d
                    intern += 1
    if not intern or not seamn:
        return None
    im = inter / intern
    sm = seam / seamn
    if im < 0.25:          # essentially flat -> not interesting
        return None
    return sm / im, im, sm


def scan(data, start, end, widths=(8, 12, 16, 24, 32), step=0x1000, htiles=10):
    out = []
    for off in range(start, end, step):
        best = None
        for w in widths:
            s = score(data, off, w, htiles)
            if s and (best is None or s[0] < best[0]):
                best = (s[0], w, s[1])
        if best:
            out.append((best[0], off, best[1], best[2]))
    out.sort()
    return out


def sym_score(data, off, wtiles, htiles=10, nrows=8):
    """Mirror symmetry of a wtiles x htiles block: low = face-like."""
    need = wtiles * htiles * 32
    if off + need > len(data):
        return None
    wpx = wtiles * 8
    half = wpx // 2
    buf = [0] * 8
    line = [0] * wpx
    sym = symn = inter = intern = 0
    step = max(1, (htiles * 8) // nrows)
    for y in range(2, htiles * 8, step):
        r, yy = divmod(y, 8)
        rowbase = off + r * wtiles * 32
        for t in range(wtiles):
            row_pixels(data, rowbase + t * 32, yy, buf)
            line[t * 8:t * 8 + 8] = buf
        for i in range(half):
            sym += abs(line[i] - line[wpx - 1 - i])
            symn += 1
        for i in range(wpx - 1):
            inter += abs(line[i] - line[i + 1])
            intern += 1
    if not symn or not intern:
        return None
    im = inter / intern
    if im < 0.35 or im > 2.6:
        return None
    return sym / symn, im


def solid_score(data, off, ntiles=256):
    """Fraction of non-transparent (colour != 0) pixels over a tile run."""
    if off + ntiles * 32 > len(data):
        return None
    nz = tot = 0
    buf = [0] * 8
    for t in range(ntiles):
        base = off + t * 32
        for y in (1, 3, 5, 7):
            row_pixels(data, base, y, buf)
            for v in buf:
                tot += 1
                if v:
                    nz += 1
    return nz / tot
