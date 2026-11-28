//! The game's three-byte far-pointer format.
//!
//! A pointer is stored as [address low, address high, bank]. The CPU address
//! must lie in the banked $8000-$BFFF window. Its ROM offset is:
//!
//!     bank * 0x4000 + (cpu_address - 0x8000)
//!
//! This is the convention documented for the Street Fighter II' SMS ROM. It
//! is not intended to describe every mapper or every possible SMS cartridge.

use core::fmt;

/// Errors returned when a three-byte game pointer cannot be represented.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FarPointerError {
    /// The CPU address is outside the banked $8000-$BFFF window.
    AddressOutsideBankWindow(u16),
    /// The ROM offset would require a bank larger than the pointer's u8 field.
    BankOutOfRange(usize),
}

impl fmt::Display for FarPointerError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::AddressOutsideBankWindow(address) => {
                write!(f, "CPU address 0x{address:04X} is outside $8000-$BFFF")
            }
            Self::BankOutOfRange(bank) => {
                write!(f, "ROM bank {bank} does not fit in the far pointer")
            }
        }
    }
}

impl std::error::Error for FarPointerError {}

/// Convert a [lo, hi, bank] pointer into an absolute file offset.
pub fn to_rom_offset(pointer: [u8; 3]) -> Result<usize, FarPointerError> {
    let address = u16::from_le_bytes([pointer[0], pointer[1]]);
    if !(0x8000..=0xBFFF).contains(&address) {
        return Err(FarPointerError::AddressOutsideBankWindow(address));
    }

    let bank = usize::from(pointer[2]);
    Ok(bank * 0x4000 + usize::from(address - 0x8000))
}

/// Convert an absolute ROM file offset into [lo, hi, bank].
pub fn from_rom_offset(offset: usize) -> Result<[u8; 3], FarPointerError> {
    let bank = offset / 0x4000;
    if bank > usize::from(u8::MAX) {
        return Err(FarPointerError::BankOutOfRange(bank));
    }

    let address = 0x8000u16 + (offset % 0x4000) as u16;
    let [lo, hi] = address.to_le_bytes();
    Ok([lo, hi, bank as u8])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn round_trips_offsets_across_the_game_rom() {
        for offset in [0, 0x1234, 0x4000, 0x5CD3, 49 * 0x4000 + 0x3FFF] {
            let pointer = from_rom_offset(offset).expect("valid 8-bit bank");
            assert_eq!(to_rom_offset(pointer), Ok(offset));
        }
    }

    #[test]
    fn rejects_addresses_outside_the_banked_window() {
        assert_eq!(
            to_rom_offset([0x00, 0x40, 1]),
            Err(FarPointerError::AddressOutsideBankWindow(0x4000))
        );
        assert_eq!(
            to_rom_offset([0x00, 0xC0, 1]),
            Err(FarPointerError::AddressOutsideBankWindow(0xC000))
        );
    }

    #[test]
    fn rejects_offsets_that_need_a_257th_bank() {
        assert_eq!(
            from_rom_offset(256 * 0x4000),
            Err(FarPointerError::BankOutOfRange(256))
        );
    }
}
