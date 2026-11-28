# Rust port: architecture, candidates, and migration plan

Status: initial technical assessment, 28 November 2026.

## Executive decision

The target is still a real Sega Master System cartridge. Rust code that runs
on the PC is not enough: code that replaces game logic must ultimately execute
as Z80 machine code on the SMS.

The repository does not contain the original game's source code. It contains
Python reverse-engineering/build tools and BPS patches applied to a separately
obtained Tec Toy ROM and xfixium's patch. The actual fighting-game runtime is
already machine code inside that ROM. Therefore the safe route is incremental:

1. Move deterministic ROM and asset tooling into Rust.
2. Build a Rust-backed SMS test harness with the same observable behavior.
3. Compile a restricted, SMS-aware Rust dialect to Z80.
4. Replace one isolated routine in the existing ROM at a time, preserving its
   calling convention, memory map, mapper state, and frame timing.

A wholesale source-language rewrite cannot happen by simply converting the
current Python files: those files do not contain the fighting-game runtime.

## What the repository contains today

- The game artifact is an 819,200-byte ROM: 50 banks of 16 KiB, using the Sega
  mapper. The documented output CRC32 is FC3EEAD4.
- The current build starts with the original Tec Toy ROM, applies xfixium's
  BPS patch, then rewrites graphics, portraits, fighter names, palettes, and
  fighter-frame data in place. The ROM size stays fixed.
- `make.py` orchestrates the build. `tools/bps.py` applies and creates BPS1
  patches; the other Python tools decode graphics, inspect ROM tables, prepare
  assets, and write bytes into the existing ROM.
- `tools/sms.py` is a host-side SMS machine model used to boot and trace the
  ROM. Its current Z80 CPU comes from the Python `z80` package; its Python
  layer models Sega banking, RAM, VDP ports, interrupts, and screenshots.
- `emu/` is a separate C-based LakeSnes tracer used to capture assets from the
  SNES source game. It is not the Master System runtime or the SMS emulator.
- The actual game logic is in the input ROM's Z80 code. The ROM images are not
  shipped in this repository.

The existing README and ROM reference are the baseline for this work. Their
documented facts, addresses, patch behavior, and output CRC must remain
unchanged until a specific replacement has been proven.

## Candidate technologies

