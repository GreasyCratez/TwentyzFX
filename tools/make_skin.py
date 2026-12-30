"""Standalone touch layout on the rendered plates. Each column maps straight down, 13/9/5/1 etc.
Uses the SDK component writer to preserve duplicate version keys. Bakes come from render_plates.py (tools/chassis)."""
import sys, functools, math
from model import *
import panel_geom as G
import gc_mark
from knob_indent_line import indent_line_strip
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0,str(root.parents[1]/'tools'))
from gen_ui import Obj, action, button_data, component_definition as comp, dump_json, entry, knob_filmstrip_data, knob_overlay_data, obj, overlay_component
from skin_art import track_edit_icon
chassis=root/'tools/chassis'
out=root/'skins'
out.mkdir(exist_ok=True)
for old in out.glob('*.png'):old.unlink()   # generated folder: no stale art in the package
ID={k:i for i,k in enumerate(params)}
def handle(k):return 'Parameter %d'%ID[k]
def rect(*v):return ' '.join(str(int(round(n))) for n in v)
def obj1(*items):return obj(('version',1),*items)
data=obj1(('handleName','Data'))
about=obj1(('type','CompleteDescription'))
panel='ff1a1b1d'
defs={'dial overlay':overlay_component('KnobOverlay',knob_overlay_data(False),panel)}
tabs=[];maps=[];seen=set();pageinfo=[]
BOX=76
FRAMES=101
@functools.lru_cache(None)
def font(sz):return ImageFont.truetype(str(root/'tools/fonts/BarlowSemiCondensed-SemiBold.ttf'),sz)
def live(size=28,align='left'):
    typ=obj1(('font',obj1(('name','Titillium Web'),('style','SemiBold'),('height',float(size)))),('colour','ffffdaa2'),('justification',align+' verticallyCentred'),('case','Original'))
    return obj1(('textStyle',typ),('type','Value'),('handleName','Data'))
def qmap(groups):
    q={13+c-4*r:ID[k] for c,col in enumerate(groups) for r,k in enumerate(col)}
    return Obj(('Q-Link %d'%n,q.get(n,-1)) for n in range(1,17))
# One white pointer strip per knob size. The camera is orthographic, so every knob of a size looks alike.
for name,R in (('big',G.R_BIG),('small',G.R_SMALL)):
    r=R*G.CAP*G.PPU
    up=G.KNOB_H*math.sin(math.radians(G.TILT))*G.PPU
    indent_line_strip(BOX,FRAMES,(BOX/2,BOX/2-up),(r,0),(0,-r*G.CT),sweep=270,rho=(.12,.96),width=.20,depth=1.,paint=(252,249,240)).save(out/f'pointer_{name}.png')
Image.new('RGBA',(8,8)).save(out/'clear.png')
def dial(k,cell,small):
    seen.add(k)
    x,y,w,h=cell
    p=G.parts(cell,small)
    kx,ky=p['knob'];a,b,c,e=p['window']
    size='small' if small else 'big'
    key=f'dial {size} {w}'
    if key not in defs:
        f=obj1(('backgroundColour','10ffffff'),('outlineColour','ffffbd65'),('backgroundInset',1.),('outlineThickness',2.))
        inner=[entry('focus','Focus',f,rect(0,0,w,h),'No','Show','WhenFocussed'),
              entry('dial','Knob',knob_filmstrip_data(f'pointer_{size}.png',FRAMES),rect(kx-x-BOX/2,ky-y-BOX/2,BOX,BOX),'No','Show','Always'),
              entry('value','Label',live(26 if small else 30,'horizontallyCentred' if small else 'left'),rect(a-x+(1 if small else 10),b-y,c-a-(2 if small else 14),e-b),'No','Show','Always')]
        acts=[action('Mouse Down','Q-Link','Data',''),action('Double Click','Show Overlay','Data','dial overlay'),action('Enter Pressed','Show Overlay','Data','dial overlay')]
        defs[key]=comp(acts,inner,'00000000')
    kids.append(entry(k+' '+str(len(kids)),key,data,rect(x,y,w,h),'Yes','Hide','Always',remap=[('Data',handle(k))]))
