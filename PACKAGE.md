# Street Chaves 2 — source package

## What is in here

    README.md              project write-up
    docs/ROM-REFERENCE.md  the complete technical record of both ROMs
    make.py                one-command reproducible build
    tools/                 the full toolchain: SMS emulator, codecs, builders, art pipeline
    rust/                  Rust ROM primitives and their tests
    emu/                   C source for the headless SNES tracer (build with `make`)
    assets/fonts/          fonts used for the title logo
    work/poses/            the captured SNES pose library (the art source)
    work/cast_assign.pkl   solved pose + scale assignment for the seven fighters
    work/title_map.pkl     title-screen name-table layout
    work/glyphs.pkl        HUD font glyphs used by the win banners
    work/snesport/         SNES portrait references
    release/*.bps          the distributable patches
    pylibs/                vendored Python dependencies, so it runs offline

## What is deliberately NOT in here

No ROM images — not the Tec Toy original, not xfixium's hacked base, not the
SNES hack, not our own build. Those are copyrighted game data and are not ours
to redistribute. The `.bps` patches in `release/` carry only our changes and
are useless without a legally obtained original.

The Rust workspace can be tested independently with `cargo test --manifest-path rust/Cargo.toml --workspace`.
The current `make.py` ROM rebuild still uses the established Python pipeline; Cargo is not yet required for that rebuild.

## Rebuilding

Put the two inputs in place:

    src/ex/Street Fighter II' (Brazil) (En).sms          crc32 0F8287EC
    src/ex/sf2_hack.bps                                  crc32 2144DF1C

then:

    python3 make.py

It should print `crc32 FC3EEAD4`. The build is deterministic: it reads the
pose library and the solved assignment rather than re-running an emulator, so
it takes about 20 seconds and needs no SNES ROM.

The SNES ROM is only required if you want to re-capture poses from scratch
(`work/port_capture.py`). To rebuild the tracer: `cd emu && make`. Note that
the executable bit does not survive every archiver — `chmod +x emu/snestrace`
if it refuses to run.

## Verifying the package

    python3 tools/package.py --verify

extracts the zip into a clean directory, copies the two inputs in, runs the
build and checks the resulting ROM's CRC32 against the shipped one.

## Credits

* Original game: Capcom / **Tec Toy** — `Street Fighter II'` (Master System, 1997).
* Base ROM: **xfixium** — *Street Fighter II Champion Edition Hack* (SMS, 2023),
  with slogra, Mondo, bcnabel76, emrabt.
* **All Chaves character art: [Gerson Almeida](https://www.snesforever.com.br/2026/11/street-chaves-2.html)**,
  creator of *Street Chaves 2* (SNES, 2026). The pose library in `work/poses/`
  is captured directly from his ROM; this package contains the conversion
  tooling, not the artwork's authorship.
* *El Chavo del Ocho* / *Chaves* characters: **Roberto Gómez Bolaños**.
