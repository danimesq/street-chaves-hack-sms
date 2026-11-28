//! Host-side primitives for inspecting and patching Sega Master System ROMs.
//!
//! This crate is deliberately independent of the game runtime. It is the first
//! Rust migration layer: deterministic binary formats and hardware-specific
//! asset layouts, with no allocator, emulator, or image-library dependency.

pub mod bps;
pub mod farptr;
pub mod tiles;
