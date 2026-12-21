#pragma once
#include "fixed.hpp"
#include "adapt.hpp"
#include "style.hpp"
#include <memory>

namespace rvq {
// Compare observed and expected symbol frequencies, conditioned on all the
// information used by the frozen predictor. Both counts are in Q16.
class Balance {
    std::array<U,bins> n{},e{};
public:
    void calibrate(U* cdf,int strength,bool fade) {
        U a=U(1)<<(strength+12); // strength 1 ... 14 -> alpha 1/8 ... 1024
        V inv=(V(1)<<48)/cdf[bins];
        U s=0,old=0;
        for(int i=0;i<bins;++i) {
            U p=cdf[i+1]-old;
            old=cdf[i+1];
            V factor=(V(n[i])+a)*65536/(V(e[i])+a);
            U gain=U(std::clamp<V>(factor,8192,524288));
            // The unadjusted total is below 2^28 + 1024. Avoid a zero
            // frequency even after a negative correction.
            s+=std::max<U>(1,U((V(p)*gain+32768)>>16));
            cdf[i+1]=s;
            U norm=U((V(p)*inv+(V(1)<<31))>>32);
            if(fade) {
                n[i]-=(n[i]+512)>>10;
                e[i]-=(e[i]+512)>>10;
            }
            e[i]+=norm;
        }
        if(s>=(1U<<29)) {
            U old2=0; s=0;
            for(int j=1;j<=bins;++j) {
                U f=cdf[j]-old2;
                old2=cdf[j];
                s+=1+(f>>3);
                cdf[j]=s;
            }
        }
    }
    void observe(int x,int t) {
        n[x]+=65536;
        if((t+1)%16384==0) {
            for(int j=0;j<bins;++j) { n[j]>>=1; e[j]>>=1; }
        }
    }
};

// Six fixed copy mixtures, averaged prequentially with a small amount
// of switching. A rare surprise can make the largest copy weight useful,
// but it has to pay for misses. Prior weights, likelihoods and normalization
// are all reconstructed by the reader. No hypotheses are sent separately.
struct Mixture {
    static constexpr int m=6;
    static constexpr U unit=4096;
    static constexpr U share[m]={0,24,96,384,1536,3840};
    std::array<U,m> mass{500000,30000,8000,3000,1000,500};
    void mix(U* cdf,int index,int x) {
        // On the first call x = -1. After the symbol has been coded,
        // update from the saved, uncombined probability.
        if(x<0) {
            U tot=cdf[bins];
            freq=cdf[index+1]-cdf[index];
            denom=tot;
            V s=0,n=0;
            for(int i=0;i<m;++i) {s+=mass[i]; n+=V(mass[i])*share[i];}
            U w=U((n+s/2)/s);
            if(!w) return;
            for(int i=1;i<=bins;++i)
                cdf[i]=i+U((V(unit-w)*cdf[i]+(i>index ? V(w)*tot : 0))>>12);
        } else {
            // Q22 likelihood divided by the same factor for each hypothesis.
            // On a miss (1-w)*p, so the common p cancels.
            V q=x==index ? std::max<V>(1,(V(freq)<<22)/denom) : (1<<22);
            V s=0,post[m];
            for(int i=0;i<m;++i) {
                V v=q*(unit-share[i])+(x==index ? V(share[i])<<22 : 0);
                post[i]=V(mass[i])*v;
                s+=post[i];
            }
            for(int i=0;i<m;++i)
                mass[i]=2+U((__uint128_t(post[i])*(1048576-2*m)+s/2)/s);
        }
    }
private:
    U freq=1,denom=1;
};

class Repetition {
    const int k,method;
    std::vector<int> lags;
    std::vector<U> score;
    std::vector<Mixture> banks;
    std::array<int,bins> head{};
    std::vector<int> link;
    int delay=0,ctx=0,copy=0,bank=0;
    U seed=40191;
    int grid(int steps) const {
        // EC uses 150 codes per 0.99 s stride. SS uses 25 per second.
        return k==4 ? (1250*steps+16)/33 : k==16 ? (25*steps+4)/8 : (25*steps+2)/4;
    }
    void rhythm(const S* row,int t) {
        delay=ctx=0;
        if(method==1) {
            int choice=int(std::upper_bound(lags.begin(),lags.end(),t)-lags.begin());
            seed=1664525U*seed+1013904223U;
            if(choice) delay=lags[(V(seed)*choice)>>32];
            return;
        }
        U best=0;
        for(size_t i=0;i<lags.size() && lags[i]<t;++i) {
            int r=lags[i];
            const S* a=row-k;
            const S* b=a-k*r;
            U v=score[i];
            v-=(v+127)>>7;
            v+=1024*(2*(a[0]==b[0])+(a[1]==b[1]));
            score[i]=v;
            if(v>best) {best=v;delay=r;}
        }
        if(best>=1024*28) ctx=1;
    }
    // Search for an earlier occurrence of the same coarse index, including
    // positions more than four seconds away. Prefer matching recent sequences.
    // At depth zero the key itself must come from the preceding frame.
    void match(const S* row,int t,int j) {
        int anchor=t-(j==0);
        const S* a=row-k*(j==0);
        delay=ctx=0;
        if(anchor<1) return;
        int best=-1,samples=0;
        for(int u=head[a[0]];u>=0 && samples<64;u=link[u]) {
            int lag=anchor-u;
            if(lag<grid(1)) continue;
            ++samples;
            const S* b=row-lag*k;
            int v=0;
            for(int d=0;d<j;++d) v+=(row[d]==b[d])*(d==0 ? 18 : 12);
            for(int d=1;d<=12 && d<=t-lag;++d) {
                int z=-d*k,weight=d<3 ? 4 : d<6 ? 2 : 1;
                v+=weight*(2*(row[z]==b[z])+(row[z+1]==b[z+1]));
            }
            if(v>best) {best=v;delay=lag;}
        }
        if(best>=26) ctx=1;
    }
public:
    Repetition(int m,int levels):k(levels),method(m),banks(k*4) {
        check(1<=method && method<=4);
        if(method==3) for(int r=grid(1);r<=grid(16);++r) lags.push_back(r);
        else for(int i=1;i<=16;++i) lags.push_back(grid(i));
        score.resize(lags.size());
        head.fill(-1);
    }
    void adjust(U* cdf,const S* row,int t,int j) {
        if(method==4) {
            if(!t) delay=0;
            else if(j<=1) match(row,t,j);
        } else if(!j) rhythm(row,t);
        if(!delay) return;
        const S* past=row-delay*k;
        int key=ctx;
        if((j>0 && row[0]==past[0]) || (!j && t>delay && row[-k]==past[-k])) key+=2;
        bank=4*j+key;
        copy=past[j];
        banks[bank].mix(cdf,copy,-1);
    }
    void observe(int j,int x,int t) {
        if(delay) banks[bank].mix(nullptr,copy,x);
        if(method==4 && j==0) {
            link.push_back(head[x]);
            head[x]=t;
        }
    }
};

// Every already decoded symbol is a vote for the time shifts at which that
// symbol has occurred before in the same book. Weight by how surprising the
// match was under the current model. Decay older votes lazily. With a fixed
// common decay, a lag can overtake the incumbent only when receiving a vote
// (modulo integer rounding, for which the tie-breaking is specified below).
class Votes {
    struct Evidence { U score=0; int time=0; };
    int k,radius,active=0,copy=-1,bank=0;
    std::vector<int> last,chain;
    std::vector<Evidence> lag;
    std::vector<Mixture> weights;
    std::array<U,256> fade{};
    std::array<U,bins> surprise{};
    U value(int d,int t)const {
        if(d<=0 || d>=int(lag.size())) return 0;
        int age=t-lag[d].time;
        return age>=256 ? 0 : U((V(lag[d].score)*fade[age])>>20);
    }
public:
    Votes(int levels,int drift):k(levels),radius(drift),last(k*bins,-1),weights(8*k) {
        fade[0]=1<<20;
        for(int i=1;i<256;++i) fade[i]=(fade[i-1]*15)>>4;
        lag.push_back({});
    }
    void adjust(U* cdf,const S* row,int t,int j) {
        if(j==0 && t>0) lag.push_back({});
        int bits=__builtin_clz(cdf[bins]);
        for(int x=0;x<bins;++x) {
            int gap=__builtin_clz(cdf[x+1]-cdf[x])-bits;
            surprise[x]=U(std::clamp(gap,0,16))*256;
        }
        copy=-1;
        U s=value(active,t);
        if(active<=0 || s<1024) return;
        const S* p=row-active*k;
        int depth=0;
        if(j>0) {for(int i=0;i<j;++i) depth+=p[i]==row[i];}
        else if(t>active) depth=(p[-k]==row[-k])+(p[1-k]==row[1-k]);
        int strength=(s>=6000)+(s>=16000)+(s>=42000);
        bank=j*8+strength+4*(depth>0);
        copy=p[j];
        weights[bank].mix(cdf,copy,-1);
    }
    void observe(int j,int x,int t) {
        if(copy>=0) weights[bank].mix(nullptr,copy,x);
        int key=j*bins+x;
        int p=last[key];
        chain.push_back(p);
        last[key]=t;
        if(!surprise[x]) return;
        U current=value(active,t);
        int hit=0;
        while(p>=0 && hit++<96) {
            int d=t-p;
            U base=value(d,t);
            if(radius) {
                // Allow a motif to move by one frame. Cap the borrowed score
                // so a chain of many simultaneous matches cannot grow forever.
                U near=std::max(value(d-1,t),value(d+1,t));
                base=std::max(base,near*3/4);
            }
            U score=base+surprise[x];
            lag[d]={score,t};
            if(score>current) {active=d;current=score;}
            p=chain[p*k+j];
        }
    }
};

// Approximate retrieval in the space of *predictive distributions*.
// Each query consists of 128 pairwise rank comparisons, never the target
// symbol. Eight small circular tables index disjoint bytes of this key.
// The value is inserted after the arithmetic coder consumes the symbol.
class Neighbors {
    struct Key {
        V a=0,b=0;
        int distance(const Key& k)const {
            return __builtin_popcountll(a^k.a)+__builtin_popcountll(b^k.b);
        }
        int index(int i)const {return (i<<8)+int(((i&1?b:a)>>(16*(i/2)))&255);}
    };
    struct Entry {Key sig; int time; int label;};
    struct Bucket {
        int cursor=0;
        std::array<Entry,8> rows;
    };
    struct Book {
        Key previous;
        std::vector<Bucket> table;
        std::array<Mixture,12> weights;
        Book():table(8*256){}
    };
    std::vector<Book> books;
    Key query,now;
    int label=-1,bank=0;
    int method;
    static V features(const U* cdf,int start) {
        V out=0;
        for(int j=0;j<64;++j) {
            int a=((start+j)*73+19)&1023;
            int b=(a+509)&1023;
            if(cdf[a+1]-cdf[a] > cdf[b+1]-cdf[b]) out|=V(1)<<j;
        }
        return out;
    }
public:
    Neighbors(int k,int strategy):books(k),method(strategy) {check(method>=1 && method<=4);}
    void adjust(U* cdf,int t,int j) {
        auto& h=books[j];
        now={features(cdf,0),features(cdf,64)};
        query=now;
        if(method==2 || method==4) {
            // Half of the comparisons describe the preceding prediction.
            constexpr V m=0xaaaaaaaaaaaaaaaaULL;
            query.a=(now.a&m)|(h.previous.a&~m);
            query.b=(now.b&m)|(h.previous.b&~m);
        }
        label=-1;
        int best=129,age=t+1;
        for(int l=0;l<8;++l) {
            const Bucket& u=h.table[query.index(l)];
            for(int i=0;i<std::min(u.cursor,8);++i) {
                const auto& r=u.rows[i];
                if(method>2 && t-r.time<4) continue;
                int diff=r.sig.distance(query);
                if(diff<best || (diff==best && t-r.time<age)) {
                    best=diff;age=t-r.time;label=r.label;
                }
            }
        }
        if(label<0 || best>44) {label=-1;return;}
        bank=(best>0)+(best>6)+(best>14)+(best>22)+(best>32)+6*(age<=3);
        h.weights[bank].mix(cdf,label,-1);
    }
    void observe(int j,int x,int t) {
        auto& h=books[j];
        if(label>=0) h.weights[bank].mix(nullptr,label,x);
        for(int l=0;l<8;++l) {
            Bucket& u=h.table[query.index(l)];
            u.rows[u.cursor++&7]={query,t,x};
        }
        h.previous=now;
    }
};

class Memory {
    int mode;
    std::vector<Balance> counts;
    std::unique_ptr<Repetition> repetition;
    std::unique_ptr<Votes> votes;
    std::unique_ptr<Neighbors> similar;
    std::vector<Adapt> filters;
    std::vector<Style> style;
    bool shared=false;
public:
    Memory(int m,int levels,const Loading* loadings=nullptr):mode(m&255),counts((m&15)?levels:0) {
        check(m>=0 && (m>>12)<=15 && !(m&256) && (m&15)<15);
        if((m>>12)>=10){
            check(loadings!=nullptr);
            int index=(m>>12)-10;
            shared=index<3;
            for(int j=0;j<(shared?1:levels);++j)style.emplace_back(loadings,index%3);
            m=(m&4095)+4096*(levels==4?1:2);
        }
        if(m>>12) {
            filters.reserve(levels);
            for(int j=0;j<levels;++j)filters.emplace_back(m>>12);
        }
        m&=4095;
        check((m>>9)<=4);
        int strategy=mode>>5;
        if(m>>9) similar=std::make_unique<Neighbors>(levels,m>>9);
        if((strategy && strategy<=4) || strategy==7)
            repetition=std::make_unique<Repetition>(strategy==7?4:strategy,levels);
        if(strategy>=5) votes=std::make_unique<Votes>(levels,strategy>=6);
    }
    void adjust(U* cdf,const S* row,int t,int j) {
        if(mode&15) counts[j].calibrate(cdf,mode&15,mode&16);
        if(!filters.empty()) filters[j].adjust(cdf);
        if(!style.empty()) style[shared?0:j].adjust(cdf,j);
        if(similar) similar->adjust(cdf,t,j);
        if(repetition) repetition->adjust(cdf,row,t,j);
        if(votes) votes->adjust(cdf,row,t,j);
    }
    void observe(int j,int x,int t) {
        if(mode&15) counts[j].observe(x,t);
        if(!filters.empty()) filters[j].observe(x);
        if(!style.empty()) style[shared?0:j].observe(j,x);
        if(similar) similar->observe(j,x,t);
        if(repetition) repetition->observe(j,x,t);
        if(votes) votes->observe(j,x,t);
    }
};
} // namespace rvq
