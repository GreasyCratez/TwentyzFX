"""Pictures of the finished pages in docs/skin-preview: PANEL is also drawn with a factory program's cords, which
the SDK preview cannot show because it always draws the default routing."""
import shutil
from model import *
import panel_geom as G
from PIL import Image, ImageDraw, ImageFont
out=root/'docs/skin-preview'
out.mkdir(parents=True,exist_ok=True)
shots=root/'build/preview'
for n,p in enumerate(G.PAGES,1):
    shutil.copy(shots/('TUI-%d-%s.png'%(n,p['name'])),out/('%d-%s.png'%(n,p['name'])))
im=Image.open(shots/'TUI-1-PANEL.png').convert('RGBA')
plate=Image.open(root/'tools/chassis/plate_00.png').convert('RGBA')
im.paste(plate.crop(G.FIELD),G.FIELD[:2])
example={'total':1,'pitch':2,'hpf':5,'lpf':3} if not fx else {'total':1,'pitch':2,'hpf':5,'lpf':7}
f=ImageFont.truetype(str(root/'tools/fonts/BarlowSemiCondensed-SemiBold.ttf'),20)
for j,k in enumerate(main[:4]):
    im.alpha_composite(Image.open(root/('tools/chassis/cord_%d_%d.png'%(j,example[k]))).convert('RGBA'),G.F_CROP[:2])
d=ImageDraw.Draw(im)
for j,k in enumerate(main[:4]):
    a,b,c,e=G.F_GLASS[j]
    d.text(((a+c)/2,(b+e)/2),sources[example[k]],font=f,fill=(255,218,162),anchor='mm')
im.convert('RGB').save(out/'1-PANEL (cords in).png')
