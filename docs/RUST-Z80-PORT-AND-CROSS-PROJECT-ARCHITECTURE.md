# Rust-to-Z80 port and cross-project architecture

Status: architectural companion to the incremental Rust migration, 28 November
2026.

## Mission

The goal is to progressively replace parts of this repository's current
Python-based tooling and, eventually, isolated portions of the game's Z80 code
with Rust while continuing to produce a **real, working Sega Master System
ROM**.

The SMS repository remains the source of truth for this migration. It must not
be moved into StreetChavesRust, and it must not require ImpossibleEngine or
RustMultiConsoleFoundation in order to preserve, rebuild or test its current
ROM.

The existing Rust migration branch and
[`docs/RUST-PORT-PLAN.md`](RUST-PORT-PLAN.md) remain the detailed record of
the first implementation phase. This document adds the larger system boundary
and long-term relationship with the other projects.

## What "written in Rust" means here

There are three distinct kinds of Rust work:

1. **Host-side Rust tooling:** runs on a development computer and manipulates
   ROMs, patches, graphics, tables and assets. This is the current first phase.
2. **Host-side Rust verification environment:** runs a Z80 CPU and SMS hardware
   model on a development computer to test the actual cartridge program.
3. **SMS-executed Rust-originated code:** a restricted Rust subset is compiled
   into Z80 machine code and placed inside a real SMS ROM.

Only the third category replaces game logic executing on the console. A Rust
tool that writes a ROM, or a Rust emulator that runs a ROM, does not by itself
mean the game runtime was ported to Rust.

The initial compiler candidate is `rustz80`, which emits Z80 code from a
restricted Rust language subset. It is not a complete Rust/LLVM target and
does not provide the full standard library. Its current Spectrum-oriented
support cannot be assumed to supply an SMS startup, mapper, VDP, PSG, memory
layout or cartridge linker. Those SMS-specific pieces must be designed and
validated separately.

## Preserve the working game first

The repository currently builds a patched ROM from external ROM inputs and
BPS patches. The actual fighter runtime is Z80 machine code in the input ROM;
the Python files are primarily build, reverse-engineering, asset and
verification tools.

The established output and evidence are compatibility constraints:

- 819,200-byte output ROM;
- 50 banks of 16 KiB using the Sega mapper;
- documented output CRC32 `FC3EEAD4`;
- known-good title, character select, VS and in-match behavior;
- known bank map, far-pointer format, VDP transfer behavior and frame/line
  interrupt observations documented in `ROM-REFERENCE.md`.

Do not change these facts as part of a documentation-only architecture
proposal. Any future change to output size, mapper, checksum, layout or gameplay
must be explicit and backed by a tested migration.

## Incremental migration layers

### Layer A: deterministic host tooling

Continue replacing Python modules in small, testable slices:

- BPS1 patch parser/writer;
- SMS and SNES tile codecs;
- ROM readers/writers and range validation;
- banked far-pointer helpers;
- asset/frame descriptors and validators;
- palette and tile-budget tools;
- deterministic packaging and reproducibility checks.

For each replacement, retain Python as the oracle until Rust passes fixtures
from real project inputs and produces byte-identical results where the format
requires it. Python wrappers may remain as compatibility entry points during
transition. Do not remove the working pipeline just because a Rust module
exists.

### Layer B: Rust SMS verification harness

Replace the current Python SMS model in independently verifiable components:

1. Z80 CPU execution, registers, flags and interrupt behavior.
2. Sega mapper, bank registers, RAM mirrors and cartridge RAM.
3. VDP ports, VRAM, CRAM, name table, sprites and frame/line interrupts.
4. Controller ports and deterministic scripted input.
5. PSG timing and audio generation, as a separately validated milestone.

The Rust harness must compare against the Python harness using CPU state,
memory writes, selected banks, VRAM/CRAM, frame count, rendered frames and
scripted gameplay checkpoints. The C-based SNES tracing tools are separate and
are not part of the SMS emulator migration.

A CPU core crate such as `z80` is only a CPU candidate. It does not implement
the complete Master System. Mapper, VDP, controllers, interrupts, PSG and
cartridge behavior remain explicit system components.

### Layer C: prove Rust-to-Z80 independently

Before touching a gameplay routine, create a tiny test cartridge containing
a routine compiled from the supported Rust subset.

The proof must establish:

- the generated output is actual Z80 machine code;
- calling convention, register preservation and stack behavior are documented;
- memory accesses and arithmetic match the supported Rust semantics;
- startup and return paths work under the SMS execution environment;
- code and data are placed in known ROM banks;
- the ROM boots and executes on an SMS emulator;
- the same test is validated on a second emulator or real hardware when
  practical.

Use a small SMS-specific runtime/prelude and Assembly shims for hardware
initialization, interrupt entry/exit, mapper operations and I/O where needed.
Assembly is a legitimate hardware boundary; it must not conceal a claim that
unported game logic has become Rust.

### Layer D: replace one routine at a time

For each candidate original routine:

1. Identify its ROM bank, address, callers and callers' assumptions.
2. Record input registers, output registers, flags, stack effects and memory
   side effects.
