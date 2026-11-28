//! BPS1 patch reader/writer.
//!
//! The writer intentionally follows the existing Python implementation's
//! deterministic strategy: use SourceRead for matching bytes at the same
//! offset and TargetRead for every other run. The reader also supports all
//! four BPS actions, including relative source and overlapping target copies.

use core::fmt;

/// A decoded BPS1 header and its checksums.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PatchInfo {
    pub source_size: usize,
    pub target_size: usize,
    pub metadata: Vec<u8>,
    pub source_crc32: u32,
    pub target_crc32: u32,
    pub patch_crc32: u32,
}

/// Errors reported while reading, creating, or applying a BPS1 patch.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BpsError {
    InvalidMagic,
    Truncated,
    IntegerOverflow,
    AllocationFailed,
    InvalidSourceSize { expected: usize, actual: usize },
    SourceChecksumMismatch,
    TargetChecksumMismatch,
    PatchChecksumMismatch,
    CommandExceedsTarget,
    SourceReadExceedsInput,
    SourceCopyOutsideInput,
    TargetCopyOutsideOutput,
    IncompleteTarget { expected: usize, actual: usize },
}

impl fmt::Display for BpsError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidMagic => write!(f, "not a BPS1 patch"),
            Self::Truncated => write!(f, "BPS patch is truncated or malformed"),
            Self::IntegerOverflow => write!(f, "BPS integer is too large"),
            Self::AllocationFailed => write!(f, "could not allocate the target ROM buffer"),
            Self::InvalidSourceSize { expected, actual } => {
                write!(
                    f,
                    "source ROM size mismatch: patch expects {expected}, got {actual}"
                )
            }
            Self::SourceChecksumMismatch => write!(f, "source ROM checksum does not match patch"),
            Self::TargetChecksumMismatch => write!(f, "patched ROM failed its target checksum"),
            Self::PatchChecksumMismatch => write!(f, "BPS patch checksum is invalid"),
            Self::CommandExceedsTarget => write!(f, "BPS command writes past the target ROM"),
            Self::SourceReadExceedsInput => write!(f, "BPS SourceRead extends past the source ROM"),
            Self::SourceCopyOutsideInput => {
                write!(f, "BPS SourceCopy reads outside the source ROM")
            }
            Self::TargetCopyOutsideOutput => {
                write!(f, "BPS TargetCopy reads bytes that have not been written")
            }
            Self::IncompleteTarget { expected, actual } => {
                write!(f, "BPS patch produced {actual} bytes; expected {expected}")
            }
        }
    }
}

impl std::error::Error for BpsError {}

#[derive(Debug)]
struct ParsedPatch {
    info: PatchInfo,
    command_start: usize,
    command_end: usize,
}

/// Compute the standard reflected CRC-32 used by BPS1 (polynomial 0xEDB88320).
pub fn crc32(bytes: &[u8]) -> u32 {
    let mut crc = !0u32;
    for &byte in bytes {
        crc ^= u32::from(byte);
        for _ in 0..8 {
            let mask = 0u32.wrapping_sub(crc & 1);
            crc = (crc >> 1) ^ (0xEDB8_8320 & mask);
        }
    }
    !crc
}

/// Decode BPS variable-length integer encoding.
fn read_varint(bytes: &[u8], cursor: &mut usize, end: usize) -> Result<u64, BpsError> {
    let mut value = 0u64;
    let mut shift = 1u64;

    loop {
        if *cursor >= end {
            return Err(BpsError::Truncated);
        }

        let byte = bytes[*cursor];
        *cursor += 1;

        let part = u64::from(byte & 0x7F)
            .checked_mul(shift)
            .ok_or(BpsError::IntegerOverflow)?;
        value = value.checked_add(part).ok_or(BpsError::IntegerOverflow)?;

        if byte & 0x80 != 0 {
            return Ok(value);
        }

        shift = shift.checked_mul(128).ok_or(BpsError::IntegerOverflow)?;
        value = value.checked_add(shift).ok_or(BpsError::IntegerOverflow)?;
    }
}

/// Encode a BPS variable-length integer.
fn write_varint(mut value: u64, out: &mut Vec<u8>) {
    loop {
        let byte = (value & 0x7F) as u8;
        value >>= 7;

        if value == 0 {
            out.push(byte | 0x80);
            break;
        }

        out.push(byte);
        value -= 1;
    }
}

