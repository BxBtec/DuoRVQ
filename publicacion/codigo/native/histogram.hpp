#pragma once
#include "fixed.hpp"

namespace rvq {
// Variable-memory Dirichlet smoothing. Each expert mixes a shared categorical
// prior with the histogram of a trailing window. Their posterior mixture can
// be coded in O(K * windows) rather than O(K * experts).
class Histogram {
    static constexpr int nw=5,na=8;
    static constexpr int length[nw]={0,1,16,128,1024};
    static constexpr int alpha[na]={1,4,16,64,256,1024,4096,65536};
    static constexpr U weight=1<<23;
    static constexpr U unit=1<<26;
    std::array<U,bins> prior{};
    std::array<std::array<U,bins>,nw> count{};
    std::array<S,1024> ring{};
    struct Expert {
        int window,a;
        U mass;
    };
    std::vector<Expert> ex;
    int windows;
    int t=0;
    int size(int w)const {return w ? std::min(t,length[w]) : t;}
public:
    Histogram(Reader& r,int flags):windows(flags&2 ? nw : 1) {
        if(flags&1) {
            // 16-bit positive frequencies with sum 65535 (last entry inferred).
            U left=65535;
            for(int i=0;i<bins-1;++i) {
                U p=r.small();
                check(p>0 && p<left);
                prior[i]=p*1024;
                left-=p;
            }
            prior.back()=left*1024;
        } else prior.fill(unit/bins);
        for(int w=0;w<windows;++w) for(int a:alpha)
            ex.push_back({w,a,0});
        reset();
    }
    void reset() {
        t=0;
        for(int w=0;w<windows;++w) count[w].fill(0);
        for(auto& e:ex) e.mass=weight/U(ex.size());
    }
    void cdf(U* out)const {
        // Q34 coefficients per observation, Q24 common prior coefficient.
        V mix[nw]={},base=0;
        for(const auto& e:ex) {
            int n=size(e.window)+e.a;
            mix[e.window]+=(V(e.mass)<<11)/n;
            base+=(V(e.mass)*e.a*2)/n;
        }
        U total=0;
        out[0]=0;
        for(int i=0;i<bins;++i) {
            V v=base*prior[i];
            V val=mix[0]*count[0][i];
            if(windows==nw) {
                for(int w=1;w<nw;++w) val+=mix[w]*count[w][i];
            }
            total+=1+U(((val<<16)+v+(V(1)<<23))>>24);
            out[i+1]=total;
        }
    }
    void observe(int x) {
        // Fixed share: each expert receives 1/2^18 of the mass at every step.
        V likelihood[nw*na],s=0;
        size_t i=0;
        for(const auto& e:ex) {
            int n=size(e.window)+e.a;
            V p=(V(count[e.window][x])*unit+V(e.a)*prior[x])/n;
            V u=V(e.mass)*std::max<V>(1,p);
            likelihood[i++]=u;
            s+=u;
        }
        for(i=0;i<ex.size();++i)
            ex[i].mass=32+U((__uint128_t(likelihood[i])*(weight-32*ex.size())+s/2)/s);
        ++count[0][x];
        for(int w=1;w<windows;++w) {
            if(t>=length[w]) --count[w][ring[(t-length[w])&1023]];
            ++count[w][x];
        }
        ring[t&1023]=S(x);
        ++t;
    }
};
} // namespace rvq
