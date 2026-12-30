// Standalone numerical regression. Audio-only deterministic source at several rates.
#define GC_PLUGIN_ENTRY(t)
#if EFFECT
#include "../src/TwentyzFX.cpp"
#else
#include "../src/Twentyz.cpp"
#endif
#include <cstdio>
#include <cstdlib>
int main(){
    TwentyEngine inst;
    float l[512],r[512],in1[512],in2[512];
    float* out[]={l,r};const float* in[]={in1,in2};
    auto id=[&](const char* name){
        for(int i=0;i<inst.numParams();++i)if(inst.param(i).id==name)return i;
        std::abort();
    };
    for(int sr:{44100,48000,96000}){
        inst.prepare(sr,512);
        mpc::ProcessContext c;
        c.sampleRate=sr;c.inputs=in;c.outputs=out;c.numInputs=EFFECT?2:0;c.numOutputs=2;
        for(int i=0;i<512;++i){in1[i]=.25f*std::sin(6.2831853*i/256);in2[i]=-in1[i]*.61f;}
        mpc::MidiEvent msg[]={mpc::MidiEvent::noteOn(0,55,103,0),mpc::MidiEvent::noteOn(0,61,74,16)};
        auto play=[&](int blocks){
            double sum=0;
            for(int j=0;j<blocks;++j){
                c.numFrames=j%3==0?512:(j%3==1?32:127);
                c.midi=msg;c.numMidiEvents=(!EFFECT&&j==0)?2:0;
                inst.process(c);
                for(int n=0;n<c.numFrames;++n){
                    for(auto ptr:out){
                        if(!std::isfinite(ptr[n])||std::abs(ptr[n])>1.001f)std::abort();
                        sum+=double(ptr[n])*ptr[n];
                    }
                }
            }return sum;
        };
        for(int p=0;p<inst.numPrograms();++p){
            inst.reset();inst.setProgram(p);
            double energy=play(250);
            if(!(energy>.001))return 2;
            std::printf("%d program %d energy %.2f\n",sr,p,energy);
        }
        for(int k=0;k<inst.numParams();++k){
            for(int j=0;j<=10;++j){
                inst.reset();inst.setProgram(j%6);
                inst.setNormalised(k,j*.1f);
                play(7);
            }
        }
        inst.setProgram(0);inst.reset();
        for(auto k:{"feedback","hq","lq","drive","noise"})inst.set(id(k),10);
        for(int j=0;j<80;++j){
            inst.setNormalised(id("lp"),float(j%17)/16);
            inst.setNormalised(id("hp"),float(j%19)/18);
            play(12);
        }
        inst.reset();inst.setProgram(0);
        double dry=play(200);
        inst.reset();inst.set(id("lpf"),1);inst.set(id("le"),8);
        double mod=play(200);
        if(std::abs(dry-mod)<.005)return 3;
        inst.reset();inst.setProgram(0);
        if(std::abs(dry-play(200))>.01)return 4;
    }
    std::puts("PASS all programs, eleven positions per parameter, peak and return stress, patch and recall");
}