fn as_usize(value: u64) -> Result<usize, BpsError> {
    usize::try_from(value).map_err(|_| BpsError::IntegerOverflow)
}

fn parse_patch(patch: &[u8]) -> Result<ParsedPatch, BpsError> {
    if patch.len() < 4 || &patch[..4] != b"BPS1" {
        return Err(BpsError::InvalidMagic);
    }
    if patch.len() < 16 {
        return Err(BpsError::Truncated);
    }

    let trailer = patch.len() - 12;
    let patch_crc32 = u32::from_le_bytes(
        patch[patch.len() - 4..]
            .try_into()
            .map_err(|_| BpsError::Truncated)?,
    );
    if crc32(&patch[..patch.len() - 4]) != patch_crc32 {
        return Err(BpsError::PatchChecksumMismatch);
    }

    let mut cursor = 4;
    let source_size = as_usize(read_varint(patch, &mut cursor, trailer)?)?;
    let target_size = as_usize(read_varint(patch, &mut cursor, trailer)?)?;
    let metadata_size = as_usize(read_varint(patch, &mut cursor, trailer)?)?;

    let metadata_end = cursor
        .checked_add(metadata_size)
        .ok_or(BpsError::IntegerOverflow)?;
    if metadata_end > trailer {
        return Err(BpsError::Truncated);
    }
    let metadata = patch[cursor..metadata_end].to_vec();
    cursor = metadata_end;

    let source_crc32 = u32::from_le_bytes(
        patch[trailer..trailer + 4]
            .try_into()
            .map_err(|_| BpsError::Truncated)?,
    );
    let target_crc32 = u32::from_le_bytes(
        patch[trailer + 4..trailer + 8]
            .try_into()
            .map_err(|_| BpsError::Truncated)?,
    );

    Ok(ParsedPatch {
        info: PatchInfo {
            source_size,
            target_size,
            metadata,
            source_crc32,
            target_crc32,
            patch_crc32,
        },
        command_start: cursor,
        command_end: trailer,
    })
}

/// Read and validate a patch header, including the BPS patch checksum.
pub fn info(patch: &[u8]) -> Result<PatchInfo, BpsError> {
    Ok(parse_patch(patch)?.info)
}

/// Apply a BPS1 patch and validate both source and target CRC-32 values.
pub fn apply(patch: &[u8], source: &[u8]) -> Result<Vec<u8>, BpsError> {
    let parsed = parse_patch(patch)?;
    let info = parsed.info;

    if source.len() != info.source_size {
        return Err(BpsError::InvalidSourceSize {
            expected: info.source_size,
            actual: source.len(),
        });
    }
    if crc32(source) != info.source_crc32 {
        return Err(BpsError::SourceChecksumMismatch);
    }

    let mut target = Vec::new();
    target
        .try_reserve_exact(info.target_size)
        .map_err(|_| BpsError::AllocationFailed)?;
    target.resize(info.target_size, 0);

    let mut cursor = parsed.command_start;
    let mut output_offset = 0usize;
    let mut source_relative = 0i64;
    let mut target_relative = 0i64;

    while cursor < parsed.command_end {
        let command = read_varint(patch, &mut cursor, parsed.command_end)?;
        let action = command & 3;
        let run_length = as_usize(
            (command >> 2)
                .checked_add(1)
                .ok_or(BpsError::IntegerOverflow)?,
        )?;
        let output_end = output_offset
            .checked_add(run_length)
            .ok_or(BpsError::IntegerOverflow)?;
        if output_end > target.len() {
            return Err(BpsError::CommandExceedsTarget);
        }

        match action {
            // SourceRead: copy from the source at the current output offset.
            0 => {
                if output_end > source.len() {
                    return Err(BpsError::SourceReadExceedsInput);
                }
                target[output_offset..output_end]
                    .copy_from_slice(&source[output_offset..output_end]);
            }
            // TargetRead: the literal bytes are stored in the patch itself.
            1 => {
                let literal_end = cursor
                    .checked_add(run_length)
                    .ok_or(BpsError::IntegerOverflow)?;
                if literal_end > parsed.command_end {
                    return Err(BpsError::Truncated);
                }
                target[output_offset..output_end].copy_from_slice(&patch[cursor..literal_end]);
                cursor = literal_end;
            }
            // SourceCopy: a signed relative offset into the source ROM.
            2 => {
                let delta = read_varint(patch, &mut cursor, parsed.command_end)?;
                let magnitude = i64::try_from(delta >> 1).map_err(|_| BpsError::IntegerOverflow)?;
                let signed_delta = if delta & 1 == 0 {
                    magnitude
                } else {
                    -magnitude
                };
                source_relative = source_relative
                    .checked_add(signed_delta)
                    .ok_or(BpsError::IntegerOverflow)?;

                for byte in target[output_offset..output_end].iter_mut() {
                    if source_relative < 0 || source_relative as u64 >= source.len() as u64 {
                        return Err(BpsError::SourceCopyOutsideInput);
                    }
                    *byte = source[source_relative as usize];
                    source_relative += 1;
                }
            }
            // TargetCopy: byte-at-a-time so overlapping copies work as specified.
            3 => {
                let delta = read_varint(patch, &mut cursor, parsed.command_end)?;
                let magnitude = i64::try_from(delta >> 1).map_err(|_| BpsError::IntegerOverflow)?;
                let signed_delta = if delta & 1 == 0 {
                    magnitude
                } else {
                    -magnitude
                };
                target_relative = target_relative
                    .checked_add(signed_delta)
                    .ok_or(BpsError::IntegerOverflow)?;

                for slot in output_offset..output_end {
                    if target_relative < 0 || target_relative as u64 >= slot as u64 {
                        return Err(BpsError::TargetCopyOutsideOutput);
                    }
                    target[slot] = target[target_relative as usize];
                    target_relative += 1;
                }
            }
            _ => unreachable!("BPS action is two bits"),
        }

        output_offset = output_end;
    }

    if output_offset != target.len() {
        return Err(BpsError::IncompleteTarget {
            expected: target.len(),
            actual: output_offset,
        });
    }
    if crc32(&target) != info.target_crc32 {
        return Err(BpsError::TargetChecksumMismatch);
    }

    Ok(target)
}

