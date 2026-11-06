# ROM reference — everything known about both ROMs

This is the technical record behind the port: what was measured, where it
lives, and how it was proved. Addresses are **file offsets** unless written
`$XXXX`, which means a Z80 address in the running machine.

Nothing here is inferred from documentation about other games. Every address
was found by tracing the real ROM in an emulator built for the job, or by
patching a marker value and observing the result in a live match. Where a
fact was *not* proved, it says so.

---

## 1. File identities

| File | Size | CRC32 | What it is |
|---|---|---|---|
| `Street Fighter II' (Brazil) (En).sms` | 819,200 | `0F8287EC` | Tec Toy's Master System original, 1997. The target. |
| `sf2_hack.bps` | 375,879 | `2144DF1C` | xfixium's *Champion Edition Hack* patch (2023). |
| `sf2_hack_applied.sms` = `romwork/base.sms` | 819,200 | `F01489B7` | The original with that patch applied. **This is the base every tool reads.** |
| `Street Chaves 2 - [snesforever.com.br].sfc` | 4,194,304 | `8C460985` | **Gerson Almeida**'s SNES hack (2026). The art source. |
| `release/Street Chaves 2 (SMS).sms` | 819,200 | `FC3EEAD4` | Our output. |

The xfixium hack rewrites **54.2%** of the original's bytes. Our port then
changes a further **39.3%** of the base, across 157 separate regions.

The ROM size never changes. Every asset is rewritten in place.

---

## 2. Target — the Master System ROM

### 2.1 Cartridge and memory map

* Header `TMR SEGA` at `0x7FF0`; checksum `FA6A`, product code `002936`,
  region/size byte `0x40`.
* 819,200 bytes = **50 banks of 16 KB**. Standard Sega mapper.
* The Z80 sees three 16 KB slots. **Slot 0 (`$0000-$3FFF`) is bank 0 and is
  not paged**, so anything in the first 16 KB is reachable with plain 16-bit
  pointers — this is why the HUD name strings have to live below `0x8000`.
* Banked data is addressed as a **3-byte far pointer: `lo, hi, bank`**, where
  the real offset is `bank * 0x4000 + ((lo | hi<<8) - 0x8000)`. This single
  convention covers every asset table in the game.

### 2.2 Graphics formats

**Nothing is compressed.** This was the project's one blocking unknown and it
was settled by tracing ROM→VRAM transfers while the game booted, on bursts up
to 9,472 bytes.

* **Tiles**: native SMS 4bpp planar, 32 bytes per 8×8 tile, four bitplanes
  interleaved by row (`p0 p1 p2 p3` for row 0, then row 1, …).
* **Tilemaps**: 16-bit name-table entries, stored uncompressed. A base tile
  index is added at load time — `ADD A,(HL)` at `$365F`, with the carry folded
  into the high byte at `$3666`.
* **Composite images** (fighters, portraits, win banners, select faces) all
  use one shared format, described in §2.6.

### 2.3 Code landmarks

| Address | What it does |
|---|---|
| `$2BAF` | Copies a tile block from ROM into the staging buffer at `$CD78`. |
| `$29E1` | Walks a layout map and builds the sprite attribute table at `$D47C` / `$D4FC`. |
| `$313F` | Tile-merge routine. Composites a fighter into the background tile canvas at `$CD00` using a per-row transparency mask. This is how one fighter is drawn with no sprite flicker. |
| `$365F`, `$3666` | Name-table base-tile addition (`ADD A,(HL)`, carry into high byte). |

**Fighter object fields** (the object base is at `$C02E` for player 1):

| Offset | Meaning |
|---|---|
| `+$0E` | Horizontal position. **World coordinate, not screen** — the stage scrolls under it, so it cannot be used directly to crop a screenshot. |
| `+$11..$13` | Far pointer to the **current layout block**. Resolving it against the layout table says exactly which frame is on screen — the only reliable way to identify a live frame. |
| `+$14..$16` | Far pointer to the current tile block. |

### 2.4 Palettes and CRAM

CRAM is 32 bytes: **bank 0 = background palette, bank 1 = sprite palette**,
16 entries each. A colour byte is `0b00BBGGRR`, two bits per channel.

The two on-screen fighters are drawn by **different paths**, and this is the
single most important constraint in the whole project:

* **One fighter is composited into the background layer.** It shares CRAM
  bank 0 with the stage.
* **The other is emitted as hardware sprites** and uses CRAM bank 1.

**The background set is one global palette at `0x038C00`** and it does *not*
vary by character. Measured: putting Quico, Chiquinha or Madruga on the
background side leaves CRAM entries 2..11 at the identical ten values.
Overwriting it recolours the bamboo fence and the ground along with the
fighter, so it is **read-only**.

