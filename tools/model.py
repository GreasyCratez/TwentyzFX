"""Generate permanent parameter order, factory programs and both product manifests."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
fx=root.name.startswith("Twentyz FX")
title="Twentyz FX" if fx else "Twentyz"
slug="twentyz-fx" if fx else "twentyz"
uid="GitV" if fx else "Giez"
params={}
def knob(key,label,default,minimum=0,maximum=10,unit="",digits=1):
    params[key]=(label,default,minimum,maximum,unit,digits,[])
def choice(key,label,items,default=0):
    values=items.split('|')
    params[key]=(label,default,0,len(values)-1,"",0,values)
knob('vol','Volume',10 if fx else 7)
knob('lp','LP Cutoff',7.5 if fx else 6.2)
knob('lq','LP Peak',4.2 if fx else 3)
if fx: knob('mix','Mix',100,0,100,'%',0)
knob('hp','HP Cutoff',1.3)
knob('drive','Drive',4)
if fx: knob('sens','Env Amount',6)
knob('hq','HP Peak',2)
for k,l,v in [('hmg','HP MG',0),('lmg','LP MG',0),('he','HP EG2/Ext',0),('le','LP EG2/Ext',3.5),('rate','MG Rate',4),('shape','MG Shape',5),('delay','EG1 Delay',0),('rise','EG1 Attack',1),('fall','EG1 Release',3),('hold','EG2 Hold',0),('attack','Attack',.5),('decay','Decay',4),('sustain','Sustain',6),('release','Release',3),('feedback','Return',0),('noise','Noise',0),('modamp','Mod VCA',7),('pitchMg','Pitch MG',0),('pitchEnv','Pitch EG1',0),('pw','Pulse Width',2),('v1','VCO 1 Level',7),('v2','VCO 2 Level',4)]:
    knob(k,l,v)
choice('wave1','Wave 1','Triangle|Saw|Pulse|Noise',1)
choice('wave2','Wave 2','Saw|Square|Pulse|Ring',0)
choice('foot1','Scale 1',"32 ft|16 ft|8 ft|4 ft",1)
choice('foot2','Scale 2',"16 ft|8 ft|4 ft|2 ft",1)
knob('detune','Pitch 2',.07,-12,12,'st',2)
knob('tune','Tune',0,-100,100,'ct',0)
knob('glide','Portamento',0)
choice('color','Noise Type','White|Pink',1)
if fx:
    knob('trim','Input',0,-18,18,'dB')
    knob('low','Low Cut',80,50,2500,'Hz',0)
    knob('high','High Cut',3000,100,5000,'Hz',0)
    knob('threshold','Threshold',-30,-60,0,'dB',0)
    knob('follow','Env Release',100,5,500,'ms',0)
    choice('amp','VCA Mode','Open|Gate|Follow')
    choice('feed','Audio In','Direct|Preamp|Band')
    choice('link','Channels','Stereo|Mono')
    knob('tracked','Track Mix',0,0,100,'%',0)
    knob('cv','CV Adjust',0,-12,12,'st')
else:
    knob('wheel','Wheel',0,-10,10)
    knob('bend','Bend Range',2,1,12,'st',0)
    choice('priority','Priority','High|Low|Last')
    choice('retrigger','Trigger','Single|Multi')
    knob('vel','Velocity',0)
    choice('switchOn','Button','Up|Down')
sources=['Internal','MG Tri','EG 1','EG 2','EG 2 Rev','S/H','Mod VCA']+(['ESP Env','Freq CV'] if fx else ['Wheel','Key CV'])
main=['total','pitch','hpf','lpf','mvIn','gain']
for k,n in zip(main,['Total In','Pitch In','HP Freq In','LP Freq In','Mod VCA In','Initial Gain']):
    choice(k,n,'|'.join(sources),7 if fx and k=='lpf' else 0)
util=['sample','clock','trig','trig1','mvCtrl','ext']
routing=['Internal','White','Pink','MG Tri','MG Pulse','EG 1 Rev','S/H','ESP Trig' if fx else 'Button','ESP Env' if fx else 'Key Gate']
for k,n in zip(util,['S/H Input','S/H Clock','EG Trigger','EG1 Trigger','Mod Control','Ext Signal']):
    choice(k,n,'|'.join(routing))
presets=([
 ('Open Sweep',{}),
 ('Kick Talk',dict(lp=4.3,lq=7.4,high=240,low=50,le=7,sens=9,drive=5.7,follow=150)),
 ('Chopped Room',dict(amp=1,trig=4,rate=6,shape=3,release=1.5,lp=8,hold=0,sustain=9,mix=85)),
 ('Narrow Radio',dict(feed=1,hp=5.4,lp=6.8,hq=5,lq=5,drive=8,le=0,link=1)),
 ('Singing Bass',dict(tracked=67,lp=6.7,high=760,cv=-12,v1=7,v2=4,wave1=2,drive=4.8)),
 ('Edge Return',dict(feedback=5,hp=3.8,hq=7,lq=7,lp=6.7,lmg=2,rate=2,mix=72))] if fx else [
 ('Init',{}),
 ('Hollow Pulse',dict(wave1=2,pw=4.7,v2=0,lp=8,attack=2,lq=4,release=4)),
 ('Twin Saw',dict(v2=6,foot2=0,detune=.15,glide=3,lp=5.8,lq=6,le=4,drive=6)),
 ('Broken Bell',dict(wave2=3,detune=6.37,v2=8,v1=1,foot1=2,foot2=2,sustain=0,decay=5,release=5,lp=8)),
 ('Delayed Reed',dict(wave1=2,v2=2,total=6,mvIn=1,delay=3,rise=4,pitchMg=.75,rate=6.3,hp=3.5,lp=7.4)),
 ('Stepped Wire',dict(sample=2,clock=4,lpf=5,le=5,rate=6.3,lp=6,lq=7.4,hq=4,hp=2.6,drive=5))])
def write():
    def dump(path,data): (root/path).write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    js=json.loads((root/'plugin.json').read_text())
    js.update(version='0.2.0',url='https://greasy.wtf/cratez',description=('Stereo external signal processor with twin resonant filters, a trigger detector, envelope following and a tracked mono voice.' if fx else 'Patchable monophonic synthesizer with two oscillators, ring modulation, dual resonant filters and two envelope generators.'))
    if fx:
        maps=[dict(parameter=i+1,label=n) for i,n in enumerate(['LP Cut','LP Peak','Mix','HP Cut','Drive','Env Amt'])]
        js.update(shortName='TWENTYZ FX',knobs=maps[:3],shiftKnobs=maps[3:])
    dump('plugin.json',js)
    dump('tags.json',dict(schema=1,id=slug,kind=js['kind'],family='Filter' if fx else 'Synth',style='filter-eq' if fx else 'mono-bass',tags=['filter','modulation','overdrive'] if fx else ['analog','monophonic','bass','lead','mod-matrix'],clap=['audio-effect','filter','stereo'] if fx else ['instrument','synthesizer','mono'],vst3='Fx|Filter' if fx else 'Instrument|Synth'))
    cpp=['// Generated from tools/model.py. Append only after release.', 'enum Param { '+', '.join('k_'+k for k in params)+', countParams };','void registerPanel(){']
    for k,(label,v,lo,hi,u,d,c) in params.items():
        desc='choiceParam("'+k+'","'+label+'",{'+','.join(json.dumps(s) for s in c)+'},'+str(v)+')' if c else f'floatParam("{k}","{label}",{lo},{hi},{v},"{u}",{d})'
        cpp.append('    addParam(mpc::'+desc+');')
    for name,updates in presets:
        assert updates.keys()<=params.keys()
        values=[updates.get(k,p[1]) for k,p in params.items()]
        assert all(p[2]<=v<=p[3] for p,v in zip(params.values(),values))
        cpp.append('    addProgram("'+name+'",{'+','.join(f'{float(v)}f' for v in values)+'});')
    (root/'src/panel.inc').write_text('\n'.join(cpp)+'\n}\n')
    (root/('src/'+title.replace(' ','')+'.cpp')).write_text(f'''// {title} | signal flow, performance and patching in engine.h
#define TW_FX {int(fx)}
#define TW_NAME "{title}"
#define TW_UID "{uid}"
#include "engine.h"
GC_PLUGIN_ENTRY(TwentyEngine)
''')
if __name__=='__main__':write()

