//! Sega Master System 4bpp planar tile codec.
//!
//! Each 8x8 tile occupies 32 bytes. Every row stores four bitplanes in order
//! p0, p1, p2, p3; the leftmost pixel is bit 7. Pixel values are palette
//! indices in the range 0..=15.

use core::fmt;

/// Errors returned by the SMS tile codec.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TileError {
    /// The requested tile bytes extend past the supplied input buffer.
    InputTooShort { needed: usize, actual: usize },
    /// A tile-major pixel buffer must contain exactly 64 pixels per tile.
    PixelCountNotWholeTiles { actual: usize },
    /// SMS pixels are 4bpp, so a palette index must be between 0 and 15.
    PixelOutOfRange { index: usize, value: u8 },
    /// A tile sheet cannot have zero columns.
    ZeroColumns,
    /// The requested sheet dimensions overflow usize.
    DimensionOverflow,
}

impl fmt::Display for TileError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InputTooShort { needed, actual } => {
                write!(
                    f,
                    "tile data needs {needed} bytes, but only {actual} are available"
                )
            }
            Self::PixelCountNotWholeTiles { actual } => {
                write!(
                    f,
                    "pixel buffer has {actual} bytes, not a whole number of 8x8 tiles"
                )
            }
            Self::PixelOutOfRange { index, value } => {
                write!(
                    f,
                    "pixel {index} has palette index {value}; SMS tiles are 4bpp"
                )
            }
            Self::ZeroColumns => write!(f, "tile-sheet columns must be greater than zero"),
            Self::DimensionOverflow => write!(f, "tile-sheet dimensions overflow usize"),
        }
    }
}

impl std::error::Error for TileError {}

/// A row-major sheet of 8x8 SMS tiles, suitable for handing to an image layer.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TileSheet {
    pub width: usize,
    pub height: usize,
    /// One palette index per pixel, row-major, with values from 0 to 15.
    pub pixels: Vec<u8>,
}

/// Decode consecutive SMS 4bpp tiles into a tile-major pixel buffer.
///
/// The returned buffer stores each tile as 64 row-major palette indices.
pub fn decode_tiles(data: &[u8], offset: usize, tile_count: usize) -> Result<Vec<u8>, TileError> {
    let byte_count = tile_count
        .checked_mul(32)
        .ok_or(TileError::DimensionOverflow)?;
    let end = offset
        .checked_add(byte_count)
        .ok_or(TileError::DimensionOverflow)?;
    if end > data.len() {
        return Err(TileError::InputTooShort {
            needed: end,
            actual: data.len(),
        });
    }

    let mut pixels = vec![0u8; tile_count * 64];
    for tile in 0..tile_count {
        let tile_start = offset + tile * 32;
        let pixel_start = tile * 64;

        for y in 0..8 {
            for x in 0..8 {
                let packed = tile_start + y * 4;
                let bit = 7 - x;
                let pixel = ((data[packed] >> bit) & 1)
                    | (((data[packed + 1] >> bit) & 1) << 1)
                    | (((data[packed + 2] >> bit) & 1) << 2)
                    | (((data[packed + 3] >> bit) & 1) << 3);
                pixels[pixel_start + y * 8 + x] = pixel;
            }
        }
    }

    Ok(pixels)
}

/// Encode tile-major 8x8 palette indices into SMS 4bpp planar bytes.
pub fn encode_tiles(pixels: &[u8]) -> Result<Vec<u8>, TileError> {
    if !pixels.len().is_multiple_of(64) {
        return Err(TileError::PixelCountNotWholeTiles {
            actual: pixels.len(),
        });
    }

    let tile_count = pixels.len() / 64;
    let mut packed = vec![0u8; tile_count * 32];

    for tile in 0..tile_count {
        let pixel_start = tile * 64;
        let byte_start = tile * 32;

        for y in 0..8 {
            for x in 0..8 {
                let pixel_index = pixel_start + y * 8 + x;
                let value = pixels[pixel_index];
                if value > 15 {
                    return Err(TileError::PixelOutOfRange {
                        index: pixel_index,
                        value,
                    });
                }

                let bit = 7 - x;
                for plane in 0..4 {
                    packed[byte_start + y * 4 + plane] |= ((value >> plane) & 1) << bit;
                }
            }
        }
    }

    Ok(packed)
}

/// Arrange tile-major pixels into a row-major sheet with the requested columns.
pub fn make_sheet(tiles: &[u8], columns: usize) -> Result<TileSheet, TileError> {
    if columns == 0 {
        return Err(TileError::ZeroColumns);
    }
    if !tiles.len().is_multiple_of(64) {
        return Err(TileError::PixelCountNotWholeTiles {
            actual: tiles.len(),
        });
    }

    let tile_count = tiles.len() / 64;
    let rows = tile_count
        .checked_add(columns - 1)
        .ok_or(TileError::DimensionOverflow)?
        / columns;
    let width = columns.checked_mul(8).ok_or(TileError::DimensionOverflow)?;
    let height = rows.checked_mul(8).ok_or(TileError::DimensionOverflow)?;
    let pixel_count = width
        .checked_mul(height)
        .ok_or(TileError::DimensionOverflow)?;
    let mut pixels = vec![0u8; pixel_count];

    for tile in 0..tile_count {
        let tile_x = (tile % columns) * 8;
        let tile_y = (tile / columns) * 8;
        let tile_pixels = &tiles[tile * 64..(tile + 1) * 64];

        for y in 0..8 {
            let dst = (tile_y + y) * width + tile_x;
            let src = y * 8;
            pixels[dst..dst + 8].copy_from_slice(&tile_pixels[src..src + 8]);
        }
    }

    Ok(TileSheet {
        width,
        height,
        pixels,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn decodes_the_four_bitplanes_in_sms_order() {
        let mut packed = [0u8; 32];
        packed[0] = 0b1000_0000;
        packed[1] = 0b0100_0000;
        packed[2] = 0b0010_0000;
        packed[3] = 0b0001_0000;

        let pixels = decode_tiles(&packed, 0, 1).expect("one complete tile");
        assert_eq!(&pixels[..8], &[1, 2, 4, 8, 0, 0, 0, 0]);
    }

    #[test]
    fn encode_decode_is_an_exact_round_trip() {
        let pixels: Vec<u8> = (0..64).map(|i| (i % 16) as u8).collect();
        let packed = encode_tiles(&pixels).expect("valid 4bpp pixels");
        assert_eq!(packed.len(), 32);
        assert_eq!(decode_tiles(&packed, 0, 1), Ok(pixels));
    }

    #[test]
    fn decodes_from_an_offset_and_builds_a_sheet() {
        let mut packed = vec![0xAA; 5];
        packed.extend([0u8; 64]);
        packed.extend([0u8; 64]);

        let tiles = decode_tiles(&packed, 5, 2).expect("two tiles");
        let sheet = make_sheet(&tiles, 2).expect("two columns");

        assert_eq!((sheet.width, sheet.height), (16, 8));
        assert_eq!(sheet.pixels.len(), 128);
        assert!(sheet.pixels.iter().all(|&pixel| pixel == 0));
    }

    #[test]
    fn rejects_truncated_data_and_invalid_pixels() {
        assert!(matches!(
            decode_tiles(&[0; 31], 0, 1),
            Err(TileError::InputTooShort { .. })
        ));
        assert!(matches!(
            encode_tiles(&[16; 64]),
            Err(TileError::PixelOutOfRange { .. })
        ));
        assert!(matches!(
            make_sheet(&[0; 64], 0),
            Err(TileError::ZeroColumns)
        ));
    }
}