```
idx  0   1    2  3     4  5     6  7     8  9  10 11
     --  blk  02 03    05 1A    2F 3F    01 16 1B 2F
         dark red/red  olive/khaki  pale/white  skin ramp dark->light
```

Every fighter's art must therefore pick indices that already mean the right
thing in *that* set. This is the **index-role contract**, and it binds all
eight fighters.

**The sprite set is per fighter and safe to rewrite.** Each address was found
by patching a marker palette in and reading CRAM back during a live match:

| Slot | Sprite palette | Position |
|---|---|---|
| 0 | `0x046ADC` | layout table end **+ 0x20** |
| 1 | `0x05AD06` | layout table end |
| 2 | `0x06E3F2` | layout table end |
| 3 | `0x07EFDA` | layout table end |
| 4 | `0x0921F2` | layout table end |
| 5 | `0x0A2622` | layout table end |
| 6 | `0x0B3530` | layout table end |
| 7 | `0x0C5666` | layout table end |

Slot 0's `+0x20` offset is a real asymmetry, not a frame-count error — both
its own address and the other seven were confirmed in-game individually.

12 bytes are written (entries 0..11); entries 0 and 1 stay transparent/black.

### 2.5 Asset inventory

| Asset | Address | Notes |
|---|---|---|
| Title tile data | `0x024466`, 296 tiles | count header at `0x024464`; first tile is VRAM index `0x10` |
| Title name-table stream | `0x026972`–`0x026E34` | 1,218 entries |
| Select-grid face tiles | `0x029B8E`, 108 tiles | first tile is VRAM index `0x137` |
| Portrait blocks | located by descriptor signature `C8 FF F8 FF 0B 06` | 16 blocks (8 fighters × P1/P2), base tile `0xC8`, each 7×12 cells |
| HUD glyph font | `0x0046CA` (copy at `0x004E2C`) | A–Z, 32 bytes/glyph. **No space and no full stop**, so every name must be one word |
| HUD name strings | `0x003FB5`, 47 bytes | `RYU\0BISON\0SAGAT\0CHUNLI\0BLANKA\0KEN\0GUILE\0BALROG\0` |
| Character records | `0x003E97`, 13 × 23 bytes | name pointer at **+5**; far pointer to the fighter's palette at **+2** |
| Message table | `0x005417`, 19 entries × 6 bytes | win banners start at table index 5 |
| Free padding | `0x005CD3`–`0x007FF0` | 8,989 bytes of `0x00`, below `0x8000` so 16-bit pointers stay valid. HUD names were placed at `0x005CD3`, win banners at `0x005D20` |

**Thirteen records cover eight names** because several characters own two
records. The record's `+2` far pointer is what identifies which graphics slot
a character uses — this is how the slot↔fighter mapping was established
rather than guessed.

### 2.6 The universal composite-asset format

Fighters, portraits, win banners and select faces all use the same structure.
An image is **two blocks joined by two parallel tables of 3-byte far
pointers**:

```
tile block     [u16 count] [count × 32-byte tiles]      ptr: tile_table   + frame*3
layout block   [12-byte descriptor] [rows*cols × 2 B]   ptr: layout_table + frame*3
map cell       <tile index into THIS block's list> <attribute>
               index 0 means "no cell here"
```

The 12-byte descriptor:

| Offset | Size | Meaning |
|---|---|---|
| +0 | i16 LE | **xoff** — draw offset, signed |
| +2 | i16 LE | **yoff** — draw offset, signed |
| +4 | u8 | rows − 1 |
| +5 | u8 | cols − 1 |
| +6..+11 | — | collision//timing bytes, left untouched |

Example, slot 0 frame 0 at `0x0456EB`:
`E0 FF F8 FF 07 03 40 1C 00 00 00 00` → xoff −32, yoff −8, 8 rows × 4 cols.

**The in-place constraint.** Frame blocks are packed back to back, so neither
block may grow. New art must fit the declared tile count and the exact grid
shape. The descriptor is never rewritten — it carries the positioning the
engine depends on.

Each fighter's directory is self-contained: tile pointer table, then the
layout blocks packed back to back, then the layout pointer table, then the
sprite palette.

### 2.7 The eight fighter slots

**404 frames in total.** Slot order is the stock game's, which is *not* the
select-screen order.

