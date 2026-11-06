import _env  # noqa: F401
"""Minimal Sega Master System machine (Z80 + Sega mapper + VDP) built on the
C-accelerated `z80` package.  Enough hardware to boot a commercial cartridge and
observe VRAM/CRAM, plus hooks for tracing ROM reads and VDP writes.

Used here to reverse engineer the graphics compression of
"Street Fighter II' (Brazil)" (Tec Toy, 1997).
"""
import z80

NTSC_LINES = 262
CYCLES_PER_LINE = 228


class SMS(z80.Z80Machine):
    def __init__(self, rom: bytes, pal=False):
        super().__init__()
        self.rom = rom
        self.nbanks = (len(rom) + 0x3FFF) // 0x4000
        self.lines = 313 if pal else NTSC_LINES

        # --- VDP state -------------------------------------------------
        self.vram = bytearray(0x4000)
        self.cram = bytearray(0x20)
        self.vdp_regs = bytearray(16)
        self.vdp_addr = 0
        self.vdp_code = 0
        self.vdp_latch = False
        self.vdp_buffer = 0
        self.vdp_status = 0
        self.line_counter = 0
        self.vcounter = 0
        self.irq_pending = False

        # --- cartridge mapper -----------------------------------------
        self.frame_regs = [0, 1, 2]
        self.ram_reg = 0
        self.cart_ram = bytearray(0x8000)

        # --- tracing hooks --------------------------------------------
        self.trace_vdp = None     # fn(pc, code, addr, value)
        self.trace_romread = None  # fn(pc, addr)
        self.pad1 = 0xFF
        self.pad2 = 0xFF

        self._install()

    # ------------------------------------------------------------------
    def _install(self):
        self.set_memory_block(0x0000, bytes(0x10000))
        # First 1 KiB is hard-wired to bank 0 and never paged out.
        self.set_memory_block(0x0000, self.rom[0:0x400].ljust(0x400, b'\xff'))
        for s in range(3):
            self._page(s, self.frame_regs[s])
        # ROM is read-only; mapper registers live in the RAM mirror.
        self.mark_addrs(0x0000, 0xC000, self.WRITE_MARK)
        self.mark_addrs(0xC000, 0x4000, self.WRITE_MARK)
        self.set_write_callback(self._on_write)
        self.set_input_callback(self._on_in)
        self.set_output_callback(self._on_out)

    def _bank(self, n):
        n %= max(self.nbanks, 1)
        return self.rom[n * 0x4000:(n + 1) * 0x4000].ljust(0x4000, b'\xff')

    def _page(self, slot, bank):
        self.frame_regs[slot] = bank
        data = self._bank(bank)
        if slot == 0:
            # First 1 KiB is fixed to bank 0 on the Sega mapper.
            self.set_memory_block(0x0400, data[0x400:])
        elif slot == 1:
            self.set_memory_block(0x4000, data)
        else:
            if self.ram_reg & 0x08:
                off = 0x4000 if (self.ram_reg & 0x04) else 0
                self.set_memory_block(0x8000, bytes(self.cart_ram[off:off + 0x4000]))
            else:
                self.set_memory_block(0x8000, data)

    # ------------------------------------------------------------------
    def _on_write(self, addr, value):
        if addr >= 0xC000:
            # 8 KiB of RAM, mirrored; mapper registers sit at 0xFFFC-0xFFFF.
            lo = (addr & 0x1FFF) | 0xC000
            self.memory[lo] = value
            self.memory[lo + 0x2000] = value
            if addr == 0xFFFC:
                self.ram_reg = value
                self._page(2, self.frame_regs[2])
            elif addr == 0xFFFD:
                self._page(0, value)
            elif addr == 0xFFFE:
                self._page(1, value)
            elif addr == 0xFFFF:
                self._page(2, value)
            return
        if 0x8000 <= addr < 0xC000 and (self.ram_reg & 0x08):
            off = 0x4000 if (self.ram_reg & 0x04) else 0
            self.cart_ram[off + (addr - 0x8000)] = value
            self.memory[addr] = value
            return
        # write to ROM: ignored

    # ------------------------------------------------------------------
    def _on_in(self, port):
        port &= 0xFF
        if port < 0x40:
            return 0xFF
        if port < 0x80:
            return self.vcounter_value() if (port & 1) == 0 else 0x00
        if port < 0xC0:
            if (port & 1) == 0:
                self.vdp_latch = False
                v = self.vdp_buffer
                self.vdp_buffer = self.vram[self.vdp_addr & 0x3FFF]
                self.vdp_addr = (self.vdp_addr + 1) & 0x3FFF
                return v
            self.vdp_latch = False
            s = self.vdp_status
            self.vdp_status = 0
            self.irq_pending = False
            return s | 0x1F
        return self.pad1 if (port & 1) == 0 else self.pad2

    def vcounter_value(self):
        v = self.vcounter
        if self.lines == 262:
            return v if v <= 0xDA else v - 6
        return v if v <= 0xF2 else v - 57

    def _on_out(self, port, value):
        port &= 0xFF
        if port < 0x40:
            return
        if port < 0x80:
            return  # PSG
        if port < 0xC0:
            if (port & 1) == 0:
                self.vdp_latch = False
                if self.vdp_code == 3:
                    self.cram[self.vdp_addr & 0x1F] = value
                else:
                    self.vram[self.vdp_addr & 0x3FFF] = value
                if self.trace_vdp is not None:
                    self.trace_vdp(self.pc, self.vdp_code, self.vdp_addr, value)
                self.vdp_buffer = value
                self.vdp_addr = (self.vdp_addr + 1) & 0x3FFF
            else:
                if not self.vdp_latch:
                    self.vdp_addr = (self.vdp_addr & 0x3F00) | value
                    self.vdp_latch = True
                else:
                    self.vdp_latch = False
                    self.vdp_code = (value >> 6) & 3
                    self.vdp_addr = ((value & 0x3F) << 8) | (self.vdp_addr & 0xFF)
                    if self.vdp_code == 0:
                        self.vdp_buffer = self.vram[self.vdp_addr & 0x3FFF]
                        self.vdp_addr = (self.vdp_addr + 1) & 0x3FFF
                    elif self.vdp_code == 2:
                        r = value & 0x0F
                        self.vdp_regs[r] = self.vdp_addr & 0xFF
        return

    # ------------------------------------------------------------------
    def run_frame(self):
        active = 192
        for line in range(self.lines):
            self.vcounter = line
            self.ticks_to_stop = CYCLES_PER_LINE
            self.run()
            if line <= active:
                if self.line_counter == 0:
                    self.line_counter = self.vdp_regs[10]
                    if self.vdp_regs[0] & 0x10:
                        self.irq_pending = True
                else:
                    self.line_counter -= 1
            else:
                self.line_counter = self.vdp_regs[10]
            if line == active:
                self.vdp_status |= 0x80
            if (self.vdp_status & 0x80) and (self.vdp_regs[1] & 0x20):
                self.irq_pending = True
            if self.irq_pending and self.iff1 and not self.int_disabled:
                self.on_handle_active_int()

    def run_frames(self, n):
        for _ in range(n):
            self.run_frame()

    # ------------------------------------------------------------------
    def palette_rgb(self):
        out = []
        for c in self.cram:
            r = (c & 3) * 85
            g = ((c >> 2) & 3) * 85
            b = ((c >> 4) & 3) * 85
            out.append((r, g, b))
        return out

    def screenshot(self):
        """Render background + sprites to a PIL image (approximate)."""
        from PIL import Image
        pal = self.palette_rgb()
        img = Image.new('RGB', (256, 192), (0, 0, 0))
        px = img.load()
        nt = ((self.vdp_regs[2] >> 1) & 7) * 0x800
        hscroll = self.vdp_regs[8]
        vscroll = self.vdp_regs[9]
        for ty in range(24):
            for tx in range(32):
                e = nt + ((ty * 32 + tx) * 2)
                lo = self.vram[e]
                hi = self.vram[e + 1]
                tile = lo | ((hi & 1) << 8)
                hflip = hi & 2
                vflip = hi & 4
                pb = 16 if (hi & 8) else 0
                base = tile * 32
                for y in range(8):
                    sy = y if not vflip else 7 - y
                    b0, b1, b2, b3 = self.vram[base + sy * 4:base + sy * 4 + 4]
                    for x in range(8):
                        sx = x if not hflip else 7 - x
                        m = 7 - sx
                        c = ((b0 >> m) & 1) | (((b1 >> m) & 1) << 1) | \
                            (((b2 >> m) & 1) << 2) | (((b3 >> m) & 1) << 3)
                        X = (tx * 8 + x + (256 - hscroll)) % 256
                        Y = (ty * 8 + y + vscroll) % 224
                        if Y < 192:
                            px[X, Y] = pal[pb + c]
        # sprites
        sat = ((self.vdp_regs[5] & 0xFE) << 7) & 0x3FFF
        big = self.vdp_regs[1] & 2
        sh = 16 if big else 8
        for i in range(64):
            sy = self.vram[sat + i]
            if sy == 0xD0:
                break
            sy = (sy + 1) & 0xFF
            sx = self.vram[sat + 0x80 + i * 2]
            tn = self.vram[sat + 0x80 + i * 2 + 1]
            if self.vdp_regs[6] & 4:
                tn += 256
            if big:
                tn &= 0x1FE
            if self.vdp_regs[0] & 8:
                sx -= 8
            for y in range(sh):
                base = (tn * 32) + y * 4
                if base + 4 > len(self.vram):
                    break
                b0, b1, b2, b3 = self.vram[base:base + 4]
                for x in range(8):
                    m = 7 - x
                    c = ((b0 >> m) & 1) | (((b1 >> m) & 1) << 1) | \
                        (((b2 >> m) & 1) << 2) | (((b3 >> m) & 1) << 3)
                    if c:
                        X, Y = sx + x, sy + y
                        if 0 <= X < 256 and 0 <= Y < 192:
                            px[X, Y] = pal[16 + c]
        return img
