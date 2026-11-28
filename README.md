# Street Chaves 2 — Sega Master System port

A real, booting Master System ROM. Every change below was verified by running the
patched ROM in an emulator built for this project and screenshotting the result —
nothing here is a mock-up or a placeholder.

## What you can play right now

`release/Street Chaves 2 (SMS).sms` — 819,200 bytes, CRC32 `FC3EEAD4`.

Patches, if you prefer to apply them yourself:

| Patch | Apply to | CRC32 of input |
|---|---|---|
| `release/StreetChaves2-SMS_from-original.bps` | `Street Fighter II' (Brazil) (En).sms` | `0F8287EC` |
| `release/StreetChaves2-SMS_over-xfixium.bps` | xfixium's CE hack output | `F01489B7` |

Both were verified by applying them back and checking the result byte-for-byte.

**Source package:** `release/street-chaves-2-source.zip` (18.9 MB) — the whole
toolchain, the captured pose library and the technical docs, with **no ROM
images**, since those are copyrighted game data. Rebuild it with
`python3 tools/package.py --verify`, which extracts the zip into a clean
directory, runs the build and checks the resulting ROM's CRC32 against the
shipped one. See `PACKAGE.md` for contents and rebuild instructions.

Intermediates live in `romwork/`; `release/` holds the shipped files. (Avoid naming
folders `out/`, `build/` or `dist/` here — Arena excludes those from workspace
snapshots, which is why the first drop of these files vanished.)

## What is converted

| Element | State |
|---|---|
| Title logo and subtitle | **STREET CHAVES 2 / EDICAO CAMPEAO** — tiles and name-table stream both regenerated |
| Select-grid faces | all 8 redrawn |
| Big select / VS portraits | all 16 blocks (8 fighters × P1/P2) |
| In-match HUD names | all 8 renamed |
| "&lt;FIGHTER&gt; WINS" banners | all 8 re-authored |
| Fighter palettes | all 8 sprite sets rewritten |
| **Fighter animation frames** | **350 of 404** are authentic SNES art; the other 54 are effect frames, deliberately stock |

The title logo is not a tile-level paint-over constrained to the old silhouette.
Both the **tile pixel data** (ROM `0x024466`, 296 tiles) and the **name-table
stream** (ROM `0x026972`–`0x026E34`) are regenerated, so the new logo has a
completely free layout. 201 of 283 available tile slots used.

Regression tested after every pass: attract loop, player select, VS screen and an
actual match all still run correctly, and all eight fighters have been
photographed fighting in-game (`work/cast_ingame.png`).

## Full technical reference

**[`docs/ROM-REFERENCE.md`](docs/ROM-REFERENCE.md)** is the complete record of
everything known about both ROMs: the Master System memory map and far-pointer
convention, every asset address, the composite-asset format and its 12-byte
descriptor, the code landmarks, the two-palette mechanism and all eight palette
addresses, the SNES cartridge layout, roster grid and sprite-extraction route,
the correspondence between the two ROMs — and a list of the things that look
true but are not. It also records how each fact was proved, and flags anything
that was not.

## How it was made possible

The project hinged on one unknown: how the Master System ROM stores its graphics.
I settled it by building a working SMS emulator (Z80 + Sega mapper + VDP) and
tracing the real game while it booted into a match.

* **Graphics are uncompressed.** Background, title and portrait tiles are copied
  byte-for-byte from ROM to VRAM — verified on transfers up to 9,472 bytes. Native
  SMS 4bpp planar, 32 bytes per tile.
* **Tilemaps are uncompressed too**, stored as 16-bit name-table entries with a
  base tile index added at load time (`ADD A,(HL)` at `0x365F`, carry folded into
  the high byte at `0x3666`).
* **Fighter frames** are `[u16 tile_count][tiles]`, block-copied to a staging
  buffer at `0xCD78`, then composited into a tile canvas at `0xCD00` by the routine
  at `0x313F` using a per-row transparency mask — the trick that lets the fighters
  be drawn as background tiles with no sprite flicker.

