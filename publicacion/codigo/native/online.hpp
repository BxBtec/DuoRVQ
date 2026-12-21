#pragma once
#include "fixed.hpp"
#include "coder.hpp"
#include "histogram.hpp"

namespace rvq {
// Sequential log-linear prediction on top of already installed codebooks.
// The coordinate table is materialized on installation. There are no
// learned song-independent weights. A seek initializes every weight to 0.
//
// h = [past code coordinates, current prefix] / 24
// u_i = normalized coordinates of code i
// p_i ∝ exp(u_i^T W h)
// W += eta (u_x - E_p[u]) h^T / ((dim(h) + ||h||^2)/2)
//
// W is Q22. The expected coordinate is accumulated with a Q20 approximate
// distribution, then rounded to Q6 in table units. Rounding and clipping
// are normative at both ends. A separate memory policy may recalibrate
// the probabilities after this predictor, but never supplies its targets.
class Online {
    int k,d,history,step,pitch,ring=0,current=0;
    bool anneal;
    int cooling=0;
    std::vector<int8_t> coord;
    std::vector<B> lag;
    Vec past,features;
    std::vector<Vec> maps;
    std::vector<Histogram> prior;
    I alpha[128]{};
    const int8_t* point(int book,int i) const {
        return coord.data()+(book*bins+i)*d;
    }
    int length(int j)const{return (history*k+j)*d;}
public:
    Online(Reader& r,int levels,int width,int lags,int flags)
       :k(levels),d(width),history(lags),step(flags&15),pitch(k*d),anneal(flags&128) {
        check(k>=4 && k<=16 && d>=4 && d<=128 && d%4==0);
        check(history>=1 && history<=6 && step>=1 && step<=10);
        for(int i=0;i<history;i++){
            int n=r.byte();
            check(n>=1 && n<=128 && (lag.empty() || lag.back()<n));
            lag.push_back(B(n));
        }
        check(length(k)*k*d<=4000000);
        ring=int(lag.back())+1;
        past.resize(pitch*ring);
        features.resize(length(k));
        for(int i=0;i<k;i++)maps.emplace_back(length(i)*d);
        coord.resize(k*bins*d);
        std::memcpy(coord.data(),r.take(coord.size()),coord.size());
        if(flags&16)for(int i=0;i<k;i++)prior.emplace_back(r,2);
    }
    void frame(int t){
        if(t==0){
            std::fill(past.begin(),past.end(),0);
            for(auto& m:maps)std::fill(m.begin(),m.end(),0);
            for(auto& h:prior)h.reset();
        }
        cooling=anneal?int(t>=4096)+int(t>=16384):0;
        current=t%ring;
        for(int i=0;i<history;i++){
            int u=current-lag[i];
            if(u<0)u+=ring;
            std::copy_n(past.data()+pitch*u,pitch,features.data()+pitch*i);
        }
    }
    void predict(int j,U* cdf){
        const int n=length(j);
        I y[128],logits[bins];
        for(int i=0;i<d;i++){
            const I* w=maps[j].data()+i*n;
            // length <= 14,336. Accumulate before rescaling.
            L dot=0;
            for(int b=0;b<n;b++)dot+=L(features[b])*w[b];
            y[i]=std::clamp<I>(I(dot/(24*256)),-8*one,8*one);
        }
        for(int i=0;i<bins;i++){
            const int8_t* u=point(j,i);
            L v=0;
            for(int b=0;b<d;b++)v+=u[b]*y[b];
            logits[i]=clip(v/24);
        }
        probabilities(logits,cdf);
        if(!prior.empty()){
            // Multiplicative update of a switching time-window prior.
            // The same reweighted probabilities define the gradient.
            U base[bins+1];
            prior[j].cdf(base);
            V products[bins],mass=0;
            for(int i=0;i<bins;i++){
                products[i]=V(base[i+1]-base[i])*(cdf[i+1]-cdf[i]);
                mass+=products[i];
            }
            int bits=std::max(0,64-__builtin_clzll(mass)-28);
            for(int i=0;i<bins;i++)cdf[i+1]=cdf[i]+1+U(products[i]>>bits);
        }
        std::fill_n(alpha,d,0);
        V inv=(V(1)<<50)/cdf[bins];
        for(int i=0;i<bins;i++){
            I p=I((V(cdf[i+1]-cdf[i])*inv+(1U<<29))>>30);
            if(!p)continue;
            auto u=point(j,i);
            for(int b=0;b<d;b++)alpha[b]+=u[b]*p;
        }
    }
    void observe(int j,int x){
        if(!prior.empty())prior[j].observe(x);
        const int n=length(j);
        const int8_t* u=point(j,x);
        I den=576*n;
        for(int i=0;i<n;i++)den+=features[i]*features[i];
        den/=2;
        for(int i=0;i<d;i++){
            I g=I(u[i])*64-round_shift(alpha[i],14);
            I q=I((L(g)*(65536>>(step+cooling))+((g>0)-(g<0))*(den/2))/den);
            I* w=maps[j].data()+i*n;
            if(q)for(int b=0;b<n;b++)w[b]=clip(w[b]+q*features[b]);
            features[n+i]=past[current*pitch+j*d+i]=u[i];
        }
    }
};
} // namespace rvq
