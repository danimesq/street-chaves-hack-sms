"""Build release/street-chaves-2-source.zip.

Deliberately excludes every ROM image -- the Tec Toy original, xfixium's
hacked base, the SNES hack and our own build are all copyrighted game data.
The .bps patches carry only our changes and are useless without a legally
obtained original, so those do ship.

Includes the small pickles the build reads (the title tilemap, the HUD glyph
set, the solved pose assignment) because without them `make.py` stops partway
-- that is not a theory, the first package was tested by extracting it into a
clean directory and running the build, which failed on a missing glyphs.pkl.
Run with --verify to repeat that test.
"""
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = 'street-chaves-2'
OUT = os.path.join(ROOT, 'release', NAME + '-source.zip')

DIRS = ['docs', 'tools', 'assets', 'pylibs', 'rust', 'work/poses', 'work/snesport',
        'emu/resources']
FILES = ['README.md', 'PACKAGE.md', 'make.py', 'requirements.txt',
         'work/cast_assign.pkl',    # pose + scale per fighter
         'work/title_map.pkl',      # title screen name-table layout
         'work/glyphs.pkl',         # HUD font glyphs for the win banners
         'emu/main.c', 'emu/trace_main.c', 'emu/tracing.c', 'emu/tracing.h',
         'emu/Makefile', 'emu/README.md', 'emu/LICENSE.txt',
         'release/StreetChaves2-SMS_from-original.bps',
         'release/StreetChaves2-SMS_over-xfixium.bps',
         'release/title-screen.png']
GLOBS = ['emu/sc*.txt']
SKIP = ('__pycache__', '.pyc', '.git')


def _add(z, abs_path, rel):
    if any(s in abs_path for s in SKIP):
        return 0
    z.write(abs_path, os.path.join(NAME, rel))
    return 1


def build():
    import glob
    n = 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in FILES:
            p = os.path.join(ROOT, rel)
            if os.path.exists(p):
                n += _add(z, p, rel)
        for pat in GLOBS:
            for p in glob.glob(os.path.join(ROOT, pat)):
                n += _add(z, p, os.path.relpath(p, ROOT))
        for d in DIRS:
            base = os.path.join(ROOT, d)
            for dirpath, dirnames, filenames in os.walk(base):
                dirnames[:] = [x for x in dirnames if x not in ('__pycache__', '.git')]
                for f in sorted(filenames):
                    p = os.path.join(dirpath, f)
                    n += _add(z, p, os.path.relpath(p, ROOT))
    assert not any(OUT.endswith(e) for e in ('.sms', '.sfc'))
    with zipfile.ZipFile(OUT) as z:
        bad = [i for i in z.namelist() if i.endswith(('.sms', '.sfc'))]
    assert not bad, 'ROM images leaked into the package: %s' % bad
    return n, os.path.getsize(OUT)


def verify():
    """Extract into a clean directory, drop the two inputs in, build, and
    check the CRC matches the shipped ROM."""
    import zlib
    work = os.path.join(ROOT, '_verify')
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    with zipfile.ZipFile(OUT) as z:
        z.extractall(work)
    top = os.path.join(work, NAME)
    os.makedirs(os.path.join(top, 'src', 'ex'), exist_ok=True)
    for f in ("Street Fighter II' (Brazil) (En).sms", 'sf2_hack.bps'):
        shutil.copy(os.path.join(ROOT, 'src', 'ex', f),
                    os.path.join(top, 'src', 'ex', f))
    r = subprocess.run([sys.executable, 'make.py'], cwd=top,
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit('package does not build')
    rom = open(os.path.join(top, 'release', 'Street Chaves 2 (SMS).sms'), 'rb').read()
    got = zlib.crc32(rom) & 0xFFFFFFFF
    want = zlib.crc32(open(os.path.join(
        ROOT, 'release', 'Street Chaves 2 (SMS).sms'), 'rb').read()) & 0xFFFFFFFF
    shutil.rmtree(work, ignore_errors=True)
    assert got == want, 'rebuilt %08X, expected %08X' % (got, want)
    return got


if __name__ == '__main__':
    count, size = build()
    print('%s\n  %d files, %.1f MB' % (OUT, count, size / 1e6))
    if '--verify' in sys.argv:
        print('  rebuilt from a clean extract: crc32 %08X' % verify())