/// Create a deterministic BPS1 patch using SourceRead and TargetRead runs.
///
/// This matches the strategy in the original Python writer, so the resulting
/// patches are byte-for-byte reproducible for the same source and target.
pub fn create(source: &[u8], target: &[u8], metadata: &[u8]) -> Result<Vec<u8>, BpsError> {
    let source_size = u64::try_from(source.len()).map_err(|_| BpsError::IntegerOverflow)?;
    let target_size = u64::try_from(target.len()).map_err(|_| BpsError::IntegerOverflow)?;
    let metadata_size = u64::try_from(metadata.len()).map_err(|_| BpsError::IntegerOverflow)?;

    let mut patch = Vec::new();
    patch.extend_from_slice(b"BPS1");
    write_varint(source_size, &mut patch);
    write_varint(target_size, &mut patch);
    write_varint(metadata_size, &mut patch);
    patch.extend_from_slice(metadata);

    let mut offset = 0usize;
    while offset < target.len() {
        let same_at_offset = offset < source.len() && source[offset] == target[offset];
        let mut end = offset;

        if same_at_offset {
            while end < target.len() && end < source.len() && source[end] == target[end] {
                end += 1;
            }
            let run = u64::try_from(end - offset - 1).map_err(|_| BpsError::IntegerOverflow)?;
            write_varint(
                run.checked_shl(2).ok_or(BpsError::IntegerOverflow)?,
                &mut patch,
            );
        } else {
            while end < target.len() && !(end < source.len() && source[end] == target[end]) {
                end += 1;
            }
            let run = u64::try_from(end - offset - 1).map_err(|_| BpsError::IntegerOverflow)?;
            let command = run
                .checked_shl(2)
                .and_then(|value| value.checked_add(1))
                .ok_or(BpsError::IntegerOverflow)?;
            write_varint(command, &mut patch);
            patch.extend_from_slice(&target[offset..end]);
        }

        offset = end;
    }

    patch.extend_from_slice(&crc32(source).to_le_bytes());
    patch.extend_from_slice(&crc32(target).to_le_bytes());
    let patch_crc32 = crc32(&patch);
    patch.extend_from_slice(&patch_crc32.to_le_bytes());

    Ok(patch)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn finish_manual_patch(source: &[u8], target: &[u8], commands: &[u8]) -> Vec<u8> {
        let mut patch = b"BPS1".to_vec();
        write_varint(source.len() as u64, &mut patch);
        write_varint(target.len() as u64, &mut patch);
        write_varint(0, &mut patch);
        patch.extend_from_slice(commands);
        patch.extend_from_slice(&crc32(source).to_le_bytes());
        patch.extend_from_slice(&crc32(target).to_le_bytes());
        let patch_crc = crc32(&patch);
        patch.extend_from_slice(&patch_crc.to_le_bytes());
        patch
    }

    #[test]
    fn crc32_matches_the_standard_check_value() {
        assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
    }

    #[test]
    fn create_and_apply_round_trip_with_metadata_and_different_sizes() {
        let source = b"ABC---same---tail";
        let target = b"ABC+++same+++";
        let metadata = b"Street Chaves SMS test";

        let patch = create(source, target, metadata).expect("valid lengths");
        let details = info(&patch).expect("valid BPS header");
        assert_eq!(details.source_size, source.len());
        assert_eq!(details.target_size, target.len());
        assert_eq!(details.metadata, metadata);
        assert_eq!(apply(&patch, source), Ok(target.to_vec()));
    }

    #[test]
    fn create_handles_empty_targets_and_sources() {
        let patch = create(b"source", b"", b"").expect("valid empty target");
        assert_eq!(apply(&patch, b"source"), Ok(Vec::new()));

        let patch = create(b"", b"target", b"").expect("valid empty source");
        assert_eq!(apply(&patch, b""), Ok(b"target".to_vec()));
    }

    #[test]
    fn source_copy_supports_negative_relative_offsets() {
        let source = b"abcdef";
        let target = b"efab";
        let mut commands = Vec::new();

        write_varint(((2 - 1) << 2) | 2, &mut commands);
        write_varint(8, &mut commands); // source offset +4
        write_varint(((2 - 1) << 2) | 2, &mut commands);
        write_varint(13, &mut commands); // source offset -6

        let patch = finish_manual_patch(source, target, &commands);
        assert_eq!(apply(&patch, source), Ok(target.to_vec()));
    }

    #[test]
    fn target_copy_supports_overlapping_runs() {
        let source = b"abcd";
        let target = b"ababab";
        let mut commands = Vec::new();

        write_varint(((2 - 1) << 2) | 2, &mut commands); // SourceCopy: "ab"
        write_varint(0, &mut commands);
        write_varint(((4 - 1) << 2) | 3, &mut commands); // TargetCopy: "abab"
        write_varint(0, &mut commands); // Copy from target offset 0.

        let patch = finish_manual_patch(source, target, &commands);
        assert_eq!(apply(&patch, source), Ok(target.to_vec()));
    }

    #[test]
    fn rejects_wrong_source_and_corrupted_patch() {
        let patch = create(b"source", b"target", b"").expect("valid patch");
        assert!(matches!(
            apply(&patch, b"wrong!"),
            Err(BpsError::SourceChecksumMismatch)
        ));

        let mut corrupt = patch;
        corrupt[4] ^= 1;
        assert_eq!(info(&corrupt), Err(BpsError::PatchChecksumMismatch));
    }

    #[test]
    fn reads_the_real_from_original_patch_header_and_checksum() {
        let patch = include_bytes!("../../../release/StreetChaves2-SMS_from-original.bps");
        let details = info(patch).expect("shipped BPS patch must be valid");

        assert_eq!(details.source_size, 819_200);
        assert_eq!(details.target_size, 819_200);
        assert_eq!(details.source_crc32, 0x0F82_87EC);
        assert_eq!(details.target_crc32, 0xFC3E_EAD4);
    }

    #[test]
    fn reads_the_real_over_xfixium_patch_header_and_checksum() {
        let patch = include_bytes!("../../../release/StreetChaves2-SMS_over-xfixium.bps");
        let details = info(patch).expect("shipped BPS patch must be valid");

        assert_eq!(details.source_size, 819_200);
        assert_eq!(details.target_size, 819_200);
        assert_eq!(details.source_crc32, 0xF014_89B7);
        assert_eq!(details.target_crc32, 0xFC3E_EAD4);
    }

    #[test]
    fn rejects_truncated_and_incomplete_patches() {
        assert_eq!(info(b"BPS1"), Err(BpsError::Truncated));

        let patch = finish_manual_patch(b"abc", b"abc", &[]);
        assert!(matches!(
            apply(&patch, b"abc"),
            Err(BpsError::IncompleteTarget { .. })
        ));
    }
}
