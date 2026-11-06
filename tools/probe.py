import _env  # noqa: F401
"""Drive the SMS ROM with a scripted input sequence, screenshot it, and log every
ROM->VRAM transfer so each on-screen asset can be traced back to a ROM offset."""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from sms import SMS

B1 = 0xEF   # button 1 (active low)
B2 = 0xDF   # button 2
UP, DOWN, LEFT, RIGHT = 0xFE, 0xFD, 0xFB, 0xF7


class Probe:
    def __init__(self, rom_path):
        self.rom = open(rom_path, 'rb').read()
        self.m = SMS(self.rom)
        self.bursts = []
        self._cur = None
        self.m.trace_vdp = self._tv
        self.frame = 0

    def _flush(self):
        if self._cur and self._cur['len'] >= 32:
            self.bursts.append(self._cur)
        self._cur = None

    def _tv(self, pc, code, addr, val):
        if code != 1:
            self._flush()
            return
        hl = self.m.hl
        src = (self.m.frame_regs[2] * 0x4000 + (hl - 0x8000)) if 0x8000 <= hl < 0xC000 else -1
        c = self._cur
        if c is not None and addr == c['vaddr'] + c['len'] and (
                (src < 0 and c['src'] < 0) or
                (src >= 0 and c['src'] >= 0 and abs(src - (c['src'] + c['len'])) <= 1)):
            c['len'] += 1
        else:
            self._flush()
            self._cur = {'vaddr': addr, 'len': 1, 'src': src,
                         'pc': pc, 'frame': self.frame}

    def run(self, n, pad=0xFF):
        for _ in range(n):
            self.m.pad1 = pad
            self.m.run_frame()
            self.frame += 1

    def tap(self, btn=B1, hold=4, gap=8):
        self.run(hold, btn)
        self.run(gap, 0xFF)

    def shot(self, path):
        self.m.screenshot().save(path)
        return path

    def rom_bursts(self, fmin=0, fmax=10 ** 9):
        self._flush()
        return [b for b in self.bursts
                if b['src'] >= 0 and fmin <= b['frame'] <= fmax]
