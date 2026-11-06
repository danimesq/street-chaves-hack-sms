// Headless LakeSnes driver: scripted input, VRAM/CGRAM/OAM dumps, DMA logging.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include "snes.h"

extern FILE* g_dmalog;
extern unsigned long g_frameno;

static uint8_t pixels[512 * 480 * 4];
static Snes* snes;
static char outdir[512];
static unsigned long frame = 0;

static const char* BTNNAMES[12] = {
    "B", "Y", "SELECT", "START", "UP", "DOWN", "LEFT", "RIGHT", "A", "X", "L", "R"};

static int btnIndex(const char* s) {
  for (int i = 0; i < 12; i++)
    if (strcasecmp(s, BTNNAMES[i]) == 0) return i;
  return -1;
}

static void stepFrame(void) {
  g_frameno = frame;
  snes_runFrame(snes);
  frame++;
}

static void runFrames(int n) {
  for (int i = 0; i < n; i++) stepFrame();
}

static void holdFor(int btn, int n) {
  snes_setButtonState(snes, 1, btn, true);
  runFrames(n);
  snes_setButtonState(snes, 1, btn, false);
}

static void writeAll(const char* name) {
  char path[700];
  // framebuffer -> PPM, downsampled 2x (SNES renders 512x480 doubled)
  snes_setPixels(snes, pixels);
  snprintf(path, sizeof path, "%s/%s.ppm", outdir, name);
  FILE* f = fopen(path, "wb");
  if (f) {
    fprintf(f, "P6\n256 240\n255\n");
    for (int y = 0; y < 240; y++) {
      for (int x = 0; x < 256; x++) {
        uint8_t* p = pixels + (y * 2) * 2048 + (x * 2) * 4;
        fputc(p[2], f);  // r
        fputc(p[1], f);  // g
        fputc(p[0], f);  // b
      }
    }
    fclose(f);
  }
  // VRAM: 0x8000 words -> 0x10000 bytes little endian
  snprintf(path, sizeof path, "%s/%s.vram", outdir, name);
  f = fopen(path, "wb");
  if (f) {
    for (int i = 0; i < 0x8000; i++) {
      fputc(snes->ppu->vram[i] & 0xff, f);
      fputc(snes->ppu->vram[i] >> 8, f);
    }
    fclose(f);
  }
  // CGRAM: 256 words
  snprintf(path, sizeof path, "%s/%s.cgram", outdir, name);
  f = fopen(path, "wb");
  if (f) {
    for (int i = 0; i < 0x100; i++) {
      fputc(snes->ppu->cgram[i] & 0xff, f);
      fputc(snes->ppu->cgram[i] >> 8, f);
    }
    fclose(f);
  }
  // OAM: 256 words + 32 bytes high
  snprintf(path, sizeof path, "%s/%s.oam", outdir, name);
  f = fopen(path, "wb");
  if (f) {
    for (int i = 0; i < 0x100; i++) {
      fputc(snes->ppu->oam[i] & 0xff, f);
      fputc(snes->ppu->oam[i] >> 8, f);
    }
    fwrite(snes->ppu->highOam, 1, 0x20, f);
    fclose(f);
  }
  // PPU state
  snprintf(path, sizeof path, "%s/%s.ppu", outdir, name);
  f = fopen(path, "w");
  if (f) {
    Ppu* pp = snes->ppu;
    fprintf(f, "mode %d\n", pp->mode);
    fprintf(f, "bg3priority %d\n", pp->bg3priority ? 1 : 0);
    fprintf(f, "brightness %d forcedBlank %d\n", pp->brightness, pp->forcedBlank ? 1 : 0);
    fprintf(f, "objTileAdr1 %04X objTileAdr2 %04X objSize %d\n",
            pp->objTileAdr1, pp->objTileAdr2, pp->objSize);
    for (int i = 0; i < 4; i++) {
      fprintf(f, "bg%d tilemapAdr %04X tileAdr %04X wider %d higher %d big %d hs %d vs %d main %d sub %d\n",
              i, pp->bgLayer[i].tilemapAdr, pp->bgLayer[i].tileAdr,
              pp->bgLayer[i].tilemapWider ? 1 : 0, pp->bgLayer[i].tilemapHigher ? 1 : 0,
              pp->bgLayer[i].bigTiles ? 1 : 0,
              pp->bgLayer[i].hScroll, pp->bgLayer[i].vScroll,
              pp->layer[i].mainScreenEnabled ? 1 : 0, pp->layer[i].subScreenEnabled ? 1 : 0);
    }
    fprintf(f, "obj main %d sub %d\n", pp->layer[4].mainScreenEnabled ? 1 : 0,
            pp->layer[4].subScreenEnabled ? 1 : 0);
    fclose(f);
  }
  fprintf(stderr, "[frame %lu] dumped %s\n", frame, name);
}

