# Rust migration workspace

This is the new Rust side of Street Chaves SMS. It is deliberately introduced
alongside the existing Python pipeline rather than replacing the known-good ROM
builder in one jump.

## Current crate

- **sms-romkit**: pure Rust primitives for BPS1 patches, SMS 4bpp planar tiles,
  and the game's three-byte banked far pointers.

Run its tests from the repository root:

```sh
cargo test --manifest-path rust/Cargo.toml --workspace
```

No ROM images or network-fetched crates are needed for these tests.

## Important boundary

The current game is still a Z80 ROM patch, not a Rust program. The crate above
runs on the development host and handles ROM data. It does not execute on the
Master System and does not replace any game routine yet.

The runtime compiler and the staged migration plan are documented in
[docs/RUST-PORT-PLAN.md](../docs/RUST-PORT-PLAN.md).