| Candidate | What it actually provides | Fit for this project |
|---|---|---|
| [rustz80](https://github.com/chrishayuk/cell80/tree/main/rustz80) | A restricted-Rust frontend and its own Z80 code generator. It parses Rust with `syn`, lowers to a small IR, and emits Z80 code. The accepted language is real Rust syntax, but this is not an LLVM backend and it does not provide the full Rust `core`. | **Best runtime-codegen candidate.** It already emits real Z80 instructions and has a caller-configurable prelude. Its current Spectrum packaging/frame-loop layer is not an SMS target, so we would need an SMS prelude, ROM/bank layout, interrupt policy, and cartridge writer. Treat it as a compiler foundation to evaluate, not as an SMS SDK we can drop in unchanged. |
| [z80 crate](https://docs.rs/crate/z80/latest) | A Rust Z80 CPU emulator. Its documentation reports compatibility with SMS and other Z80-based machine libraries. It models the CPU, not the Master System's VDP, CRAM, PSG, controller ports, or Sega mapper. | **Potential CPU core for the host-side SMS harness**, subject to API, accuracy, and licensing checks. The missing SMS hardware remains our responsibility. |
| [devkitSMS](https://github.com/sverx/devkitSMS) | Established C/SDCC homebrew kit with SMSlib, PSGlib, startup code, asset tools, and ROM packaging utilities. | **Hardware reference, not a Rust library.** Useful for learning proven VDP, controller, mapper, and PSG routines. Its SDCC object/library format should not be assumed link-compatible with a Rust/Z80 code generator. |
| [smslib](https://github.com/lajohnston/smslib) | Low-level Z80 assembly library for SMS using WLA-DX. | **Useful assembly boundary.** It may provide or inspire the small hardware shim called by compiled Rust routines. |
| [WLA-DX](https://wla-dx.readthedocs.io/en/master/asmdiv.html) | Cross-assembler/linker with Z80 support, ROM bank maps, and an SMS header directive. | **Strong packaging/linking candidate.** It can help place generated Z80 blocks into explicit SMS banks and produce a valid cartridge header. It is a toolchain component, not a Rust compiler. |

The official Rust target documentation explains how target triples and custom
target specifications work. A custom JSON target does not itself supply a new
machine-code backend. For this project, a bounded Rust-to-Z80 code generator
such as rustz80 is the concrete path found so far, rather than assuming that
`cargo build --target z80-unknown-none` is available.

## SMS-specific constraints

### CPU and memory

- The Master System CPU is a Z80. It has a 16-bit address space, but the ROM
  behind the address space is banked.
- The game's ROM has 50 banks of 16 KiB. The first 1 KiB of bank 0 is fixed;
  the three visible 16 KiB slots are controlled by the Sega mapper.
- The game's asset tables use three-byte far pointers: low address, high
  address, bank. The documented conversion is
  `bank * 0x4000 + (cpu_address - 0x8000)` for addresses in the banked
  $8000-$BFFF window.
- A replacement routine must know which bank is currently mapped. A normal
  16-bit pointer is not enough to identify an asset in every bank.
- Interrupt timing is part of the game behavior. The existing ROM uses frame
  and line interrupts; a Rust update routine must not silently change the
  point at which input, animation, and collision state are sampled.

### Video and audio

- The SMS VDP uses 4bpp planar tiles: 32 bytes per 8x8 tile, split into four
  bitplanes per row. The project has already documented the game's tilemaps,
  composite fighter frames, and two-palette constraints.
- Background and sprite palettes are separate 16-color banks in CRAM. One
  fighter is composited into the background layer and shares the stage
  palette; the other is drawn using hardware sprites.
- PSG output is controlled through SMS I/O ports. The current host-side model
  deliberately does not yet emulate PSG audio; that is a separate accuracy
  milestone, not a reason to fake audio support in the Rust port.

### Existing-ROM patching versus a new ROM

There are two possible deployment styles, and they should not be conflated:

1. **Incremental patch of the existing game:** compile small routines, place
   them in verified free ROM space, and redirect a known call site. Preserve
   the original ROM's bank map and ABI. This is the path that best preserves
   the current game and its proven fighter engine.
2. **A clean-room SMS runtime:** create a new cartridge with a custom reset
   vector, mapper setup, VDP/PSG drivers, and Rust game loop. This is a much
   larger rewrite and would need to reproduce the fighter engine, collision,
   animation, menus, and CPU behavior.

The first path is the default. A clean-room runtime remains a future option,
not an invisible change of scope.

## Migration stages

### Stage 1 — Rust ROM primitives (started in this branch)

The `rust/sms-romkit` crate provides:

- BPS1 parsing, patch application, CRC validation, and deterministic patch
  creation matching the existing Python writer's SourceRead/TargetRead strategy.
- SMS 4bpp tile decode/encode and tile-sheet layout.
- Encode/decode for the game's documented three-byte banked far pointers.

This stage is host-side infrastructure. It does not replace game code or alter
the currently released ROM. The current Python pipeline remains the reference
until the Rust implementation passes the same real-ROM fixtures.

### Stage 2 — Replace binary helpers

Port the remaining deterministic helpers in small slices: SMS/SNES tile
codecs, ROM range readers/writers, composite-asset descriptors, BPS generation,
and table validators. Keep byte-for-byte fixtures from the existing pipeline.
Only after parity is proven should Python modules become thin compatibility
wrappers or be removed. The Pillow-dependent image presentation layer can
remain separate until there is a clear Rust image workflow.

### Stage 3 — Rust SMS verification harness

Replace the Python SMS machine model in layers:

1. Z80 CPU execution and register/flag semantics.
2. Sega mapper, RAM mirror, bank registers, and cartridge RAM behavior.
3. VDP ports, VRAM, CRAM, name table, sprites, and frame/line interrupts.
4. Controller ports and deterministic scripted input.
5. Optional PSG timing/audio model.

For every layer, keep the current Python harness as an oracle and compare CPU
state, mapped banks, memory writes, VRAM/CRAM, frame count, and screenshots.
The C LakeSnes tracer is a different tool and should not be mistaken for this
migration target.

### Stage 4 — SMS-aware Rust-to-Z80 compilation

Evaluate rustz80 as the starting backend and add an SMS-specific layer:

- A small `sms-prelude` for controller input, VDP writes, palette uploads,
  PSG commands, and bank selection.
- Explicit target memory regions for code, fixed data, banked data, and RAM
  state. No heap allocation, `Vec`, `String`, OS services, or assumptions
  about a Spectrum ROM.
- A call/return ABI documented against the existing Z80 routines.
- A cartridge image writer or WLA-DX integration for the TMR SEGA header,
  ROM-size/region bytes, bank maps, and checksum.
- A generated-code report: code size, data size, scratch RAM use, helper
  routines, and every absolute address or bank dependency.

The first proof should be a tiny leaf routine that writes a known value to a
safe RAM location, compiled from Rust, embedded in a test ROM, and executed by
the SMS harness. It must boot in an emulator before it is considered a target.

### Stage 5 — Replace game routines incrementally

Do not replace the fighter engine wholesale. Find one routine with a stable,
well-understood contract, document its input registers, output registers,
flags, RAM side effects, mapper assumptions, and timing, then:

1. Write the Rust equivalent in the accepted subset.
2. Compile it to Z80.
3. Place the bytes in verified free ROM space.
4. Patch one call site or jump table entry.
5. Compare the original and modified ROM under the same deterministic inputs.
6. Check title, select, VS, match, round end, rematch, and reset paths.
7. Keep the rollback patch until the real console test passes.

The free padding documented in the current ROM reference is not automatically
free after the title, HUD, and banner patches. Re-scan the final ROM before
placing any code there. Never assume that a file offset is also a CPU address
without resolving its bank/window mapping.

## Acceptance gates

- Existing ROM build remains 819,200 bytes with CRC32 FC3EEAD4 until an
  intentional runtime change is reviewed.
- BPS apply/create round-trips byte-for-byte and rejects invalid source/patch
  checksums.
- SMS tile encode/decode preserves every pixel and byte.
- Far-pointer encode/decode round-trips offsets across all 50 game banks.
- Emulator comparisons include CPU and hardware-visible state, not screenshots
  alone.
- Any Rust routine placed in the ROM is verified in the SMS harness and then
  on a real Master System or a trustworthy hardware-level test setup.

## References

- [rustz80 source and compiler notes](https://github.com/chrishayuk/cell80/tree/main/rustz80)
- [rustz80 crate documentation](https://docs.rs/rustz80/latest/rustz80/)
- [z80 Rust CPU emulator](https://docs.rs/crate/z80/latest)
- [devkitSMS](https://github.com/sverx/devkitSMS)
- [SMS assembly library](https://github.com/lajohnston/smslib)
- [WLA-DX directives](https://wla-dx.readthedocs.io/en/master/asmdiv.html)
- [Rust target specifications](https://doc.rust-lang.org/nightly/rustc/targets/custom.html)
