// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
#include <PerfectHash/PerfectHashOnlineJit.h>
#include <algorithm>
#include <chrono>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#ifdef _WIN32
#include "windows_cpu.h"
#elif defined(__linux__)
#include "linux_cpu.h"
#endif
using namespace std;
using Clock=chrono::steady_clock;
using Word=uint32_t;
using Words=vector<Word>;
using Table=PH_ONLINE_JIT_TABLE;
using Owner=unique_ptr<Table,decltype(&PhOnlineJitReleaseTable)>;
using Context=PH_ONLINE_JIT_CONTEXT;
extern "C" unsigned InspectBatch(Table*,unsigned,unsigned,unsigned*);
static void demand(bool ok,string why) { if(!ok) throw runtime_error(why); }
static string hex_rc(int32_t rc) {
    char text[16];
    snprintf(text,sizeof(text),"0x%08X",unsigned(rc));
    return text;
}
static void check(int32_t rc,const char *where) {
    if(rc) throw runtime_error(string(where)+" "+hex_rc(rc));
}
template<class T> vector<T> load(string path,size_t n){
    ifstream f(path,ios::binary);
    vector<T> data(n);
    demand(f.read((char*)data.data(),n*sizeof(T)) && f.peek()==EOF,path);
    return data;
}
template<class F> uint64_t timed(F f){
    auto start=Clock::now();
    int32_t rc=f();
    auto ns=chrono::duration_cast<chrono::nanoseconds>(Clock::now()-start).count();
    check(rc,"lookup");
    return ns;
}
struct Case {
    string id; Word n,h,bits,flags,elements,count,seeds[5];
    bool read(istream &in) {
        if(!(in>>id>>n>>h>>bits>>flags>>elements>>count))return false;
        for(auto &s:seeds) demand(bool(in>>s),"malformed seeds");
        return true;
    }
    void run(string path,string mode){
        const bool fast=flags & PH_ONLINE_JIT_CREATE_FLAG_FASTRANGE;
        const Words keys=load<Word>(path+id+".keys",n), ref=load<Word>(path+id+".expected",n);
        const auto bytes=load<unsigned char>(path+id+".table",elements*bits/8);
        Words out(n);
        Context *ctx=nullptr;
        check(PhOnlineJitOpen(&ctx),"open");
        unique_ptr<Context,decltype(&PhOnlineJitClose)> scope(ctx,PhOnlineJitClose);
        check(PhOnlineJitSetMaxConcurrency(ctx,1),"concurrency");
        check(PhOnlineJitSetDeterministicRngSeed(ctx,0x2021050819811025ULL,1),"rng");
        // Zero bytes keep the random draw. Pin a zero MSR shift with
        // the nonzero byte 32, masked to zero by GraphApplySeedMasks.
        Word pins[5];
        copy(seeds,seeds+5,pins);
        if(h==0 && !fast){
            if(!(pins[2]&255))pins[2]|=0x20;
            if(!(pins[2]&0xff00))pins[2]|=0x2000;
        }
        check(PhOnlineJitSetMaxSolveAttempts(ctx,1),"limit");
        check(PhOnlineJitSetCreateSeeds(ctx,pins,count),"seeds");
        auto create=[&](){
            Table *t=nullptr;
            check(PhOnlineJitCreateTable32Ex(ctx,(PH_ONLINE_JIT_HASH_FUNCTION)h,
                                            keys.data(),n,flags,&t),"create");
            Owner held(t,PhOnlineJitReleaseTable);
            PH_ONLINE_JIT_CUDA_TABLE_DESCRIPTOR d{};
            d.SizeOfStruct=sizeof(d);
            check(PhOnlineJitGetCudaTableDescriptor(t,&d),"descriptor");
            auto &i=d.Info;
            PH_ONLINE_JIT_TABLE_METRICS m{};
            check(PhOnlineJitGetTableMetrics(t,&m),"metrics");
            demand(i.NumberOfKeys==n && i.NumberOfTableElements==elements &&
                   i.AssignedElementSizeInBytes*8==bits && i.HashFunctionId==h &&
                   bool(d.Flags & PH_ONLINE_JIT_CREATE_FLAG_FASTRANGE)==fast &&
                   bool(d.Flags & PH_ONLINE_JIT_CREATE_FLAG_BIPARTITE)==fast &&
                   i.Seed1==seeds[0] && i.Seed2==seeds[1] && i.Seed3==seeds[2] &&
                   i.Seed4==seeds[3] && i.Seed5==seeds[4] &&
                   m.NumberOfAttempts==1,
                   id+" literal replay mismatch, attempts="+to_string(m.NumberOfAttempts));
            void *p=nullptr; size_t sz=0,ne=0; Word elem=0;
            check(PhOnlineJitGetCudaTableData(t,&p,&sz,&elem,&ne),"table bytes");
            bool equal=sz==bytes.size() && !memcmp(p,bytes.data(),sz);
            PhOnlineJitFreeCudaTableData(p);
            demand(equal,id+" different assigned table");
            return held;
        };
        Owner table(nullptr,PhOnlineJitReleaseTable);
        unsigned width=1,state=0,lanes=0;
        vector<double> builds;
        string isa="scalar";
        auto prefix=[&](string tier){
            cout<<"{\"id\":\""<<id<<"\",\"tier\":\""<<tier<<"\",\"width\":"<<width
                <<",\"isa\":\""<<isa<<"\",\"jit_state\":"<<state
                <<",\"lanes\":"<<lanes<<",\"is_vector\":"<<((state&2)?"true":"false");
        };
        auto measure=[&](string tier,auto fn){
            constexpr int sampleCount=9, passes=8;
            vector<uint64_t> samples;
#if defined(_WIN32) || defined(__linux__)
            CPU_SAMPLE cpuSamples[sampleCount];
#endif
            for(int j=0;j<=sampleCount;++j){
                uint64_t total=0;
                for(int k=0;k<passes;++k){
                    fill(out.begin(),out.end(),UINT32_MAX);
#if defined(_WIN32) || defined(__linux__)
                    if(j && k == 0) ReadBenchCpu(&cpuSamples[j-1].Before, true);
#endif
                    total+=timed(fn);
#if defined(_WIN32) || defined(__linux__)
                    if(j && k == passes-1) ReadBenchCpu(&cpuSamples[j-1].After, false);
#endif
                    demand(out==ref,id+" "+tier+" parity");
                }
                if(j)samples.push_back(total);
            }
            prefix(tier);
            if(!builds.empty()){
                cout<<",\"compile_cold_us\":"<<builds.front()<<",\"compile_samples_us\":[";
                for(size_t k=0;k<builds.size();++k)cout<<(k?",":"")<<builds[k];
                auto warm=builds; sort(warm.begin()+1,warm.end());
                cout<<"],\"compile_warm_us\":"<<warm[1+(warm.size()-1)/2];
            }
            cout<<",\"status\":\"ok\",\"queries\":"<<passes*n<<",\"samples_ns\":[";
            for(size_t k=0;k<samples.size();++k)cout<<(k?",":"")<<samples[k];
            cout<<"]";
#if defined(_WIN32) || defined(__linux__)
            PrintBenchCpu(cpuSamples, sampleCount);
#endif
            cout<<"}"<<endl;
        };
        auto scalar=[&](){
            int32_t rc=0;
            for(unsigned j=0;j<n;++j)rc|=PhOnlineJitIndex32(table.get(),keys[j],out.data()+j);
            return rc;
        };
        auto batch=[&](){return PhOnlineJitIndex32Batch(table.get(),keys.data(),n,out.data());};
        if(mode!="llvm"){
            table=create();
            measure("C_Portable_Scalar",scalar);
            measure("C_Portable_BatchPrefetch",[&](){
                return PhOnlineJitIndex32BatchPrefetch(table.get(),keys.data(),n,out.data());
            });
        }
        for(bool raw:{true,false}){
            if((raw&&mode=="llvm")||(!raw&&mode=="raw"))continue;
            auto backend=raw?PhOnlineJitBackendRawDogJit:PhOnlineJitBackendLlvmJit;
            for(unsigned w:{1u,4u,8u,16u}){
                width=w; state=0; lanes=0; builds.clear();
                string tier=raw?(w==1?"RawDog_Scalar_API":"RawDog_SIMD"):
                                (w==1?"LLVM_MCJIT_Scalar":"LLVM_MCJIT_Batch");
                auto cap=PhOnlineJitMaxIsaAuto;
                isa=w==1?"scalar":"auto";
#if defined(__aarch64__) || defined(_M_ARM64)
                if(w>1 && raw) cap=PhOnlineJitMaxIsaNeon;
#else
                if(w>1)cap=w==16?PhOnlineJitMaxIsaAvx512:PhOnlineJitMaxIsaAvx2;
#endif
                int32_t rc=0;
                for(int j=0;j<4;++j){
                    table.reset();
                    table=create();
                    PH_ONLINE_JIT_BACKEND effective{};
                    unsigned actual=0;
                    auto t0=Clock::now();
                    rc=PhOnlineJitCompileTableEx(ctx,table.get(),backend,w,cap,
                        PH_ONLINE_JIT_COMPILE_FLAG_STRICT_VECTOR_WIDTH,&effective,&actual);
                    auto ns=chrono::duration_cast<chrono::nanoseconds>(Clock::now()-t0).count();
                    if(rc){
                        // The standalone online ABI returns PH_E_NOT_IMPLEMENTED
                        // for an unsupported backend or width.
                        if(j || uint32_t(rc)!=0xE0040230u) check(rc,"JIT compilation");
                        break;
                    }
                    demand(effective==backend && actual==w,id+" unexpected backend or width");
                    builds.push_back(ns/1000.);
                    state=InspectBatch(table.get(),w,raw,&lanes);
                    demand((state&1)!=0,id+" invalid binding");
                    if(raw && w>1)demand(state==31,id+" SIMD proof failed x"+to_string(w)+" state="+to_string(state));
                    if(raw && w==1)demand(state&8,id+" no scalar batch");
                }
                if(rc){
                    prefix(tier);
                    cout<<",\"status\":\"unsupported\",\"rc\":\""<<hex_rc(rc)<<"\"}"<<endl;
                    continue;
                }
                if(w==1){
                    measure(tier,scalar);
                    if(raw)measure("RawDog_Emitted_Scalar_Batch",batch);
                }else{
#if defined(__aarch64__) || defined(_M_ARM64)
                    isa=raw?"NEON":"LLVM";
#else
                    isa=raw?(lanes==16?"AVX512":lanes==8?"AVX2":"AVX128"):"LLVM";
#endif
                    measure(tier,batch);
                }
            }
        }
    }
};
int main(int argc,char **argv)try{
    demand(PhOnlineJitGetHashAbiVersion()==3,"requires PerfectHash JIT ABI 3");
    demand(argc>1,"online fixtures [first_row last_row [raw|llvm]] (zero-based, inclusive)");
#ifdef _WIN32
    ConfigureWindowsCpu();
#endif
    string dir=string(argv[1])+"/";
    ifstream in(dir+"cases.txt");
    int first=argc>2?stoi(argv[2]):0, last=argc>3?stoi(argv[3]):39;
    string mode=argc>4?argv[4]:"all";
    cout<<setprecision(12);
    Case c{};
    int i=0;
    while(c.read(in)){
        if(i>=first&&i<=last)c.run(dir,mode);
        ++i;
    }
    demand(i==40,"incomplete manifest");
    return 0;
}catch(const exception& e){
    cerr<<"online error "<<e.what()<<endl;return 1;
}
