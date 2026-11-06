"""Per-slot facts about the eight fighters, all verified against the engine.

SLOT ORDER IS NOT SELECT-SCREEN ORDER.  The select grid runs CHAVES, QUICO,
CHIQUINHA, MADRUGA, BARRIGA, GIRAFALES, NHONHO, FLORINDA, but the graphics
slots are in the stock game's own order (Ryu, Chun-Li, Blanka, Ken, Guile,
Bison, Sagat, Balrog).  Which slot belongs to which fighter was not guessed:
each of the thirteen character records at $3E97 carries a far pointer to its
fighter's palette at +2, and resolving those pointers names every slot.

THE PALETTE SITUATION, measured rather than assumed:

  * The two on-screen fighters are drawn by different paths.  One is
    composited into the BACKGROUND layer, the other is emitted as hardware
    sprites.  Overwriting the background set turns the stage scenery the same
    colour, so it is read-only.
  * The background set is ONE GLOBAL PALETTE at 0x038C00.  It does not change
    with the fighter: putting Quico, Chiquinha or Madruga on the background
    side leaves CRAM entries 2..11 at exactly the same ten values.  So every
    character's art must use palette indices that already mean the right
    thing in that single set -- this is the index-role contract, and it binds
    all eight fighters, not just Chaves.
  * The sprite set IS per fighter and safe to rewrite.  Its address was found
    by patching a marker palette into each candidate and reading CRAM back:
    slot 0 sits 0x20 past the end of its layout table, every other slot sits
    exactly at the end of its own.  That asymmetry is real, not a frame-count
    error -- both addresses were confirmed in a live match.
"""

# The ten background colours every fighter must share, as CRAM bytes.
#   idx 2,3   02 03  dark red / red
#   idx 4,5   05 1A  olive / khaki
#   idx 6,7   2F 3F  pale yellow / white
#   idx 8-11  01 16 1B 2F  skin ramp, dark to light
BG_PALETTE = 0x038C00
BG_SET = [0x02, 0x03, 0x05, 0x1A, 0x2F, 0x3F, 0x01, 0x16, 0x1B, 0x2F]

# name -> slot, stock fighter, frame count, tile table, layout table, sprite palette
SLOTS = {
    'chaves':    dict(slot=0, stock='RYU',    frames=53,
                      tiles=0x04564C, layout=0x046A1D, pal=0x046ADC),
    'chiquinha': dict(slot=1, stock='CHUNLI', frames=59,
                      tiles=0x05932A, layout=0x05AC55, pal=0x05AD06),
    'florinda':  dict(slot=2, stock='BLANKA', frames=46,
                      tiles=0x06CD84, layout=0x06E368, pal=0x06E3F2),
    'quico':     dict(slot=3, stock='KEN',    frames=53,
                      tiles=0x07DB6E, layout=0x07EF3B, pal=0x07EFDA),
    'madruga':   dict(slot=4, stock='GUILE',  frames=56,
                      tiles=0x090A84, layout=0x09214A, pal=0x0921F2),
    'barriga':   dict(slot=5, stock='BISON',  frames=45,
                      tiles=0x0A1108, layout=0x0A259B, pal=0x0A2622),
    'girafales': dict(slot=6, stock='SAGAT',  frames=45,
                      tiles=0x0B1F2C, layout=0x0B34A9, pal=0x0B3530),
    'nhonho':    dict(slot=7, stock='BALROG', frames=47,
                      tiles=0x0C4000, layout=0x0C55D9, pal=0x0C5666),
}

# Where each fighter sits on the SNES hack's select grid (row, col), for the
# capture harness, and on the SMS select grid, for the verification harness.
SNES_CELL = {'chaves': (0, 0), 'nhonho': (0, 1), 'florinda': (0, 2), 'madruga': (0, 3),
             'quico': (1, 0), 'chiquinha': (1, 1), 'barriga': (1, 2), 'girafales': (1, 3)}
SMS_ORDER = ['chaves', 'quico', 'chiquinha', 'madruga',
             'barriga', 'girafales', 'nhonho', 'florinda']


def by_slot(n):
    for k, v in SLOTS.items():
        if v['slot'] == n:
            return k, v
    raise KeyError(n)


# Frames whose art is an EFFECT rather than a character, confirmed by eye on
# work/tail_frames.png.  Three kinds, and none of them can be replaced with a
# pose without destroying what the frame is for:
#   * electrocution -- the body drawn as a glowing skeleton inside a spark halo;
#   * burning -- three or four frames that are almost entirely flame;
#   * move effects that live in the fighter's own frames rather than in a
#     separate object: Chiquinha's kikoken, Florinda's electricity, Madruga's
#     flash-kick arc and sonic boom, Barriga's psycho crusher.
# A raggedness measure (perimeter over root area) finds these reliably within
# one fighter but does NOT transfer between them -- Chiquinha's ordinary kicks
# are spikier than Chaves' burning frames -- so the lists are explicit.
EFFECT_FRAMES = {
    'chaves':    {42, 44, 45, 46},
    'chiquinha': {41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51},
    'florinda':  {34, 35, 36, 37, 38, 39, 40, 41, 42, 43},
    'quico':     {42, 44, 45, 46},
    'madruga':   {40, 41, 42, 43, 44, 45, 46, 47, 50},
    'barriga':   {32, 33, 34, 35, 36, 37, 38},
    'girafales': {37, 39, 40, 41},
    'nhonho':    {37, 38, 39, 40, 41},
}
