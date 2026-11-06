"""Drive the SNES hack through a scripted session and harvest Chaves poses.

One `shot` writes NAME.{ppm,vram,cgram,oam,ppu} -- about 430 KB each, so a few
hundred of them would bury the workspace.  This runs a batch, renders every
shot down to a small transparent PNG of Chaves alone, records his bounding box
on screen, and then deletes the raw dump directory.

Two things learned the hard way about capturing from a live match:

  * input is swallowed for roughly the first 520 frames of a round, so an
    action burst scheduled any earlier records nothing but the idle stance;
  * sampling on the exact frame an animation advances catches the PPU
    mid-DMA and yields a sprite with detached limbs and stray blocks.  Those
    are discarded afterwards by `looks_broken`, which is why animations are
    sampled every frame and the clean ones picked later.
"""
import os
import pickle
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: F401,E402
import snes_obj  # noqa: E402

EMU = 'emu'
ROM = 'src/ex/Street Chaves 2 - [snesforever.com.br].sfc'
POSES = 'work/poses'

# The roster is a 4x4 grid, two rows used.  The cursor starts on CHAVES, so a
# character is reached by stepping DOWN then RIGHT from there.
ROSTER = {
    'chaves':    (0, 0), 'nhonho':    (0, 1), 'florinda': (0, 2), 'madruga': (0, 3),
    'quico':     (1, 0), 'chiquinha': (1, 1), 'barriga':  (1, 2), 'girafales': (1, 3),
}

# Which OBJ palette the player-1 fighter is drawn with.  This is a property of
# the player slot, not of the character, so it is 4 for everyone.
P1_OBJ_PAL = 4


def preamble(who='chaves'):
    """title -> start -> start -> walk the cursor to `who` -> pick -> wait out
    the round intro.  Input is swallowed for ~520 frames after the round
    starts, hence the trailing `run 560`."""
    row, col = ROSTER[who]
    nav = []
    for _ in range(row):
        nav += ['tap DOWN 6', 'run 20']
    for _ in range(col):
        nav += ['tap RIGHT 6', 'run 20']
    return (['run 720', 'tap START 8', 'run 150', 'tap START 8', 'run 160']
            + nav + ['tap A 8', 'run 150', 'run 560'])


PREAMBLE = preamble('chaves')


def run_batch(tag, body, keep_dumps=False, who='chaves'):
    """body: list of script lines after the preamble.  -> {name: (png, box)}"""
    os.makedirs(POSES, exist_ok=True)
    script = os.path.join(EMU, 'sc_%s.txt' % tag)
    dumps = os.path.join(EMU, 'dump_%s' % tag)
    os.makedirs(dumps, exist_ok=True)
    open(script, 'w').write('\n'.join(preamble(who) + body) + '\n')

    # workspace snapshots do not preserve the executable bit
    exe = os.path.join(EMU, 'snestrace')
    os.chmod(exe, os.stat(exe).st_mode | 0o111)
    subprocess.run(['./snestrace', os.path.join('..', ROM),
                    os.path.basename(script), os.path.basename(dumps)],
                   cwd=EMU, check=True, capture_output=True)

    found = {}
    for f in sorted(os.listdir(dumps)):
        if not f.endswith('.oam'):
            continue
        name = f[:-4]
        img, box = snes_obj.render(dumps, name, palettes={P1_OBJ_PAL})
        if box is None:
            continue
        out = os.path.join(POSES, '%s_%s.png' % (tag, name))
        img.crop(box).save(out)
        found['%s_%s' % (tag, name)] = (out, box)
    if not keep_dumps:
        shutil.rmtree(dumps)
    return found


def looks_broken(png):
    """A mid-DMA capture shows as pieces floating away from the main body.
    Flood fill the alpha mask and call it broken when the largest connected
    blob holds less than 80% of the pixels, or the sprite is absurdly wide."""
    from PIL import Image
    im = Image.open(png).convert('RGBA')
    w, h = im.size
    a = [[1 if im.getpixel((x, y))[3] > 127 else 0 for x in range(w)] for y in range(h)]
    total = sum(map(sum, a))
    if total == 0:
        return True
    best, seen = 0, [[False] * w for _ in range(h)]
    for sy in range(h):
        for sx in range(w):
            if not a[sy][sx] or seen[sy][sx]:
                continue
            stack, n = [(sx, sy)], 0
            seen[sy][sx] = True
            while stack:
                x, y = stack.pop()
                n += 1
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1),
                               (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and a[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            best = max(best, n)
    return best < 0.80 * total or w > 110 or h > 110


def save_index(index, path='work/pose_index.pkl'):
    pickle.dump(index, open(path, 'wb'))


def load_index(path='work/pose_index.pkl'):
    return pickle.load(open(path, 'rb'))