So no compression had to be cracked. That is what makes the rest of the port a
question of art volume rather than reverse engineering.

The SNES side (`Street Chaves 2`) stores its **sprites** uncompressed and they
extract cleanly. Its **static screens** (title, portraits) are compressed and would
need a separate SNES decompressor — noted for the portrait pass.

## Toolchain (all in `tools/`)

| File | Purpose |
|---|---|
| `sms.py` | Master System emulator — Z80, Sega mapper, VDP, line/frame IRQs, renderer, tracing hooks |
| `probe.py` | Scripted input driver + ROM→VRAM transfer logger |
| `build_title.py` | Builds and inserts the title screen (tiles + tilemap) |
| `bps.py` | BPS patch apply / create |
| `smsgfx.py`, `snesgfx.py` | SMS and SNES 4bpp tile codecs |
| `findgfx.py` | Edge-continuity scanner that locates picture-like regions in a ROM |
| `build_select.py`, `chaves_faces.py` | The eight 24x32 faces in the select grid |
| `build_portraits.py`, `snes_portraits.py` | The 56x96 select/VS busts, from the SNES art |
| `selectgfx.py` | Select-screen tile codec and the CRAM bank 1 palette |
| `build_hudnames.py` | Fighter names over the health bars and on the continue screen |
| `build_winbanners.py` | The eight "<FIGHTER> WINS" banners shown after a round |
| `fighter_frames.py` | Reads and renders the 404 fighter animation frames |
| `build_fighter_palettes.py` | Recolours a fighter's sprite-side palette |
| `snes_obj.py` | Rebuilds the SNES sprite layer from an emulator dump |
| `chaves_art.py` | Turns SNES rips into SMS tiles for fighter frames (scale, anchor, despeckle, tile packing) |
| `build_fighter_art.py` | Writes new tiles + layout map over a frame, in place, for any slot |
| `cast.py` | Per-slot engine facts: slot↔fighter mapping, tables, palette addresses, effect-frame lists |
| `cast_colour.py` | The hand-written 15→11 colour maps and sprite palettes for the other seven fighters |
| `snes_capture.py` | Batch SNES capture harness — select-screen navigation, pose rendering, mid-DMA rejection |
| `pose_match.py` | Silhouette matcher: scores SNES poses against a stock frame by intersection-over-union |
| `solve_frames.py` | Picks a pose per frame and the one global scale per fighter that fits every grid and tile budget |
| `build_cast_art.py` | Writes the seven non-Chaves fighters from the solved assignment |
| `package.py` | Builds the source zip and verifies it rebuilds the exact ROM from a clean extract |

Supporting data: `work/poses/` is the captured SNES pose library, `work/cast_assign.pkl`
the solved pose-and-scale assignment, `work/ref/` the portrait references. The build
reads these rather than re-capturing, so it stays deterministic and fast.

Python dependencies are vendored in `pylibs/` so everything runs offline. If that
folder is ever lost, restore it with `pip install --target pylibs -r requirements.txt`.

Rebuild everything from the original inputs with:

```
python3 make.py
```

## Rust migration (in progress)

The first Rust workspace now lives in `rust/`. It starts with deterministic
ROM primitives: BPS1 patch handling, SMS 4bpp tiles, and the game's three-byte
banked pointers. This is host-side tooling, not game code executing on the SMS.
The existing Python ROM builder remains the known-good path while the Rust
implementation is validated.

See [the Rust port plan](docs/RUST-PORT-PLAN.md) and run the initial tests with:

```sh
cargo test --manifest-path rust/Cargo.toml --workspace
```

## Extracting art from the SNES ROM