3. Record frame/line timing and interrupt assumptions.
4. Find a safe code cave or explicit bank allocation; never overwrite unknown
   bytes.
5. Implement the equivalent bounded Rust routine.
6. Compile to Z80, link and patch a working ROM copy.
7. Compare traces and gameplay against the original.
8. Keep a rollback patch and record the evidence.

Start with a deterministic, isolated helper rather than the main fight loop.
Do not migrate a routine whose ABI or side effects are not understood.

## SMS hardware boundary

The eventual SMS runtime needs explicit components for:

- Z80 startup, interrupt policy and calling convention;
- Sega mapper and banked ROM access;
- fixed RAM map and stack budget;
- VDP register/VRAM/CRAM operations;
- controller ports;
- PSG register/event output;
- frame pacing and deterministic update order;
- cartridge header and ROM packaging.

The current ROM's three-byte far pointers and bank map must remain compatible
when patching the existing game. A flat 16-bit pointer cannot identify every
asset in the banked ROM. The existing game's frame and line interrupt behavior
is observable gameplay behavior and must not be casually changed.

The Rust code executing on SMS should use a constrained profile. Avoid a
requirement for heap allocation, floating point, threads, operating-system
services, unwinding or the full standard library. Prefer fixed-width integer
math, fixed-capacity structures, explicit memory ownership and deterministic
state. Any unsupported language feature must fail during compilation with an
actionable diagnostic, not silently lower incorrectly.

## Graphics and audio migration

### Sprites and tiles

The source art and animation meaning can be shared with a modern game project,
but the SMS output is a separately authored/converted target variant.

The SMS asset pipeline must account for:

- 8x8 4bpp planar tiles (32 bytes each);
- CRAM palette entries and color conversion;
- tile deduplication and tile index ranges;
- background/name-table composition versus hardware sprites;
- per-line sprite constraints and flicker behavior;
- VRAM transfer budgets and ROM-bank placement;
- the existing fighter frame format and transparency/composition rules.

Keep source artwork lossless. Conversion should produce inspectable target
artifacts and reports, including palette loss, tile count, tile reuse, VRAM
usage and frame-layout constraints.

### Sound and music

The modern game's digital audio cannot be copied into the SMS. The SMS version
needs PSG-compatible patterns and effects, with timing that fits the game's
frame/update behavior.

A future audio intermediate representation may preserve musical intent
(notes, durations, instrument envelope, noise and effect events), while
separate modern and SMS renderers generate different outputs. Where a sound
cannot be represented by the PSG, document a deliberate approximation or
replacement rather than pretending it is equivalent.

The current emulator's PSG support is a separate milestone. Do not claim
sound validation until the model and output are tested.

## Relationship with the other repositories

| Repository | Relationship |
|---|---|
| StreetChavesRust | Modern sibling implementation; may share verified gameplay semantics and source asset metadata, but must not be a build dependency |
| ImpossibleEngine | Future editor and project/IR layer; may author projects for an SMS target after this repository has an independent working toolchain |
| RustMultiConsoleFoundation | Future home for reusable SMS SDK contracts, target profile, codegen/toolchain orchestration, asset conversion interfaces and test infrastructure |

The first successful Rust-to-Z80 ROM must be achievable from this repository's
own toolchain and documented steps. Later, reusable components can be
extracted into the Foundation after their APIs and tests stabilize.

ImpossibleEngine should describe the game and target; it should not implement
Z80 emulation or SMS hardware drivers itself. The Foundation should own those
platform-specific build and runtime services. This repository remains the
real-world compatibility test and the guardian of the existing game behavior.

## Suggested milestone gates

| Gate | Required evidence |
|---|---|
| Rust tooling parity | Real fixtures, deterministic output and byte-level parity |
| Rust harness parity | CPU, mapper, VDP and scripted gameplay comparisons |
| First Rust→Z80 cartridge | Genuine ROM boots and executes a Rust-originated routine |
| First patched routine | ABI/trace parity and gameplay regression tests |
| Graphics variant | Valid tiles/palettes/layouts within measured SMS budgets |
| PSG variant | Audible output with documented timing and behavior |
| Shared game semantics | Same test vectors pass on modern and SMS implementations |

## Rights, inputs and distribution

The repository is a ROM hack and uses external copyrighted game inputs. Do not
commit full ROM images or redistribute extracted copyrighted game assets
without an established legal basis. Preserve attribution and provenance for
source projects, toolchains and libraries. The ability to decode, transform or
rebuild an asset is not permission to publish it.

## Related documents

- [Current Rust migration plan](RUST-PORT-PLAN.md)
- [ROM reference](ROM-REFERENCE.md)
- [StreetChavesRust dual-target architecture](https://github.com/danimesq/StreetChavesRust/blob/main/docs/dual-target-sms-architecture.md)
- [ImpossibleEngine shared IR and retro targets](https://github.com/danimesq/ImpossibleEngine/blob/main/docs/RETRO-CONSOLE-TARGETS-AND-SHARED-IR.md)
- [Foundation SMS/Z80 backend plan](https://github.com/danimesq/RustMultiConsoleFoundation/blob/main/docs/sms-z80-backend-and-multiconsole-toolchains.md)
