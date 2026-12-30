"""The white print on the black panel, one flat picture per page at 2x: tools/chassis/print_<page>.png"""
import functools, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import gc_mark
import panel_geom as G
from model import params, title
S = 2
TOOLS = Path(__file__).resolve().parent
OUT = TOOLS / 'chassis'
BASE = (33, 34, 36); INK = (244, 241, 230); SOFT = (190, 188, 180); LINE = (150, 149, 143)


@functools.lru_cache(None)
def font(z):
    return ImageFont.truetype(str(TOOLS / 'fonts/BarlowSemiCondensed-SemiBold.ttf'), z * S)


def text(d, x, y, s, z=22, c=INK, a='mm', width=None):
    if width:
        assert font(z).getlength(s) <= width * S, (s, width)
    d.text((x * S, y * S), s, fill=c, font=font(z), anchor=a)
    return font(z).getlength(s) / S


def line(d, *p, c=LINE, w=1.4):
    d.line([v * S for v in p], fill=c, width=round(w * S))


def wave(d, x, y, kind):
    """Printed waveform silhouettes, as on the original panel."""
    q = {'Triangle': [(-9, 6), (0, -7), (9, 6)], 'Saw': [(-8, 6), (7, -7), (7, 6)],
         'Square': [(-9, 6), (-9, -6), (0, -6), (0, 6), (9, 6), (9, -1)],
         'Pulse': [(-9, 6), (-3, 6), (-3, -7), (2, -7), (2, 6), (9, 6)],
         'Noise': [(-10, 0), (-7, -6), (-4, 6), (-1, -7), (2, 5), (5, -5), (8, 6), (10, -1)]}.get(kind)
    if q:
        d.line([((x + a) * S, (y + b) * S) for a, b in q], fill=INK, width=2 * S, joint='curve')
    else:                                  # ring: two crossed circles
        for o in (-4, 4):
            d.ellipse([(x + o - 6) * S, (y - 6) * S, (x + o + 6) * S, (y + 6) * S], outline=INK, width=2 * S)


def frame(d, x0, y0, x1, y1, caption):
    d.rounded_rectangle([v * S for v in (x0, y0 + 12, x1, y1)], 7 * S, outline=LINE, width=round(1.4 * S))
    half = font(22).getlength(caption) / S / 2 + 10
    mid = (x0 + x1) / 2
    d.rectangle([v * S for v in (mid - half, y0 + 8, mid + half, y0 + 17)], fill=BASE)
    text(d, mid, y0 + 12, caption, 22, INK, width=x1 - x0 - 24)


def cell(d, k, box, small):
    p = G.parts(box, small)
    x, y = p['knob']
    r = (G.R_SMALL if small else G.R_BIG) * G.PPU
    items = params[k][-1]
    n = len(items) or 11
    for i in range(n):
        a = math.radians(-225 + 270 * i / (n - 1))
        big = bool(items) or i in (0, 5, 10)
        line(d, *(f for l in (r + 4, r + (10 if big else 8)) for f in (x + l * math.cos(a), y + l * math.sin(a))),
             c=INK, w=2.2 if big else 1.4)
        if k in ('wave1', 'wave2'):
            wave(d, x + (r + 19) * math.cos(a) * .97, y + (r + 19) * math.sin(a), items[i])
    nx, ny = p['name']
    text(d, nx, ny, params[k][0].upper(), 22 if small else 24, INK, 'lm', box[0] + box[2] - nx - 2)


def paint(page):
    im = Image.new('RGB', (G.W * S, G.H * S), BASE)
    d = ImageDraw.Draw(im)
    gc_mark.stamp(im, 60 * S, 13 * S, 100 * S, INK)
    w = text(d, 174, 32, title.upper(), 38, INK, 'lm')
    line(d, 174 + w + 16, 18, 174 + w + 16, 46, w=2)
    text(d, 174 + w + 32, 33, page['caption'], 23, SOFT, 'lm')
    text(d, 1218, 33, page['name'], 28, INK, 'rm')
    line(d, 34, 59, 1246, 59, c=INK, w=2)
    for c, (caption, _) in enumerate(page['cols']):
        x, w = G.column_x(page, c)
        frame(d, x, G.TOP, x + w, G.BOT, caption)
    for k, box, small in G.cells(page):
        cell(d, k, box, small)
    if page['key'] == 0:
        frame(d, *G.FIELD, 'PATCH PANEL')
        for (x, y), s in zip(G.F_SRC, G.sources[1:]):
            text(d, x, y - 40, s.upper(), 22, INK, width=108)
        line(d, 1062, 100, 1062, 606)
        for j, ((x, y), s) in enumerate(zip(G.F_DST, ('TOTAL', 'PITCH', 'HP FREQ', 'LP FREQ'))):
            text(d, x, y - 40, s, 22)
            line(d, 1062, y, 1140, y, c=INK, w=2)
            d.polygon([(v[0] * S, v[1] * S) for v in ((1152, y), (1139, y - 7), (1139, y + 7))], fill=INK)
            d.ellipse([v * S for v in (x - 25, y - 25, x + 25, y + 25)], outline=G.CORD[j], width=3 * S)
    if page['key'] == 4:
        second = page['sub'] == 1
        heads = ['S/H IN', 'CLOCK', 'TRIG', 'EG1 TRIG', 'MVCA CV', 'EXT SIG'] if second else \
                ['TOTAL', 'PITCH', 'HP FREQ', 'LP FREQ', 'MVCA IN', 'GAIN']
        rows = ['RESTORE'] + [s.upper() for s in (G.routing if second else G.sources)[1:]]
        for j, s in enumerate(heads):
            x = G.M_X[j]
            text(d, x, 85, s, 22, INK)
            line(d, x - 26, 100, x + 26, 100, c=G.CORD[j], w=4)
            line(d, x, 110, x, G.M_Y[8])
        d.rounded_rectangle([v * S for v in (32, G.M_Y[0] - 25, 928, G.M_Y[0] + 25)], 6 * S, outline=INK, width=2 * S)
        for i, s in enumerate(rows):
            y = G.M_Y[i]
            text(d, 44, y, s, 24, INK, 'lm', 130)
            line(d, 178, y, 916, y)
    im.save(OUT / ('print_%s.png' % page['slug']))


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for p in G.PAGES:
        paint(p)
    print('painted', len(G.PAGES), title)