| Slot | Tile table | Layout table | Sprite pal | Frames | Stock | Becomes |
|---|---|---|---|---|---|---|
| 0 | `0x04564C` | `0x046A1D` | `0x046ADC` | 53 | RYU | CHAVES |
| 1 | `0x05932A` | `0x05AC55` | `0x05AD06` | 59 | CHUNLI | CHIQUINHA |
| 2 | `0x06CD84` | `0x06E368` | `0x06E3F2` | 46 | BLANKA | FLORINDA |
| 3 | `0x07DB6E` | `0x07EF3B` | `0x07EFDA` | 53 | KEN | QUICO |
| 4 | `0x090A84` | `0x09214A` | `0x0921F2` | 56 | GUILE | MADRUGA |
| 5 | `0x0A1108` | `0x0A259B` | `0x0A2622` | 45 | BISON | BARRIGA |
| 6 | `0x0B1F2C` | `0x0B34A9` | `0x0B3530` | 45 | SAGAT | GIRAFALES |
| 7 | `0x0C4000` | `0x0C55D9` | `0x0C5666` | 47 | BALROG | NHONHO |

Select-screen order is CHAVES, QUICO, CHIQUINHA, MADRUGA, BARRIGA,
GIRAFALES, NHONHO, FLORINDA — i.e. slots 0, 3, 1, 4, 5, 6, 7, 2.

Frame indices are consistent in meaning across slots where the stock
characters share a moveset (slot 3 / Ken mirrors slot 0 / Ryu exactly,
including the effect frames at 42, 44, 45, 46), but **not** across the roster
in general, because the frame counts differ.

### 2.8 Behaviour of the running game, measured

* **The player-1 (left) fighter is the background-composited one**; player 2
  is drawn with sprites. Shown by patching `0x038C00` and watching only the
  left fighter and the stage change.
* **Input is ignored for roughly the first 520 frames** of a round. Anything
  scripted earlier records nothing but the idle stance.
* **Standing still cycles frames 0,1**; holding a direction cycles 4,3,2.
* **A black rectangle appears behind the fighters whenever the two characters
  differ.** This is in the unmodified Tec Toy ROM too — it is how the port
  composites the background-side fighter, and nothing in this project causes
  or worsens it.

### 2.9 Things that look true and are not

