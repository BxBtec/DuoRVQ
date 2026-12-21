#pragma once
#include "fixed.hpp"

namespace rvq {
// Online log-linear calibration. The context is computed from the distribution
// before observing the target, and updates use the just-coded symbol. All
// state is discarded on seek. No gradients enter the frozen audio network.
class Adapt {
    static constexpr int groups=6,slots=8;
    int method;
    I beta=0,mean=0;
    std::array<I,bins> logp{};
    std::vector<std::array<int16_t,bins>> coeff;
    std::array<int,groups> address{};
    // Natural log, Q10. Linear interpolation in mantissa, more accurate
    // than 0.002 nats. Powers of two use the nearest Q10 multiple of ln 2.
    static I ln(U x) {
        static constexpr I lut[]={0,62,121,176,228,278,326,372,415,457,497,536,573,609,644,677,710};
        int e=31-__builtin_clz(x);
        U y=((x<<(31-e))>>19)&4095;
        int b=y>>8;
        return (e*726817+512)/1024+lut[b]+((lut[b+1]-lut[b])*(y&255)+128)/256;
    }
    static int rank(const U* cdf,int id) {
        int i=(113*id+55)%bins,j=(i+503)%bins;
        return cdf[i+1]-cdf[i]>cdf[j+1]-cdf[j];
    }
    bool sharpen()const {return method<=3 || method>=7;}
    bool contextual()const {return method>=4;}
public:
    explicit Adapt(int m):method(m),coeff(contextual()?groups*slots:0) {check(m>=1 && m<=9);}
    void adjust(U* cdf) {
        if(contextual()) for(int i=0;i<groups;++i)
            address[i]=i*slots+rank(cdf,3*i)+2*rank(cdf,3*i+1)+4*rank(cdf,3*i+2);
        V tmp[bins],z=0;
        I offset=ln(cdf[bins])-7098;
        for(int i=0;i<bins;++i) {
            U f=cdf[i+1]-cdf[i];
            I diff=0;
            if(sharpen()){
                logp[i]=ln(f)-offset;
                diff=round_shift(L(beta)*logp[i],16);
            }
            if(contextual()) {
                I s=0;
                for(int b:address)s+=coeff[b][i];
                diff+=s/(groups*4);
            }
            U factor=fn.prob((2048-std::clamp<I>(diff,-2048,2048))*16);
            tmp[i]=V(f)*factor;
            z+=tmp[i];
        }
        int shift=64-__builtin_clzll(z)-28;
        check(shift>=0);
        U s=0;
        L num=0;
        for(int i=0;i<bins;++i) {
            U p=1+U(tmp[i]>>shift);
            if(sharpen())num+=L(logp[i])*p;
            s+=p;
            cdf[i+1]=s;
        }
        if(sharpen())mean=I(num/s);
        if(contextual()) {
            // Subtract expected counts now. Add the observation only after
            // arithmetic coding. The stored coefficients have 12 fraction bits.
            int rate=512<<((method-4)%3);
            V inv=(V(rate)<<40)/s;
            for(int i=0;i<bins;++i) {
                I expected=I((V(cdf[i+1]-cdf[i])*inv+(V(1)<<39))>>40);
                if(!expected)continue;
                for(int b:address)coeff[b][i]=int16_t(std::max<I>(-12288,coeff[b][i]-expected));
            }
        }
    }
    void observe(int x) {
        if(sharpen()) {
            // Score for an inverse-temperature change is log p(x) - E_q log p.
            int j=method<=3 ? method-1 : 1;
            I step=std::clamp<I>(logp[x]-mean,-6144,6144)/(16>>2*j);
            beta=std::clamp<I>(beta-beta/(4096>>2*j)+step,-32768,65536);
        }
        if(contextual()) {
            int rate=512<<((method-4)%3);
            for(int b:address)coeff[b][x]=int16_t(std::min<I>(12288,coeff[b][x]+rate));
        }
    }
};
}