int main(int argc, char** argv) {
  if (argc < 4) {
    fprintf(stderr, "usage: %s rom.sfc script.txt outdir [dmalog]\n", argv[0]);
    return 1;
  }
  FILE* rf = fopen(argv[1], "rb");
  if (!rf) { perror("rom"); return 1; }
  fseek(rf, 0, SEEK_END);
  long len = ftell(rf);
  fseek(rf, 0, SEEK_SET);
  uint8_t* rom = malloc(len);
  if (fread(rom, 1, len, rf) != (size_t)len) { fprintf(stderr, "short read\n"); return 1; }
  fclose(rf);

  snprintf(outdir, sizeof outdir, "%s", argv[3]);

  snes = snes_init();
  snes_setPixelFormat(snes, pixelFormatXRGB);
  if (!snes_loadRom(snes, rom, (int)len)) {
    fprintf(stderr, "failed to load rom\n");
    return 1;
  }
  snes_reset(snes, true);

  if (argc >= 5) {
    g_dmalog = fopen(argv[4], "w");
    if (!g_dmalog) perror("dmalog");
  }

  FILE* sf = fopen(argv[2], "r");
  if (!sf) { perror("script"); return 1; }
  char line[512];
  while (fgets(line, sizeof line, sf)) {
    char* p = line;
    while (*p == ' ' || *p == '\t') p++;
    if (*p == '#' || *p == '\n' || *p == '\0') continue;
    char cmd[64], a1[64];
    int n = 0;
    if (sscanf(p, "%63s", cmd) != 1) continue;
    if (strcasecmp(cmd, "run") == 0) {
      sscanf(p, "%*s %d", &n);
      runFrames(n);
    } else if (strcasecmp(cmd, "hold") == 0) {
      sscanf(p, "%*s %63s %d", a1, &n);
      int b = btnIndex(a1);
      if (b >= 0) holdFor(b, n);
    } else if (strcasecmp(cmd, "down") == 0) {
      sscanf(p, "%*s %63s", a1);
      int b = btnIndex(a1);
      if (b >= 0) snes_setButtonState(snes, 1, b, true);
    } else if (strcasecmp(cmd, "up") == 0) {
      sscanf(p, "%*s %63s", a1);
      int b = btnIndex(a1);
      if (b >= 0) snes_setButtonState(snes, 1, b, false);
    } else if (strcasecmp(cmd, "tap") == 0) {
      if (sscanf(p, "%*s %63s %d", a1, &n) < 2) n = 6;
      int b = btnIndex(a1);
      if (b >= 0) { holdFor(b, n); runFrames(10); }
    } else if (strcasecmp(cmd, "shot") == 0) {
      sscanf(p, "%*s %63s", a1);
      writeAll(a1);
    } else if (strcasecmp(cmd, "log") == 0) {
      sscanf(p, "%*s %63s", a1);
      if (strcasecmp(a1, "off") == 0 && g_dmalog) { fflush(g_dmalog); g_dmalog = NULL; }
    } else {
      fprintf(stderr, "unknown command: %s\n", cmd);
    }
  }
  fclose(sf);
  if (g_dmalog) fflush(g_dmalog);
  fprintf(stderr, "done, %lu frames\n", frame);
  return 0;
}
