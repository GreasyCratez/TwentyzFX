// Twentyz | VCO pair / external audio -> drive -> resonant HP then LP -> VCA.
// FX splits the detector before drive. Its pitch follower gates a mono voice.
// All audio state is fixed-size. Knob changes ramp independently of block size.
#pragma once
#include "mpc_plugin.h"
#include "gc_preset_report.h"
#include <cmath>
#include <algorithm>
#include <cstdint>
namespace twenty {
inline float lim(float v,float lo=0,float hi=1){return v<lo?lo:(v>hi?hi:v);}
inline float sat(float v){
    v=lim(v,-3,3);
    return v*(27+v*v)/(27+9*v*v);
}
// Fractional octave table and prewarped TPT coefficients built in prepare.
struct Tables {
    float power[513],tangent[1025];
    void init(){
        for(int i=0;i<=512;++i)power[i]=std::exp2(i/512.f);
        for(int i=0;i<=1024;++i)tangent[i]=std::tan(0.7f*i/1024.f);
    }
    float oct(float o) const {
        float v=lim(o+16,0,31.999f);
        int n=int(v); float frac=(v-n)*512;int i=int(frac);
        return (power[i]+(frac-i)*(power[i+1]-power[i]))*(float(1u<<n)/65536.f);
    }
    float warp(float hz,float sr) const {
        float v=lim(hz/sr*2297.85f,0,1023.99f);int n=int(v);
        return tangent[n]+(v-n)*(tangent[n+1]-tangent[n]);
    }
};
// Two trapezoidal integrators. The high output includes a band component
// (s^2 + 2s), giving the early circuit's 6 dB/octave asymptote.
// Peak reinforces band energy. Soft limiting reduces gain as level rises.
struct Stage {
    float s=0,l=0;
    float run(float x,float g,float peak,bool high){
        const float k=2.0f-peak/(1+0.82f*s*s);
        const float b=(s+g*(x-l))/(1+g*(g+k));
        const float low=l+g*b;
        s=lim(2*b-s,-4,4);
        l=lim(2*low-l,-4,4);
        if(std::abs(s)+std::abs(l)<1e-24f)s=l=0;
        float y=high?x-low+(2-k)*b:low;
        return 1.35f*sat(y*.74f);
    }
};
struct Path {
    Stage hi,lo;
    float prev=0,back=0,dc=0,band=0,leak=0;
    float detect(float x,float a,float b){
        dc+=a*(x-dc); band+=b*(x-dc-band);
        if(std::abs(dc)+std::abs(band)<1e-24f)dc=band=0;
        return band;
    }
    float run(float x,float gh,float gl,float qh,float ql,float fb,float dcCoeff){
        x=sat(x+fb*back);
        float y=lo.run(hi.run((x+prev)*.5f,gh,qh,true),gl,ql,false);
        y=.5f*(y+lo.run(hi.run(x,gh,qh,true),gl,ql,false));
        prev=x;leak+=dcCoeff*(y-leak);
        if(std::abs(leak)<1e-24f)leak=0;
        return back=y-leak;
    }
};
struct Osc {
    float phase=0;
    // Polynomial step correction as in the SDK's dsp/oscillator.h.
    static float step(float t,float d){
        if(t<d){float a=1-t/d;return -a*a;}
        if(t>1-d){float a=1+(t-1)/d;return a*a;}
        return 0;
    }
    float run(float d,int wave,float width,float& pulse){
        d=lim(d,.000001f,.445f);
        float t=phase;phase+=d;if(phase>=1)phase-=1;
        float u=t-width;if(u<0)u+=1;
        float edge=step(t,d);
        pulse=(t<width?1.f:-1.f)+edge-step(u,d);
        if(wave==1)return 2*t-1-edge;
        if(wave==2)return pulse;
        return 1-4*std::abs(t-.5f);
    }
};
struct Envelope {
    int phase=0,delayLeft=0,tail=0;
    bool prior=false;
    float level=0;
    float run(bool gate,int delay,int hold,float a,float d,float sus,float r,bool retrig){
        if(gate&&(!prior||retrig)){phase=1;delayLeft=delay;tail=0;}
        if(prior&&!gate)tail=hold;
        prior=gate;
        if(!gate&&tail<=0)phase=0;
        if(tail>0)--tail;
        if(phase==1&&delayLeft--<=0)phase=2;
        if(phase==2){level+=a*(1.25f-level);if(level>=1){phase=3;level=1;}}
        else if(phase==3)level+=d*(sus-level);
        else {level-=r*level;if(level<1e-6f)level=0;}
        return level;
    }
};
struct Voice {
    Osc one,two;
    Envelope a,b;
    Path path[2];
    uint32_t rng=1247067;
    uint64_t age[128]={},counter=0;
    bool held[128]={},pedal=false,key=false,forced=false;
    float note=60,vel=1,pitch=0,wheel=0,base=0,tracked=110,confidence=0;
    int period=0,lastPeriod=0;
    bool negative=false,detGate=false,clock=false,started=false;
    float voiceGain=0,mg=0,sample=0,mv=0,amp=0,pink=0,env=0,white=0;
    float gh=0,gl=0,inc1=0,inc2=0;
    unsigned tick=0;
    void midi(const mpc::MidiEvent& e,int priority,bool multi){
        int n=e.note()&127;
        if(e.isPitchBend()){pitch=e.pitchBend()/8192.f;return;}
        if(e.isController()&&e.controller()==1){wheel=e.controllerValue()/127.f;return;}
        if(e.isAllNotesOff()){
            for(int i=0;i<128;++i){age[i]=0;held[i]=false;}
            key=false;pedal=false;forced=false;
            if(e.controller()==120){a={};b={};amp=0;}
            return;
        }
        if(e.isController()&&e.controller()==64){
            pedal=e.controllerValue()>=64;
            if(!pedal)for(int i=0;i<128;++i)if(!held[i])age[i]=0;
        } else if(e.isNoteOn()){
            held[n]=true;age[n]=++counter;vel=e.velocity()/127.f;forced=multi||!key;
        } else if(e.isNoteOff()){held[n]=false;if(!pedal)age[n]=0;}
        else return;
        int best=-1;
        for(int j=0;j<128;++j)if(age[j]&&(best<0||priority==0||(priority==2&&age[j]>age[best])))best=j;
        key=best>=0;if(key)note=float(best);
        tick=0;
    }
    // Qualified rising crossings on the band-limited detector, with dropout.
    void analyse(float x,float energy,float sr,float threshold,float release){
        env+=(energy-env)*(energy>env?lim(1500/sr):release);
        if(env<1e-20f)env=0;
        detGate=env>threshold*(detGate?.65f:1.f);
        if(period<int(sr))++period;
        if(x<-.12f*env)negative=true;
        if(x>.12f*env&&negative){
            negative=false;
            if(period>sr/1500&&period<sr/32&&detGate){
                if(std::abs(period-lastPeriod)<period*.15f){
                    tracked=sr/period;confidence=1;
                }
                lastPeriod=period;
            }
            period=0;
        }
        confidence=std::max(0.f,confidence-12.f/sr);
        if(!detGate)confidence=0;
    }
};
}
class TwentyEngine : public mpc::Plugin {
#include "panel.inc"
    twenty::Voice v;
    twenty::Tables t;
    float sr=44100,values[countParams]={};
    bool primed=false;
    static mpc::PluginInfo identity(){
        mpc::PluginInfo p;
        p.name=TW_NAME;p.vendor="GreasyCratez";
        p.uniqueId=MPC_FOURCC(TW_UID[0],TW_UID[1],TW_UID[2],TW_UID[3]);
        p.version=2000;p.isInstrument=!TW_FX;p.numInputs=TW_FX?2:0;p.numOutputs=2;p.tailSamples=88200;
        return p;
    }
public:
    TwentyEngine():mpc::Plugin(identity()){registerPanel();t.init();}
    void prepare(double rate,int) override {sr=twenty::lim(float(rate),8000,384000);reset();}
    void reset() override {v={};primed=false;}
    void process(mpc::ProcessContext& c) override {
        using namespace twenty;
        float p[countParams];
        for(int k=0;k<countParams;++k)p[k]=get(k);
        if(!primed){std::copy(p,p+countParams,values);primed=true;}
        const float smooth=lim(420/sr);
        auto time=[&](int k){return .001f*t.oct(1.38f*p[k]);};
        auto coeff=[&](int k){return lim(2.8f/(sr*time(k)));};
        const float a1=coeff(k_rise),r1=coeff(k_fall),a2=coeff(k_attack),d2=coeff(k_decay),r2=coeff(k_release);
        const int delay=p[k_delay]>0?int(sr*time(k_delay)):0,hold=p[k_hold]>0?int(sr*time(k_hold)):0;
        const float glide=p[k_glide]>0?lim(1/(sr*time(k_glide))):1;
        const float mgStep=.04f*t.oct(1.05f*p[k_rate])/sr;
        const float asym=.02f+.096f*p[k_shape];
        const float sus=.1f*p[k_sustain];
        const int w1=int(p[k_wave1]),w2=int(p[k_wave2]);
        const float scale1=t.oct(p[k_foot1]-2),scale2=t.oct(p[k_foot2]-1+p[k_detune]/12);
#if TW_FX
        const float threshold=t.oct(p[k_threshold]/6.0206f),trim=t.oct(p[k_trim]/6.0206f);
        const float lo=p[k_low]*6.283185f,hi=p[k_high]*6.283185f;
        const float da=lo/(sr+lo),db=hi/(sr+hi),fall=1000/(sr*p[k_follow]);
        const float cv=t.oct(p[k_cv]/12);
#else
        int midi=0;
#endif
        for(int i=0;i<c.numFrames;++i){
            float dry[2]={},wetIn[2]={};
            float envSource=0,keySource=0,extra=0;
#if TW_FX
            float detector[2];
            for(int j=0;j<2;++j){
                dry[j]=c.inputs&&j<c.numInputs&&c.inputs[j]?lim(c.inputs[j][i],-8,8):0;
                float pre=1.4f*sat(dry[j]*trim*1.6f);
                detector[j]=v.path[j].detect(pre,da,db);
                wetIn[j]=p[k_feed]<.5f?dry[j]*trim:(p[k_feed]<1.5f?pre:detector[j]);
            }
            if(p[k_link]>.5f)wetIn[0]=wetIn[1]=(wetIn[0]+wetIn[1])*.5f;
            v.analyse(detector[0],std::max(std::abs(detector[0]),std::abs(detector[1])),sr,threshold,fall);
            v.key=v.detGate;envSource=lim(v.env*.45f*p[k_sens]);keySource=lim(v.tracked/440,0,2)*v.confidence;extra=v.detGate?1.f:0;
#else
            while(midi<c.numMidiEvents&&c.midi[midi].sampleOffset<=i)
                v.midi(c.midi[midi++],int(p[k_priority]),p[k_retrigger]>.5f);
            envSource=lim(v.wheel+p[k_wheel]*.1f,-1,1);keySource=(v.note-60)/48;extra=p[k_switchOn];
#endif
            v.rng^=v.rng<<13;v.rng^=v.rng>>17;v.rng^=v.rng<<5;
            v.white=(float(v.rng>>8)*(1.f/8388608.f))-1;
            v.pink+=.045f*(v.white-v.pink);
            float pink=lim(v.pink*4,-1,1);
            v.mg+=mgStep;if(v.mg>=1)v.mg-=1;
            float tri=2*(v.mg<asym?v.mg/asym:(1-v.mg)/(1-asym))-1;
            float pulse=v.mg<asym?1.f:0.f;
            float aux[]={0,v.white,pink,tri,pulse,-v.a.level,v.sample,extra,TW_FX?envSource:float(v.key)};
            auto route=[&](int k,float normal){return p[k]<.5f?normal:aux[int(p[k])];};
            bool clock=route(k_clock,pulse)>.3f;
            if(clock&&!v.clock)v.sample=route(k_sample,pink);
            v.clock=clock;
            bool g=route(k_trig,float(v.key))>.3f;
            float eg1=v.a.run(route(k_trig1,float(g))>.3f,delay,0,a1,1,1,r1,v.forced);
            float eg2=v.b.run(g,0,hold,a2,d2,sus,r2,v.forced);
            v.forced=false;
            float src[]={0,tri,eg1,eg2,-eg2,v.sample,v.mv,envSource,keySource};
            auto link=[&](int k,float normal){return p[k]<.5f?normal:src[int(p[k])];};
            v.mv=lim(link(k_mvIn,0)*lim(route(k_mvCtrl,eg1))*p[k_modamp]*.12f,-1,1);
            src[6]=v.mv;
            float total=link(k_total,tri);
            if((v.tick++&7)==0){
                for(int k:{k_lp,k_hp,k_hq,k_lq,k_drive,k_vol,k_v1,k_v2,k_feedback,k_noise,k_pw,k_hmg,k_lmg,k_he,k_le
#if TW_FX
                    ,k_mix,k_tracked
#endif
                }){
                    values[k]+=lim(smooth*8)*(p[k]-values[k]);
                    if(std::abs(values[k])<1e-20f)values[k]=0;
                }
                auto hz=[&](int f,int m,int e,int jack){
                    float oct=values[f]+.44f*values[m]*total+.72f*values[e]*link(jack,eg2-sus);
                    return lim(18*t.oct(oct),12,std::min(19400.f,.4f*sr));
                };
                v.gh=t.warp(hz(k_hp,k_hmg,k_he,k_hpf),sr);
                v.gl=t.warp(hz(k_lp,k_lmg,k_le,k_lpf),sr);
#if TW_FX
                float freq=v.tracked*cv;
#else
                float freq=440*t.oct((v.note-69+v.pitch*p[k_bend])/12);
#endif
                if(!v.started&&v.key){v.base=freq;v.started=true;}
                v.base+=lim(8*glide)*(freq-v.base);
                float mod=p[k_tune]/1200+.042f*p[k_pitchMg]*total+.2f*p[k_pitchEnv]*link(k_pitch,eg1);
                float base=v.base*t.oct(mod)/sr;
                v.inc1=base*scale1;v.inc2=base*scale2;
            }
            float p1,p2;
            float osc1=v.one.run(v.inc1,w1,.5f-.048f*values[k_pw],p1);
            float osc2=v.two.run(v.inc2,w2==0?1:2,w2==2?.18f:.5f,p2);
            if(w1==3)osc1=v.white;
            if(w2==3)osc2=-p1*p2;
            float synth=.07f*(values[k_v1]*osc1+values[k_v2]*osc2);
            const float ext=values[k_noise]*.06f*(p[k_color]>.5f?pink:v.white)+.27f*route(k_ext,0);
            float gain=eg2;
#if TW_FX
            gain=p[k_amp]<.5f?1.f:(p[k_amp]<1.5f?eg2:envSource);
            v.voiceGain+=smooth*(v.confidence-v.voiceGain);
            if(v.voiceGain<1e-12f)v.voiceGain=0;
            synth*=values[k_tracked]*.01f*v.voiceGain;
#else
            gain*=1-(1-v.vel)*.1f*p[k_vel];
#endif
            v.amp+=lim(2400/sr)*(lim(gain+link(k_gain,0),0,1.4f)-v.amp);
            if(v.amp<1e-10f)v.amp=0;
            float level=.1f*values[k_vol];
            float drive=.36f+.048f*values[k_drive]*values[k_drive];
            for(int j=0;j<(TW_FX?2:1);++j){
                float x=(wetIn[j]+synth+ext)*drive;
                float y=v.path[j].run(x,v.gh,v.gl,.235f*values[k_hq],.235f*values[k_lq],.093f*values[k_feedback],32/sr);
                y=sat(y*v.amp*(TW_FX?1.08f:.68f));
#if TW_FX
                y=dry[j]+values[k_mix]*.01f*(y-dry[j]);
#else
                (void)dry;
#endif
                c.outputs[j][i]=std::abs(level*y)<1e-24f?0:level*y;
            }
#if !TW_FX
            c.outputs[1][i]=c.outputs[0][i];
#endif
        }
    }
};

