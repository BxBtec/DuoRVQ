#pragma once
#include "fixed.hpp"
#include <cmath>

namespace rvq {
// Integer arithmetic code, 32-bit inclusive interval with E3 underflow handling.
// At the start of a symbol, the interval contains at least 2^30 values.
class Arithmetic {
    static constexpr U half=U(1)<<31, quarter=U(1)<<30;
    U lo=0,hi=~U(0),cur=0;
    const B* src;
    B* dst;
    size_t n,offset=0,pending=0;
    U read() {
        size_t i=offset++;
        return (i/8<n) ? ((src[i/8]>>(7-i%8))&1) : 0;
    }
    void write(U bit) {
        size_t i=offset++;
        check(i/8<n);
        if(i%8==0) dst[i/8]=0;
        dst[i/8]|=B(bit<<(7-i%8));
    }
    void flush(U bit) {
        write(bit);
        while(pending) { write(bit^1U); --pending; }
    }
public:
    Arithmetic(const B* s,B* d,size_t bytes):src(s),dst(d),n(bytes) {
        check(n && (bool(src)!=bool(dst)));
        if(src) for(int i=0;i<32;++i) cur=(cur<<1)|read();
    }
    int symbol(const U* cdf,int value) {
        V span=V(hi)-lo+1;
        U total=cdf[bins];
        if(src) {
            U f=U(((V(cur-lo)+1)*total-1)/span);
            value=int(std::upper_bound(cdf+1,cdf+bins+1,f)-(cdf+1));
        }
        check(value>=0 && value<bins);
        hi=lo+U(span*cdf[value+1]/total-1);
        lo+=U(span*cdf[value]/total);
        for(;;) {
            if(hi<half) { if(dst) flush(0); }
            else if(lo>=half) {
                if(dst) flush(1);
                lo-=half; hi-=half; cur-=half;
            } else if(lo>=quarter && hi<3*quarter) {
                if(dst) ++pending;
                lo-=quarter; hi-=quarter; cur-=quarter;
            } else break;
            lo<<=1; hi=(hi<<1)|1;
            if(src) cur=(cur<<1)|read();
        }
        return value;
    }
    size_t finish() {
        if(dst) { ++pending; flush(lo>=quarter); }
        return (offset+7)/8;
    }
};

inline void probabilities(const I* logits,U* cdf) {
    I mx=*std::max_element(logits,logits+bins);
    V total=0;
    for(int i=0;i<bins;++i) {
        cdf[i+1]=fn.prob(mx-logits[i]);
        total+=cdf[i+1];
    }
    int shift=64-__builtin_clzll(total)-28;
    U s=0;
    cdf[0]=0;
    for(int j=1;j<=bins;++j) {
        s+=1+(cdf[j]>>shift); // nonzero support even on a domain shift
        cdf[j]=s;
    }
}
} // namespace rvq
