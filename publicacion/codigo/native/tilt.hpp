#pragma once
#include "fixed.hpp"
#include "coder.hpp"

namespace rvq {
// A single online coefficient per book, initialized at zero. Decoder-side
// construction from the *existing history embeddings*, not RVQ centroids.
// Scaling and the one-dimensional Newton update are part of the format.
// Both the mean of the next innovation and its observed component use
// the same standardization. Current-frame labels are strictly exclusive.
class Tilt {
    struct State { I beta=0; L information=0; };
    std::array<State,16> fit{};
    int books,d;
    I den;
    std::vector<int16_t> table;
    I residual[320]{},mean[320]{},feature[bins]{},expected=0;
    int16_t* rows(int j){return table.data()+j*bins*d;}
public:
    Tilt(int levels,int dim):books(levels),d(dim),den(I(root_floor(V(d)<<24))) {
        check(d>=1 && d<=320 && books>0 && books<=16);
        table.resize(books*bins*d);
    }
    void install(int j,const I* z){
        L center[320]{};
        for(int i=0;i<bins;++i)for(int r=0;r<d;++r)center[r]+=z[i*d+r];
        for(int r=0;r<d;++r)center[r]/=bins;
        // Inputs are int8 with positive scale <= 2^23 divided by 2^10.
        // The centered square sum is bounded by 320*1024*2^42.
        V ss=0;
        for(int i=0;i<bins;++i) for(int r=0;r<d;++r) {
            L a=z[i*d+r]-center[r];
            ss+=V(a*a);
        }
        I scale=I(std::max<U>(1,root_floor(ss/(bins*d))));
        int16_t* q=rows(j);
        for(int i=0;i<bins;++i) for(int r=0;r<d;++r) {
            L a=z[i*d+r]-center[r];
            q[i*d+r]=int16_t(std::clamp<L>(a*1024/scale,-20480,20480)); // Q10
        }
    }
    void reset(){for(auto& v:fit)v=State{};}
    void adjust(int j,I* logits,U* cdf){
        if(!j)std::fill_n(residual,d,0);
        auto x=rows(j);
        if(j+1<books){
            probabilities(logits,cdf);
            L accum[320]{};
            for(int i=0;i<bins;++i){
                L p=cdf[i+1]-cdf[i];
                for(int r=0;r<d;++r)accum[r]+=p*x[i*d+r];
            }
            for(int r=0;r<d;++r)mean[r]=I(accum[r]/cdf[bins]);
        }
        if(!j)return;
        State& s=fit[j];
        for(int i=0;i<bins;++i){
            L z=0;
            for(int r=0;r<d;++r)z+=L(residual[r])*x[i*d+r];
            feature[i]=I(std::clamp<L>(-z/den,-8192,8192)); // Q8
            logits[i]=clip(L(logits[i])+round_shift(L(feature[i])*s.beta,10));
        }
        probabilities(logits,cdf);
        L mu=0,b=0;
        for(int i=0;i<bins;++i){
            L p=cdf[i+1]-cdf[i];
            mu+=p*feature[i];
            b+=p*feature[i]*feature[i];
        }
        L n=cdf[bins];
        expected=I(mu*256/n); // Q16
        L var=std::max<L>(0,b/n-L(expected)*expected/65536);
        // Information accumulates over the independent file/block only.
        s.information+=var;
    }
    void observe(int j,int symbol){
        if(j){
            State& s=fit[j];
            L g=256*L(feature[symbol])-expected;
            L step=65536*g/(s.information+64*65536);
            s.beta=I(std::clamp<L>(s.beta+step,0,65536));
        }
        if(j+1<books){
            auto x=rows(j)+symbol*d;
            for(int r=0;r<d;++r)residual[r]+=x[r]-mean[r];
        }
    }
};
} // namespace rvq