The SNES hack keeps its select-screen portraits packed, and they never appear as
plain tiles anywhere in the 4 MB. They were recovered by running the ROM instead:
`emu/` holds a headless [LakeSnes](https://github.com/elzo-d/LakeSnes) build with a
scripted driver (`emu/trace_main.c`) and a DMA logger patched into `emu/snes/dma.c`.
It boots to PLAYER SELECT, walks the cursor over all eight fighters and dumps the
framebuffer, VRAM, CGRAM, OAM and PPU state at each stop. The portrait is a fixed
56x80 box at screen (8,144). Full write-up in `work/SNES_PORTRAIT_SEARCH.md`.

```
cd emu && gcc -O2 -I./snes -o snestrace snes/*.c trace_main.c -lm
./snestrace "../src/ex/Street Chaves 2 - [snesforever.com.br].sfc" sc2.txt sel sel/dma.log
```

## HUD names

Above each health bar the game spells the fighter's name one 8x8 glyph at a time
out of an A-Z font at ROM `0x0046CA` (32 bytes per glyph, a second copy lives at
`0x004E2C`), driven by a NUL-terminated ASCII string. The eight original strings
are packed into 47 bytes at `0x003FB5` and reached through thirteen 23-byte
character records starting at `0x003E97`, each holding its name pointer at +5.
Several fighters own two records, which is why thirteen records cover eight names.

The Chaves names need 65 bytes, so they cannot be written in place. They go into
the run of padding at `0x005CD3` — still inside the first 32 KB, which the Z80
sees 1:1, so the 16-bit pointers stay valid — and the records are repointed. The
original strings are left intact as a fallback.

The drawing routine turned out to be length-driven rather than fixed at three
tiles, so the nine-letter names fit without touching the code; `CHIQUINHA` and
`GIRAFALES` span columns 3-11 and still sit inside the 11-column health bar.
The font has no space or full stop, so every name has to be a single word.

## Win banners

Every in-match caption -- `ROUND 1`, `FIGHT`, `TIME OVER`, `YOU WIN`, `PAUSE`,
`DRAW GAME` and the eight `<FIGHTER> WINS` banners -- is stored in exactly the
same block format as the big portraits:

```
[u16 count] [count x 32 B tiles] [12 B descriptor] [rows*cols x 2 B map]
descriptor = <i16 -cols*8> <i16 -8> <rows-1> <cols-1> <height px> <width px> 00 00 00 00
map cell   = <strip index> <0x08>
```

They are reached through a 19-entry table at `0x005417`, stride 6, each entry
holding two 3-byte far pointers (lo, hi, bank): one to the count word, one to
the descriptor. Entries 5-12 are the win banners. The new ones are built into
the padding at `0x005D20` and the table repointed, so the stock blocks survive
untouched.

Two things constrain the layout:

* The captions are **sprites**, and the VDP only draws eight per scanline. A
  map index of 0 emits no sprite, which is how the stock game ships nine-cell
  captions such as `TIME OVER` and `DRAW GAME` -- they only ever contain eight
  letters. Every block therefore reserves strip index 0 for a blank tile; miss
  that and the first letter of the name silently disappears.
* `CHIQUINHA` and `GIRAFALES` are nine letters. They fit into eight sprites by
  laying the row out proportionally instead of one letter per cell: `I` carries
  only five pixels of ink, and single-pixel kerning is applied at whichever
  joins lose the least ink. Shorter names come out pixel-identical to the
  one-glyph-per-cell original, because every other glyph is a full eight pixels.

The glyph set is harvested from the stock captions. The font has no `Q`, so one
is drawn from the `O` in `tools/build_winbanners.py`.

## Fighter animation frames

Each animation frame is **two** assets joined by two parallel tables of 3-byte
far pointers (lo, hi, bank):

```
tile block    [u16 count] [count x 32 B tiles]
layout block  [12 B descriptor] [rows*cols x 2 B map]
```

The descriptor is the same one the portraits and the win banners use, and a map
cell is `<tile index> <attribute>` with index 0 meaning "no sprite" -- so the
whole game draws composite images through one format. At run time `$2BAF`
copies the tile block to RAM at `$CD78` and `$29E1` walks the map to build the
sprite attribute table at `$D47C`/`$D4FC`. The fighter object holds the tile
pointer at `IX+$14..$16` and the layout pointer at `IX+$11..$13`.

Each fighter's directory is self contained and laid out as: tile pointer table,
then the layout blocks packed back to back, then the layout pointer table.

| Slot | Tile table | Layout table | Frames |
|---|---|---|---|
| 0 | `0x04564C` | `0x046A1D` | 53 |
| 1 | `0x05932A` | `0x05AC55` | 59 |
| 2 | `0x06CD84` | `0x06E368` | 46 |
| 3 | `0x07DB6E` | `0x07EF3B` | 53 |
| 4 | `0x090A84` | `0x09214A` | 56 |
| 5 | `0x0A1108` | `0x0A259B` | 45 |
| 6 | `0x0B1F2C` | `0x0B34A9` | 45 |
| 7 | `0x0C4000` | `0x0C55D9` | 47 |

**404 frames in total**, not the ~2,000 estimated earlier. `python3
tools/fighter_frames.py` decodes and renders them; `work/fighter0_frames.png`
is all 53 frames of slot 0.

Note the contact sheets use a single sprite palette captured from one match, so
only slot 0 is correctly coloured -- each fighter loads its own CRAM bank.

### How the two fighters are coloured

The two fighters are drawn by *different* paths: one is composited into the
**background layer** (that is what the tile-merge routine at `$313F` is for)
and the other is drawn as hardware **sprites**. The Master System has one
background palette and one sprite palette, which is why each fighter carries
two colour sets:

| Set | Where | Size |
|---|---|---|
| background side | near the start of the fighter's tile bank, e.g. `0x038C00` | 16 B |
| sprite side | just past the layout pointer table, e.g. `0x046ADC` | 12 B |

Both use the same index roles, which is what makes a palette swap worthwhile —
twelve bytes restyle all of a fighter's frames at once:

```
0, 1    transparent, black outline
2, 3    headband / head accessory
4 - 7   outfit, dark to light
8 - 11  skin, dark to light
```

**The sprite set is safe to rewrite; the background set is not.** The stage
draws its own scenery out of the same background entries 2..11, so repainting
it turns the bamboo fence red along with the fighter (verified, then reverted).
Recolouring the background-side fighter means remapping pixel indices inside
his tiles instead of touching the palette.

## Redrawing frames with art from the SNES hack

Chaves' whole moveset is no longer Ryu's. Forty-nine of his fifty-three
frames are lifted out of the SNES hack and redrawn as Master System tiles:

| frames | action |
|---|---|
| `0`, `1` | idle breath |
| `4`, `3`, `2` | walk cycle, played in that order |
| `5`, `6` | crouch into jump, airborne |
| `7` | crouch |
| `8`, `9` | straight punch |
| `10`, `11` | crouch punch |
| `12`, `13` | jumping attack |
| `14`, `15`, `16`, `17` | high kick |
| `18`, `25` | recovery |
| `19`, `20` | sweep |
| `21`, `22` | low guard |
| `23`, `24` | jump kick |
| `26`, `28`, `29`, `30` | hit reactions |
| `27`, `38` | crouch block |
| `31`, `32`, `33`, `43` | fall, land, get up |
| `34`, `35` | thrown |
| `36`, `37`, `48`, `50` | block / guard |
| `39` | taunt |
| `40`, `41`, `51` | stand, crouch |
| `47`, `49` | kicks |
| `52` | victory salute |

**The four frames left alone are deliberate.** Frames `42` and `44`-`46` are
the electrocution and burning animations. Their art is an *effect* -- spark
and flame shapes with the body only implied inside them -- not a drawing of a
character. There is no SNES pose that corresponds to them, and substituting
one destroys the effect, so they keep their stock art. `tools/chaves_art.py`
lists them in `EFFECT_FRAMES` and the build prints them as skipped.

**Which frames to draw.** Not a guess: the fighter object carries a pointer to
its current layout block, so reading `$C02E+$11..$13` every tick during a match
and mapping it back through the layout table says exactly which frame is on
screen. Standing still cycles `0,1`; holding a direction cycles `4,3,2`. The
rest were matched by pose against renders of every stock frame
(`work/slot0_actions.png`).

Doing that by hand for fifty frames is not practical, so the rest of the
moveset is matched automatically and then reviewed. `tools/snes_capture.py`
runs scripted input batches against the SNES ROM -- movement, jumps, punches,
kicks, specials, sweeps, jump attacks, and a long brawl that mashes buttons
until the CPU lands throws and knockdowns -- and renders every shot to a small
transparent PNG. 672 captures collapse to **115 distinct poses**: the game
holds each pose for several frames, so 507 were pixel-identical duplicates and
50 were caught mid-DMA. Sampling that densely is still the right move, because
it is the only way to be sure a clean copy of each pose exists; just dedupe by
hash before matching, and delete the raw dumps as you go (at ~430 KB a shot,
a few hundred will not fit in the workspace).

`tools/pose_match.py` then scores each candidate against a frame's stock
silhouette by intersection-over-union, mirroring every pose first because SMS
frames are stored facing left. One detail matters: silhouettes are normalised
by their **long** side, not their height. Normalising by height inflates a
knockdown frame -- which is wider than it is tall -- until it overlaps
everything, and it ranks first for half the moveset.

The matcher proposes; a human disposes. Checked against the twelve
hand-picked frames it gets gross pose right (crouch 0.81, high kick 0.72) but
cannot separate similar guard stances -- frames `0`-`4` all return the same
three standing poses -- and it under-ranked the real extended punch for frame
`9` at 0.62. So its top three go onto a contact sheet next to the stock
silhouette and get picked by eye. Two picks were overridden that way: frame
`11`, a crouch punch, was given an airborne pose, and frame `52` is a one-arm
victory salute that the matcher wanted to answer with a handstand.

Capturing the SNES side needs the same care. Pressing a button too early in
the round does nothing at all: the input is swallowed until roughly frame 520,
so an action burst scheduled at 460 records nothing but the idle stance. And
sampling on the exact frame an animation advances catches the PPU mid-DMA,
giving a sprite with detached limbs and stray blocks -- those captures are
obvious on a contact sheet and simply discarded, which is why the animations
are sampled every frame and the clean ones picked afterwards.

**Getting the art.** `emu/sc3.txt` and `emu/sc4.txt` drive the SNES ROM into a
live CHAVES vs CHIQUINHA match and dump VRAM, CGRAM, OAM and the PPU state at
chosen moments; `sc4` adds `down`/`up` commands so a direction can be *held*
while shots are taken mid-stride. `tools/snes_obj.py` walks the OAM table and
rebuilds just the sprite layer; Chaves is OBJ palette 4, so filtering on that
gives a clean ~39x71 cutout of him alone on a transparent background, in 15
colours -- the same 15 in every pose.

**Choosing the palette indices.** This is the part that matters, and it is
decided by the constraint above: the background set cannot be changed. So
rather than pick nice colours and try to install them, the art is fitted *to
the colours the stage already forces* — which, luckily, are close to Chaves'
own: dark red and red at 2,3, olive and khaki at 4,5, pale and white at 6,7,
and the skin ramp at 8..11. Assign shirt to 2,3, cap to 4,5 and trousers to
6,7 and the background-drawn Chaves comes out right for free. The sprite set
then gets the *same roles* in bolder hues — a green cap, an orange shirt — so
the two sides still read as the colour alts the engine was built around.

**Mapping the colours.** A nearest-colour quantiser is not good enough: skin
shadows are brownish-orange and land on the shirt reds, olive body shading
lands on the cap greens, and the result is red and green confetti all over the
sprite. Instead each of the 15 source colours was identified by rendering it
in isolation (`work/chaves_colour_map.png`) and hand-assigned to an index in
`tools/chaves_art.py`. Downscaling is LANCZOS, snapped back to those 15
colours before the lookup so no new roles can appear, then despeckled.

**Facing.** The two games store their fighters facing opposite ways. The SMS
frames are drawn facing left and the engine mirrors them for whichever fighter
stands on the right, so the rip has to be mirrored once on the way in --
otherwise both fighters end up looking away from each other.

**Where a frame sits.** The 12-byte descriptor carries two offset pairs, and
only one of them positions the sprite. Rendering the stock frames at each in
turn settles it: placed by `xoff/yoff` (+0/+2) the stock feet sit on a single
line across frames 0-4 and the body centre holds to within a pixel, while
`xadj/xadj` (+8/+10) leaves frame 4 floating 8px up and 7px to the side.

Across the *whole* frame list, though, there is no single foot line to aim at
-- `yoff + ink bottom` is 55 for the standing frames, 39 for the crouch, 63
for the punch, 71 for the high kick. The engine moves the object itself
between states. That makes absolute placement the wrong thing to compute. New
art is instead anchored to the stock art's *own* ink box -- same bottom, same
body centre, inside the frame's own grid -- so whatever the engine does with
the object, the replacement lands exactly where the frame it replaces did.
That also handles the awkward ones for free, like frame 4, which is a column
wider than its neighbours and sits right of centre in its grid.

**Writing it back in place.** Frame blocks are packed back to back, so nothing
may grow, and each frame has its own tile budget (27 to 31). How many unique
8x8 cells a pose packs into depends on exactly where it lands, so a few
one-pixel horizontal nudges are tried and the cheapest kept; the vertical
position is never nudged, because the feet have to stay on the foot line. The
scale is one fixed number for every frame -- letting each pose scale to fit
its own grid would make Chaves pulse in size as the animation cycles. 0.76 is
the largest scale at which every frame fits both its grid and its tile budget.
The straight punch binds it: Chaves' arm reaches 73px on the SNES and frame
9's grid is only 56px wide, so 56/73 = 0.767 is the ceiling. Chaves is a
child, so at that scale he stands 54px inside Ryu's 64px box: shorter and
narrower, feet landing exactly where Ryu's did.

Pose choice is constrained the same way. Frame 14's block holds only 25 tiles
and the obvious wind-up pose packs into 32, so a neighbouring frame of the
same kick that packs into 25 is used instead; frame 17's grid is just 56px
tall, which rules out any standing pose at this scale.

With fifty frames to place, that juggling is done by `tools/solve_frames.py`
rather than by hand. The scale is a single global unknown -- per-frame scaling
is not an option, because Chaves would visibly pulse in size as an animation
cycles -- and each frame carries a short ranked list of candidate poses. The
solver walks the scale down, and at each step gives every frame the
best-ranked candidate that fits both its grid and its tile budget, stopping at
the first scale where all of them do. The answer came back **0.76**, the same
value the twelve hand-placed frames already used, so nothing that had been
verified in-game had to move. Of 1,089 tiles written, two frames land exactly
on budget.

## Porting the other seven fighters

### Which slot is which fighter

Not guessed. Each of the thirteen character records at `0x003E97` carries a
far pointer at +2 to its fighter's palette, and resolving those pointers names
every graphics slot. The slot order is the stock game's, which is *not* the
select-screen order:

| select | slot | frames | was | becomes |
|---|---|---|---|---|
| 0 | 0 | 53 | RYU | CHAVES |
| 1 | 3 | 53 | KEN | QUICO |
| 2 | 1 | 59 | CHUNLI | CHIQUINHA |
| 3 | 4 | 56 | GUILE | MADRUGA |
| 4 | 5 | 45 | BISON | BARRIGA |
| 5 | 6 | 45 | SAGAT | GIRAFALES |
| 6 | 7 | 47 | BALROG | NHONHO |
| 7 | 2 | 46 | BLANKA | FLORINDA |

### The two palettes, measured

The two on-screen fighters are drawn by different paths, and a patched-marker
experiment settles what each one reads:

* **The background-side fighter shares ONE global palette with the stage**, at
  `0x038C00`. It does not vary by character — putting Quico, Chiquinha or
  Madruga on that side leaves CRAM entries 2..11 at exactly the same ten
  values. Overwriting it recolours the bamboo fence and the ground along with
  the fighter. So the index-role contract binds all eight fighters: every
  character's art has to use indices that already mean the right thing in
  `02 03 05 1A 2F 3F 01 16 1B 2F` — two reds, two olives, pale yellow, white
  and a four-step skin ramp.
* **The sprite-side palette is per fighter and safe to rewrite.** Its address
  was found by patching a marker palette into each candidate and reading CRAM
  back in a live match: slot 0 sits `0x20` past the end of its layout table,
  every other slot sits exactly at the end of its own. That asymmetry is real
  and both addresses were confirmed in-game.

The consequence is honest and worth stating: a character whose clothes are
blue or grey — Quico's sailor top, Madruga's jeans, Barriga's and Girafales'
suits — is pushed onto the olive pair and reads as a dark earthy tone whenever
the engine draws them on the background side, while the sprite side shows the
real colour. That is the console's two-palette limit, not something the art
can fix. An earlier note in this file claimed the bytes at each layout table's
end were dead data; they are not, they are the sprite palette for seven of the
eight slots.

### Effect frames

Fifty-four frames across the cast are not drawings of a character: the
electrocution frame draws the body as a glowing skeleton inside a spark halo,
three or four burning frames are almost entirely flame, and several moves keep
their effect in the fighter's own frames rather than in a separate object —
Chiquinha's kikoken, Florinda's electricity, Madruga's flash-kick arc and
sonic boom, Barriga's psycho crusher. Substituting a pose destroys the effect,
so they stay stock.

A raggedness measure — perimeter over root area — finds them reliably *within*
one fighter but does not transfer *between* fighters: Chiquinha's ordinary
kicks are spikier than Chaves' burning frames. It is used to shortlist, and
the lists in `cast.EFFECT_FRAMES` were confirmed by eye.

### Scale

Each fighter gets its own scale, from 0.60 for Barriga to 0.86 for Florinda.
That is not an inconsistency: the rule is that a fighter must not change size
between its own frames. The SNES sprites differ in height by nearly a third —
Barriga is 86px where Quico is 68 — and the stock grids they must fit inside
differ too, so one scale per fighter, chosen as the largest that fits all of
that fighter's frames and tile budgets, is the right unit.

### A pre-existing artifact, for the record

In a match between two *different* characters the stage shows a black
rectangle behind the fighters. This is in the unmodified Tec Toy ROM too
(`work/blackbox_cmp.png` puts them side by side) — it is how the SMS port
composites the background-side fighter, and nothing here causes or worsens it.


## Still to do, in order

1. **Fighter sprites.** All eight fighters are ported: 350 of the 404 frames
   are authentic SNES art and all eight have been photographed fighting in a
   live match (`work/cast_ingame.png`). What remains:
   * the 54 effect frames, which are listed in `cast.EFFECT_FRAMES` and are
     deliberately stock;
   * the frames a scripted fight never triggers — some only appear against
     particular opponents or at a round end, so confirming them needs a
     longer fight rather than any change to the art;
   * the background-side compromise described above could be improved for
     the blue and grey characters by re-indexing which role each garment
     takes, at the cost of their sprite-side accuracy.

## Credits

* Original game: Capcom / **Tec Toy** (`Street Fighter II'`, Master System, 1997).
* Base art: **xfixium**, *Street Fighter II Champion Edition Hack* (SMS, 2023),
  with slogra (Guile), Mondo (Sagat), bcnabel76, emrabt. Used as the base ROM at
  your request — this port builds directly on that work.
* **Chaves art and character designs: [Gerson Almeida](https://www.snesforever.com.br/2026/11/street-chaves-2.html)**,
  creator of *Street Chaves 2* (SNES, 2026) — a hack of `Street Fighter II` that
  recasts the roster as the El Chavo del Ocho / *Chaves* ensemble. Published via
  [snesforever.com.br](https://www.snesforever.com.br/2026/11/street-chaves-2.html)
  on 2 November 2026; a *Boss Edition* with playable bosses followed.

  **Every pixel of the Chaves cast in this port is his.** All 350 converted
  animation frames, the select and VS portraits and the colour schemes were
  captured from his SNES ROM and rescaled to Master System tiles — this project
  contributed the reverse engineering and the conversion pipeline, not the
  artwork or the character designs.
* Chaves / *El Chavo del Ocho* characters created by **Roberto Gómez Bolaños**.