* **`0x046ABC` (slot 0's layout-table end) is dead data.** Patching it changes
  nothing. For slot 0 the live palette is 32 bytes further on. For the other
  seven slots the equivalent address *is* live — do not generalise either way
  without testing.
* **`0x038C00` entries 2..11 are shared with stage scenery.** Repainting them
  turns the fence and ground the same colour. Reverted; do not retry.
* The background palette is **not** per-fighter, however reasonable that
  sounds.
* The descriptor bytes at +6..+11 are **not** draw offsets. The draw offsets
  are +0/+2.

---

## 3. Source — the SNES ROM

*Street Chaves 2* is a 2026 ROM hack of `Street Fighter II` by **Gerson
Almeida**, published via
[snesforever.com.br](https://www.snesforever.com.br/2026/11/street-chaves-2.html).
It recasts the Street Fighter roster as the cast of *El Chavo del Ocho*
(*Chaves* in Brazil). **All character art this project converts is his** —
what follows is only a description of how that art is stored and how it was
read out.

### 3.1 Cartridge

* 4,194,304 bytes = 32 Mbit, **LoROM**, header at `0x7FC0`.
* Internal title `SNESFFOREVER.COM.BR  `, map mode `0x20`, ROM size byte
  `0x0C`, no SRAM, country `0x01`, version `0x00`.
* It is a hack of *Street Fighter II Turbo*.

### 3.2 Roster and select screen

The select grid is **4 columns × 2 rows = 8 characters**, cursor starting on
CHAVES. Pressing past the last column does nothing (no wrap), which makes
navigation deterministic:

| | col 0 | col 1 | col 2 | col 3 |
|---|---|---|---|---|
| **row 0** | CHAVES | NHONHO | FLORINDA | SEU MADRUGA |
| **row 1** | QUICO | CHIQUINHA | SR. BARRIGA | GIRAFALES |

A character is reached with `row` × DOWN then `col` × RIGHT from the start.

### 3.3 Sprite extraction

Sprites are **uncompressed** and extract cleanly. Static screens (title,
portraits) **are compressed** and would need a separate SNES decompressor —
the portrait references in `work/ref/` were obtained another way.

Extraction works off a headless emulator dump: each `shot NAME` writes
`NAME.{ppm,vram,cgram,oam,ppu}` (~430 KB per shot). `tools/snes_obj.py` walks
the 128-entry OAM table back-to-front (low index wins), reads the two OBJ
tile-base addresses from the PPU state (`objTileAdr1`, `objTileAdr2`), and
redraws only the sprite layer onto a transparent canvas.

**OBJ palette identifies the character**: palette **4 is the player-1
fighter**, 6 is player 2, 0 is the HUD. Filtering on palette 4 yields a clean
cutout of one character alone, in exactly **15 colours** — the same 15 in
every pose, for every character.

Idle cutout sizes, which set each fighter's scale: Quico 46×68, Chiquinha
46×73, Madruga 42×72, Nhonho 59×74, Florinda 52×78, Girafales 48×82,
Barriga 60×86, Chaves ~39×71.

### 3.4 Capture behaviour

Two things cost real time to learn:

* **Input is swallowed for ~520 frames after a round starts** (same as the
  SMS side), so every capture script needs that lead-in.
* **Sampling on the exact frame an animation advances catches the PPU
  mid-DMA**, producing a sprite with detached limbs and stray blocks. These
  must be detected and discarded, not trusted — a bounding box taken from a
  glitched capture is meaningless.

`hold BTN n` cannot capture mid-input; use separate `down` / `up` commands.
**L and R are unmapped in this hack.**

**Dense sampling is overwhelmingly redundant but still correct.** 672 captures
of Chaves collapsed to 115 distinct poses — 507 exact duplicates, because the
game holds each pose for several frames, plus 50 broken. Sample densely
anyway (it is the only way to be sure a clean copy of each pose exists), then
dedupe by pixel hash. Raw dumps must be deleted as you go; a few hundred will
not fit in a workspace.

---

## 4. Correspondence between the two ROMs

### 4.1 Colour

Each SNES character uses exactly 15 colours; the SMS index-role contract
offers 11. The fold is **hand-assigned per character** from a swatch sheet
(`work/cast_palettes.png`). An automatic quantiser merges whatever is nearest
in RGB, which on these sprites means losing a garment into a skin tone — it
was tried twice and both results were rejected.

The unavoidable consequence: a character whose clothes are blue or grey —
Quico's sailor top, Madruga's jeans, Barriga's and Girafales' suits — is
pushed onto the olive pair and reads as a dark earthy tone **whenever the
engine draws them on the background side**. The sprite side shows the real
colour. That is the console's two-palette limit, not a defect in the art.

### 4.2 Scale

One global scale **per fighter** — never per frame, or the character visibly
pulses in size as an animation cycles. The scale is the largest value at
which every one of that fighter's frames fits both its grid and its tile
budget: Chaves 0.76, Quico 0.78, Chiquinha 0.66, Florinda 0.86, Madruga 0.70,
Barriga 0.60, Girafales 0.82, Nhonho 0.62.

Chaves' 0.76 is bound by frame 9: the SNES punch reaches 73 px of arm and
that frame's grid is only 56 px wide.

### 4.3 Placement

New art is anchored to **each stock frame's own ink bounding box** — its
bottom edge and horizontal centre — not to a shared floor line. There is no
single foot line across a fighter's frame list; measured ink bottoms for
slot 0 run 55 / 39 / 63 / 71 px in different frames. Horizontal nudging of
±3 px is allowed (it can save several tiles); **vertical nudging is not**.

### 4.4 Effect frames

54 frames across the cast are not drawings of a character and are left stock:
the electrocution frame (body as a glowing skeleton in a spark halo), three
or four burning frames that are almost entirely flame, and moves that keep
their effect inside the fighter's own frames rather than in a separate object
— Chiquinha's kikoken, Florinda's electricity, Madruga's flash-kick arc and
sonic boom, Barriga's psycho crusher.

A raggedness measure (perimeter ÷ √area) finds them reliably *within* one
fighter but **does not transfer between fighters**: Chiquinha's ordinary kicks
are spikier than Chaves' burning frames. It is used only to shortlist; the
lists in `tools/cast.py` were confirmed by eye.

---

## 5. How things were proved

The project has no access to source or documentation for either ROM, so every
claim above rests on one of three methods:

1. **Tracing.** A purpose-built SMS emulator (Z80 + Sega mapper + VDP) logs
   every ROM→VRAM transfer with its source offset, which turns "where does
   this picture live" into a lookup.
2. **Marker patching.** Write an unmistakable value into a candidate address,
   run the real game, and read CRAM or the screen back. This is what settled
   the eight sprite-palette addresses and killed the "per-fighter background
   palette" theory.
3. **Reading the engine's own state.** The fighter object's layout pointer at
   `$C02E+$11..$13` names the frame currently on screen, so verification
   screenshots are labelled by the game rather than by guesswork.

Where none of these was applied, the text says the fact is unconfirmed.

---

## 6. Credits for the material described here

* `Street Fighter II'` (Master System, 1997) — Capcom / Tec Toy.
* *Street Fighter II Champion Edition Hack* (SMS, 2023) — xfixium, with
  slogra, Mondo, bcnabel76, emrabt. The base ROM.
* *Street Chaves 2* (SNES, 2026) — **Gerson Almeida**,
  <https://www.snesforever.com.br/2026/11/street-chaves-2.html>. The source of
  every piece of Chaves character art in the port.
* *El Chavo del Ocho* / *Chaves* characters — Roberto Gómez Bolaños.
