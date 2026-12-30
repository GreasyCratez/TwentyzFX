"""Build and verify a normal release folder or a separate labelled Key 61 copy."""
import subprocess as sp,sys,shutil,os,json
from model import *
sdk=root.parents[1]
house=root.parent/'GreasyCratez-Handbook'
os.environ['PYTHONUTF8']='1'
def run(*args):
    sp.run([str(a) for a in args],cwd=sdk,check=True)
def py(*args):run(sys.executable,'-B',*args)
def build(dest):
    py('tools/build.py',dest)
    dll,=(dest/'build/native').glob('*.dll')
    run(sdk/'.sdk-tools/host_sim.exe',dll,'test','--seconds','3','--wav',dest/'build/test.wav')
    run(sdk/'.sdk-tools/preset_report_check.exe',dll)
    py('tools/preview_ui.py',dest)
    opts=[]
    for k,i in zip(params,range(len(params))):
        if k in main+util:opts+=['--allow',f'{i}:touch matrix jack']
    py('briefs/rack-wave/qlink_check.py',dest,'--layout',*opts)
if __name__=='__main__':
    write()
    py(root/'tools/make_skin.py')
    py(house/'tools/logo_check.py',root)
    build(root)
    if fx:py(house/'tools/knobfx_check.py',title)
    if '--key61' in sys.argv:
        name=title+(' - Filter' if fx else ' - Synth')
        dest=sdk/'build/twentyz-key61'/name
        dest.mkdir(parents=True,exist_ok=True)
        for part in ['src','skins']+([] if fx else ['browser_images']):
            shutil.copytree(root/part,dest/part,dirs_exist_ok=True)
        j=json.loads((root/'plugin.json').read_text())
        j['name']=name
        (dest/'plugin.json').write_text(json.dumps(j,indent=2)+'\n')
        src=next((dest/'src').glob('*.cpp'))
        src.write_text(src.read_text().replace('#define TW_NAME "'+title+'"','#define TW_NAME "'+name+'"'))
        build(dest)
        assert json.loads((dest/'build/params.json').read_text())==dict(json.loads((root/'build/params.json').read_text()),name=name)
        print('VERIFIED',name)

