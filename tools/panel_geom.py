"""Where everything sits, in final screen pixels (1280 x 628). Painter, Blender bake and skin all read this file.

Orthographic camera tilted TILT degrees: panel rectangles stay rectangles, a raised part moves up by
height * sin(TILT) * PPU pixels. Imports only model.py, so Blender's Python can load it.
"""
import math
from model import fx, main, params, routing, sources, util

W, H, PPU, TILT, PANEL_Z = 1280, 628, 100.0, 15.0, 0.42
CT = math.cos(math.radians(TILT))
CHEEK = 22
TOP, BOT = 66, 620
ROW0, PITCH, CELL_H = 98, 129, 124
KNOB_H = 0.34
CAP = 0.74                     # flat top radius / skirt radius
R_BIG, R_SMALL = 0.35, 0.30    # skirt radius, inches

# one colour per patch destination, the same cord on PANEL and PATCH
CORD = [(236, 106, 34), (240, 190, 46), (58, 148, 206), (206, 44, 40), (72, 166, 92), (226, 220, 202)]

hp = ('HIGH PASS', 'hp hq hmg he'); lp = ('LOW PASS', 'lp lq lmg le')
env = ('ENVELOPE 2', 'attack decay sustain release')
osc1 = ('VCO 1', 'v1 pw wave1 foot1'); osc2 = ('VCO 2', 'v2 detune wave2 foot2')
mg = ('MOD GENERATOR', 'rate shape pitchMg pitchEnv')
eg = ('ENVELOPE 1', 'delay rise fall modamp')
_pages = [
    (0, 0, 'PANEL', 'External signal processor' if fx else 'Monophonic synthesizer', [
        ('INPUT / OUT', 'drive sens mix vol') if fx else ('VOICE', 'vol glide v1 v2'), hp, lp,
        ('DETECTOR', 'low high threshold amp') if fx else env]),
    (1, 0, 'INPUT' if fx else 'VCO', 'Direct, preamp or detector band' if fx else 'Two free oscillators, ring on VCO 2',
     [('INPUT', 'trim drive feed link'), ('DETECTOR', 'low high threshold follow'), ('AMPLIFIER', 'sens mix vol amp'),
      ('TRACKING', 'tracked cv tune glide')] if fx else
     [osc1, osc2, ('PITCH', 'tune glide bend wheel'), ('MIXER', 'drive feedback noise color')]),
    (2, 0, 'FILTER', 'High pass into low pass into amplifier',
     [hp, lp, ('GAIN', 'vol drive feedback noise'), ('MODULATION', 'rate shape modamp color')]),
    (3, 0, 'ENVELOPES', 'Hold extends the trigger after release',
     [eg, env, mg, ('TRIGGER', 'hold threshold follow amp') if fx else ('TRIGGER', 'hold vel retrigger switchOn')]),
    (4, 0, 'PATCH', 'Tap to patch. Restore returns the internal routing', [('MODULATION', 'rate pitchEnv he le')]),
    (4, 1, 'UTILITIES', 'Sample and hold, gates, external signal', [('UTILITIES', 'rate shape modamp feedback')]),
    (5, 0, 'TRACKING' if fx else 'PLAY', 'Track Mix brings in the pitch follower' if fx else 'Key priority and performance',
     [osc1, osc2, ('TRACKED VOICE', 'tracked cv tune glide'), ('PITCH', 'pitchMg pitchEnv rate shape')] if fx else
     [('KEYBOARD', 'glide vel priority retrigger'), ('PERFORMANCE', 'bend wheel tune switchOn'), mg,
      ('PATCH LEVELS', 'modamp feedback noise color')]),
]
PAGES = [dict(key=k, sub=s, name=n, caption=c, cols=[(t, i.split()) for t, i in cols], slug='%d%d' % (k, s))
         for k, s, n, c, cols in _pages]


def column_x(page, c):
    """(left, width) of column c."""
    if page['key'] == 0:
        return 30 + 203 * c, 197
    if page['key'] == 4:
        return 944, 306
    return 30 + 307 * c, 299


def cells(page):
    """[(parameter, (x, y, w, h), small knob?)]"""
    out = []
    for c, (_, ids) in enumerate(page['cols']):
        x, w = column_x(page, c)
        out += [(k, (x + 5, ROW0 + PITCH * r, w - 10, CELL_H), page['key'] == 0) for r, k in enumerate(ids)]
    return out


def parts(cell, small):
    x, y, w, h = cell
    if small:
        return dict(knob=(x + 41, y + 76), name=(x + 6, y + 17), window=(x + 87, y + 55, x + w - 5, y + 97))
    return dict(knob=(x + 51, y + 66), name=(x + 106, y + 36), window=(x + 104, y + 56, x + w - 8, y + 98))


# ---- PANEL: the patch field, a live picture of the first four routings ----
FIELD = (840, TOP, 1250, BOT)
F_ROWS = [162 + 126 * r for r in range(4)]
F_SRC = [(890 + 110 * (i % 2), F_ROWS[i // 2]) for i in range(8)]      # sources 1 to 8
F_DST = [(1180, y) for y in F_ROWS]
F_GLASS = [(1121, y + 28, 1239, y + 62) for y in F_ROWS]
F_CROP = (842, 112, 1248, 619)                                         # the part cords may cover

# ---- PATCH / UTILITIES: 9 rows (0 = restore) x 6 destinations ----
M_X = [240 + 124 * j for j in range(6)]
M_Y = [135 + 57 * i for i in range(9)]


def pin(i, j):
    return M_X[j] - 57, M_Y[i] - 24, 114, 48


def jacks(page):
    """[(x, y, row, destination)]"""
    if page['key'] == 0:
        return [(x, y, i + 1, None) for i, (x, y) in enumerate(F_SRC)] + [(x, y, 0, j) for j, (x, y) in enumerate(F_DST)]
    if page['key'] == 4:
        return [(M_X[j], M_Y[i], i, j) for i in range(9) for j in range(6)]
    return []


def windows(page):
    out = [parts(c, s)['window'] for _, c, s in cells(page)]
    return out + (F_GLASS if page['key'] == 0 else [])
