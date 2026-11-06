"""BPS patch apply/create (beat v1 format)."""
import struct
import zlib


def _rv(d, i):
    data = 0
    shift = 1
    while True:
        x = d[i]
        i += 1
        data += (x & 0x7F) * shift
        if x & 0x80:
            break
        shift <<= 7
        data += shift
    return data, i


def _wv(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            break
        out.append(x)
        n -= 1
    return bytes(out)


def info(patch: bytes):
    assert patch[:4] == b'BPS1', 'not a BPS patch'
    i = 4
    ssz, i = _rv(patch, i)
    tsz, i = _rv(patch, i)
    msz, i = _rv(patch, i)
    meta = patch[i:i + msz]
    sc, tc, pc = struct.unpack('<III', patch[-12:])
    return dict(source_size=ssz, target_size=tsz, metadata=meta,
                source_crc=sc, target_crc=tc, patch_crc=pc)


def apply(patch: bytes, src: bytes) -> bytes:
    assert patch[:4] == b'BPS1'
    i = 4
    ssz, i = _rv(patch, i)
    tsz, i = _rv(patch, i)
    msz, i = _rv(patch, i)
    i += msz
    sc, tc, _ = struct.unpack('<III', patch[-12:])
    if len(src) != ssz or (zlib.crc32(src) & 0xFFFFFFFF) != sc:
        raise ValueError('source ROM does not match this patch')
    out = bytearray(tsz)
    op = srel = trel = 0
    end = len(patch) - 12
    while i < end:
        v, i = _rv(patch, i)
        action = v & 3
        length = (v >> 2) + 1
        if action == 0:
            out[op:op + length] = src[op:op + length]
            op += length
        elif action == 1:
            out[op:op + length] = patch[i:i + length]
            i += length
            op += length
        elif action == 2:
            dv, i = _rv(patch, i)
            srel += (-1 if dv & 1 else 1) * (dv >> 1)
            for _ in range(length):
                out[op] = src[srel]
                op += 1
                srel += 1
        else:
            dv, i = _rv(patch, i)
            trel += (-1 if dv & 1 else 1) * (dv >> 1)
            for _ in range(length):
                out[op] = out[trel]
                op += 1
                trel += 1
    if (zlib.crc32(out) & 0xFFFFFFFF) != tc:
        raise ValueError('patched output failed its checksum')
    return bytes(out)


def create(src: bytes, tgt: bytes, metadata: bytes = b'') -> bytes:
    """Simple but valid BPS writer: emits SourceRead runs where the bytes
    already match and TargetRead literals elsewhere."""
    body = bytearray()
    body += b'BPS1'
    body += _wv(len(src))
    body += _wv(len(tgt))
    body += _wv(len(metadata))
    body += metadata
    n = len(tgt)
    i = 0
    while i < n:
        same = i < len(src) and src[i] == tgt[i]
        j = i
        if same:
            while j < n and j < len(src) and src[j] == tgt[j]:
                j += 1
            body += _wv(((j - i - 1) << 2) | 0)
        else:
            while j < n and not (j < len(src) and src[j] == tgt[j]):
                j += 1
            body += _wv(((j - i - 1) << 2) | 1)
            body += tgt[i:j]
        i = j
    body += struct.pack('<II', zlib.crc32(src) & 0xFFFFFFFF,
                        zlib.crc32(tgt) & 0xFFFFFFFF)
    body += struct.pack('<I', zlib.crc32(bytes(body)) & 0xFFFFFFFF)
    return bytes(body)
