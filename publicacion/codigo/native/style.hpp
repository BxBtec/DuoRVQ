#pragma once
#include "fixed.hpp"
namespace rvq {
// Low-rank online log-prior adjustment learned from song-level histograms.
// The table stores 16 centered log-frequency loadings in Q5 per symbol.
// Coefficients reset to zero and change only after an observed symbol.
// Scores are based on the log-likelihood gradient f(x)-E_q[f(X)].
using Loading=std::array<int8_t,16>;
class Style {
    using State=std::array<I,16>;
    const Loading* features;
    int schedule;
    int seen=0;
    State theta{},moment{};
public:
    explicit Style(const Loading* table,int index):features(table),schedule(index){}
    void adjust(U* cdf,int j) {
        const Loading* matrix=features+j*bins;
        V prob[bins],total=0;
        for(int i=0;i<bins;++i) {
            I score=0;
            for(int a=0;a<16;++a)score+=matrix[i][a]*theta[a];
            // |f| <= 96, |theta| <= 131072. The dot product fits int32.
            I diff=std::clamp<I>(round_shift(score,13),-2048,2048);
            prob[i]=V(cdf[i+1]-cdf[i])*fn.prob((2048-diff)*16);
            total+=prob[i];
        }
        check(total>0);
        int shift=64-__builtin_clzll(total)-28;
        check(shift>=0);
        U sum=0;
        for(int i=0;i<bins;++i){
            sum+=1+U(prob[i]>>shift);
            cdf[i+1]=sum;
        }
        moment.fill(0);
        V inv=(V(1)<<48)/sum;
        for(int i=0;i<bins;++i) {
            I freq=I((V(cdf[i+1]-cdf[i])*inv+(V(1)<<31))>>32);
            if(!freq)continue;
            for(int a=0;a<16;++a)moment[a]+=freq*matrix[i][a];
        }
    }
    void observe(int j,int symbol){
        const auto& row=features[j*bins+symbol];
        // Scale gradient from Q21 to Q18. The first schedule approaches
        // a slowly adapting estimate, the third remains responsive.
        static constexpr int prior[3]={512,192,96};
        static constexpr int ceiling[3]={4096,1024,256};
        int den=prior[schedule]+std::min(seen/2,ceiling[schedule]);
        for(int i=0;i<16;++i){
            I delta=I(row[i])*65536-moment[i];
            theta[i]=std::clamp<I>(theta[i]+delta/(8*den),-131072,131072);
        }
        ++seen;
    }
};
} // namespace rvq