def field(lit):
    """The live patch field: one ring or cord per destination follows its parameter. Not touchable."""
    fx0,fy0,fx1,fy1=G.F_CROP
    pics=[]
    for j,k in enumerate(main[:4]):
        seen.add(k)
        x,y=G.F_DST[j]
        q=(x-22,y-22,x+22,y+20)
        name=f'ring{j}.png'
        lit.crop(q).save(out/name)
        pics.append((k,0,name,q))
        for i in range(1,9):
            cord=Image.open(chassis/f'cord_{j}_{i}.png').convert('RGBA')
            box=cord.getchannel('A').point(lambda v:255 if v>3 else 0).getbbox()
            name=f'cord{j}{i}.png'
            cord.crop(box).save(out/name)
            pics.append((k,i,name,(fx0+box[0],fy0+box[1],fx0+box[2],fy0+box[3])))
    inner=[entry(f'{k} {i}','Button',button_data(name,'clear.png',i,9),rect(q[0]-fx0,q[1]-fy0,q[2]-q[0],q[3]-q[1]),'No','Show','Always',remap=[('Data',handle(k))]) for k,i,name,q in pics]
    names=[]   # a layer of their own, on top of the cords
    for j,k in enumerate(main[:4]):
        a,b,c,e=G.F_GLASS[j]
        names.append(entry(k+' source','Label',live(24,'horizontallyCentred'),rect(a-fx0,b-fy0,c-a,e-b),'No','Show','Always',remap=[('Data',handle(k))]))
    for name,items in (('patch field',inner),('patch sources',names)):
        defs[name]=comp([],items,'00000000',ignore_mouse=True)
        kids.append(entry(name,name,data,rect(fx0,fy0,fx1-fx0,fy1-fy0),'No','Show','Always'))
def matrix(second,lit):
    for i in range(9):
        for j,key in enumerate(util if second else main):
            x,y,w,h=G.pin(i,j)
            name='pin%d_%d%d.png'%(second,i,j)
            lit.crop((x,y,x+w,y+h)).save(out/name)
            kids.append(entry(key+str(i),'Button',button_data(name,'clear.png',i,9),rect(x,y,w,h),'No','Show','Always',remap=[('Data',handle(key))]))
            seen.add(key)
for p in G.PAGES:
    kids=[]
    filename='page%s.png'%p['slug']
    Image.open(chassis/('plate_%s.png'%p['slug'])).convert('RGB').save(out/filename,optimize=True)
    lit=Image.open(chassis/('plate_%s_on.png'%p['slug'])).convert('RGB') if G.jacks(p) else None
    for k,cell,small in G.cells(p):dial(k,cell,small)
    if p['key']==0:field(lit)
    if p['key']==4:matrix(p['sub']==1,lit)
    boxes=[]
    for c,(_,ids) in enumerate(p['cols']):
        x,w=G.column_x(p,c)
        boxes.append(rect(x+3,G.ROW0-2,w-6,G.PITCH*(len(ids)-1)+G.CELL_H+4))
    groups=[ids for _,ids in p['cols']]
    tabs.append(obj1(('tabName',p['name']),('fnKeyIndex',p['key']),('fnKeySubIndex',p['sub']),('componentDefinition',comp([],kids,panel,bg_image=filename)),('qlinkBoundsData',boxes)))
    maps.append(obj(('Tab',p['key']+1),('SubTab',p['sub']+1),('Bank Direction','Column'),('Q-Links',qmap(groups))))
    pageinfo.append(dict(name=p['name'],columns=groups))
assert seen==params.keys(),params.keys()-seen
normal={'total':'MG Tri','pitch':'EG 1','hpf':'EG 2','lpf':'EG 2'}
strings=[obj(('key',handle(k)),('value',[normal[k]+' *']+p[-1][1:] if k in normal else p[-1])) for k,p in params.items() if p[-1]]
tui=obj1(('componentDefinitions',obj(('version',2),('importFiles',[]),('localComponentDefinitions',[obj(('key',k),('value',v)) for k,v in defs.items()]))),('replacementStrings',strings),('info',about),('tabs',tabs))
q=obj(('version',4),('info',about),('Screen Mode Q-Links',obj(('version',4),('map',maps))),('Program Mode Q-Links',qmap(pageinfo[0]['columns'])))
for name,raw in [('TUI',obj(('pageData',tui))),('Q-Links',q)]:
    (out/(name+'.json')).write_text(dump_json(raw)+'\n',encoding='utf8')
(root/'ui.json').write_text(json.dumps(dict(qlinkGroups='columns',pages=[dict(name=a['name'],controls=[dict(param=params[k][0],widget='knob',overlay='menu' if params[k][-1] else 'knob') for group in a['columns'] for k in group]) for a in pageinfo]),indent=2)+'\n')
if not fx:
    # Sounds tile: the patch field with three cords in, the name on a black band.
    folder=root/'browser_images';folder.mkdir(exist_ok=True)
    art=Image.open(chassis/'plate_00.png').convert('RGBA')
    for j,i in ((0,1),(1,2),(2,5),(3,3)):art.alpha_composite(Image.open(chassis/f'cord_{j}_{i}.png').convert('RGBA'),G.F_CROP[:2])
    tile=art.convert('RGB').crop((852,136,1248,297)).resize((270,110),Image.Resampling.LANCZOS)
    d=ImageDraw.Draw(tile)
    d.rectangle((0,31,270,80),fill='#141416')
    for y in (31,79):d.line((0,y,270,y),fill='#ec6a22',width=2)
    d.text((135,55),'TWENTYZ',fill='#fffaf0',font=font(54),anchor='mm')
    tile.save(folder/'soundsmode.png')
    track_edit_icon(Image.new('RGB',(110,110),'#c24819'),folder/'trackedit.png')
print(title,len(tabs),'touch pages',len(seen),'parameters')
