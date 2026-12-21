#pragma once
#include "style.hpp"
#include "fixed.hpp"
#include "histogram.hpp"
#include "coder.hpp"
#include "online.hpp"
#include "tilt.hpp"
#include <memory>

namespace rvq {
constexpr int width=200;
constexpr int segment=150;
constexpr int heads=8;
constexpr int sub=width/heads;

#if defined(RVQ_FAST_ATTN) && defined(__ARM_NEON) && !defined(RVQ_SCALAR)
// Keep the entire key and value history of one head contiguous. Both
// dot products and weighted sums still use signed 64-bit accumulators.
// |32*q*k| <= 2^49. Sum of 601 value terms < 2^62.
static inline L dot32(const I* q,const I* k) {
    int64x2_t a[4]{};
    #pragma clang loop unroll(full)
    for(int j=0;j<8;j++){
        auto u=vld1q_s32(q+4*j),v=vld1q_s32(k+4*j);
        a[2*(j&1)]=vmlal_s32(a[2*(j&1)],vget_low_s32(u),vget_low_s32(v));
        a[2*(j&1)+1]=vmlal_high_s32(a[2*(j&1)+1],u,v);
    }
    return vaddvq_s64(vaddq_s64(vaddq_s64(a[0],a[1]),vaddq_s64(a[2],a[3])));
}
template<int stride,int divisor,bool causal>
inline void head32(int slot,int n,const I* tmp,I* dst,I* scores,I* key,I* val,int d,int context,I decay) {
    constexpr int dim=32;
    I q[dim]={};
    const I* query=tmp;
    if constexpr(stride<dim) {
        std::copy_n(tmp,stride,q);
        query=q;
    }
    std::copy_n(tmp+d,stride,key+slot*dim);
    std::copy_n(tmp+2*d,stride,val+slot*dim);
    I peak=-limit;
    for(int i=0;i<n;i++){
        int age=slot-i;
        if(age<0)age+=context;
        L a=dot32(query,key+i*dim);
        scores[i]=clip(a/divisor-(causal?L(age)*decay:0));
        peak=std::max(peak,scores[i]);
    }
    int64x2_t sum[16]{};
    L denom=0;
    for(int i=0;i<n;i++){
        I a=I(fn.prob(peak-scores[i]));
        if(!a)continue;
        denom+=a;
        #pragma clang loop unroll(full)
        for(int j=0;j<8;j++){
            auto u=vld1q_s32(val+i*dim+4*j);
            sum[2*j]=vmlal_n_s32(sum[2*j],vget_low_s32(u),a);
            sum[2*j+1]=vmlal_high_n_s32(sum[2*j+1],u,a);
        }
    }
    for(int j=0;j<stride/2;j++){
        dst[2*j]=I(vgetq_lane_s64(sum[j],0)/denom);
        dst[2*j+1]=I(vgetq_lane_s64(sum[j],1)/denom);
    }
    if constexpr(stride%2) dst[stride-1]=I(vgetq_lane_s64(sum[stride/2],0)/denom);
}
#endif

class Attention {
    Matrix qkv,proj;
    Norm norm1;
    Matrix ff1,ff2;
    Norm norm2;
    // Cache keys and values once. Meta's encoder starts with a zero state in
    // every layer, which contributes the corresponding projection biases.
    Vec key,value;
    [[maybe_unused]] int length_;
public:
    Attention(Reader& r,int length):qkv(r,width,3*width),proj(r,width,width),norm1(r),
        ff1(r,width,4*width),ff2(r,4*width,width),norm2(r),
#if defined(RVQ_FAST_ATTN) && defined(__ARM_NEON) && !defined(RVQ_SCALAR)
        key((length+1)*heads*32),value((length+1)*heads*32),length_(length+1) {
        static_assert(sub==25);
        for(int h=0;h<heads;h++) {
            std::copy_n(qkv.bias.data()+width+h*sub,sub,key.data()+h*length_*32);
            std::copy_n(qkv.bias.data()+2*width+h*sub,sub,value.data()+h*length_*32);
        }
#else
        key((length+1)*width),value((length+1)*width),length_(length+1) {
        std::copy_n(qkv.bias.data()+width,width,key.data());
        std::copy_n(qkv.bias.data()+2*width,width,value.data());
#endif
    }
    void update(I* x,int t) {
        I q[width*3],att[width],a[4*width];
        qkv.apply(x,q);
#if defined(RVQ_FAST_ATTN) && defined(__ARM_NEON) && !defined(RVQ_SCALAR)
        std::array<I,segment*4+1> scores;
        for(int h=0;h<heads;++h)
            head32<sub,5*one,false>(t+1,t+2,q+h*sub,att+h*sub,scores.data(),
                key.data()+h*length_*32,value.data()+h*length_*32,width,length_,0);
#else
        int ix=(t+1)*width;
        std::copy_n(q+width,width,key.data()+ix);
        std::copy_n(q+2*width,width,value.data()+ix);
        for(int h=0;h<width;h+=sub) {
            std::array<I,segment*4+1> scores;
            I maximum=-limit;
            for(int j=0;j<t+2;++j) {
                L s=0;
                const auto* k=key.data()+j*width+h;
                for(int i=0;i<sub;++i) s+=L(q[h+i])*k[i];
                scores[j]=clip(s/(5*one));
                maximum=std::max(maximum,scores[j]);
            }
            L z=0,ctx[sub]={};
            for(int j=0;j<t+2;++j) {
                L mass=fn.prob(maximum-scores[j]);
                z+=mass;
                const auto* v=value.data()+j*width+h;
                for(int i=0;i<sub;++i) ctx[i]+=mass*v[i];
            }
            for(int i=0;i<sub;++i) att[h+i]=I(ctx[i]/z);
        }
#endif
        proj.apply(att,x,true);
        norm1.apply(x);
        ff1.apply(x,a);
        for(I& u:a) u=fn.gelu(u);
        ff2.apply(a,x,true);
        norm2.apply(x);
    }
};

class Prior {
    Embeddings tokens;
    Norm norm;
    Vec pos;
    std::vector<Attention> layers;
    std::vector<Matrix> heads_;
public:
    Prior(Reader& r,int length):tokens(r,4*1025,width),norm(r),pos(r.array(length*width)){
        layers.reserve(5);
        for(int i=0;i<5;++i) layers.emplace_back(r,length);
        for(int i=0;i<4;++i) heads_.emplace_back(r,width,bins);
    }
    void frame(int t,const S* prev,I* x) {
        std::fill_n(x,width,0);
        for(int k=0;k<4;++k)
            tokens.add(x,k*1025+(t ? prev[k]+1 : 0));
        norm.apply(x);
        for(int j=0;j<width;++j) x[j]=clip(x[j]+pos[t*width+j]);
        for(auto& layer:layers) layer.update(x,t);
    }
    void logits(int k,const I* x,I* y) const { heads_[k].apply(x,y); }
    const I* alphabet(int j)const {return tokens.v.data()+(j*1025+1)*width;}
};

// Reuse the LM's input embeddings, with no extra weight tensor. Its four
// output tables describe independent random vectors under the temporal
// prior. Center each realized vector with respect to that *original*
// distribution. For book j, tilt toward vectors opposite the sum of the
// preceding innovations. This is a first-order causal approximation to
// adding a pairwise inner product potential to the product distribution.
struct Innovation {
    int rule=0,dim=width;
    Vec projected;
    std::vector<Matrix> gate;
    I acc[width]{},mean[width]{};
    const I* lookup(const Prior& p,int j)const{
        return rule==8?projected.data()+j*bins*dim:p.alphabet(j);
    }
    void install(Reader& r,const Prior& prior,int d,bool gated){
        rule=8;
        dim=d;
        projected.resize(4*bins*dim);
        for(int j=0;j<4;++j) {
            Matrix a(r,width,dim);
            const I* raw=prior.alphabet(j);
            for(int i=0;i<bins;++i)a.apply(raw+i*width,projected.data()+(j*bins+i)*dim);
        }
        if(gated)for(int j=1;j<4;++j)gate.emplace_back(r,width,dim);
    }
    void adjust(const Prior& prior,int j,const I* state,I* values) {
        if(!j)std::fill_n(acc,dim,0);
        const I* table=lookup(prior,j);
        if(j<3) {
            U cdf[bins+1];
            probabilities(values,cdf);
            L z[width]{};
            for(int i=0;i<bins;++i) {
                L w=cdf[i+1]-cdf[i];
                const I* row=table+i*dim;
                for(int k=0;k<dim;++k)z[k]+=w*row[k];
            }
            for(int k=0;k<dim;++k)mean[k]=I(z[k]/cdf[bins]);
        }
        if(j==0)return;
        // The first rule is the simple heuristic 2/width. The remaining
        // rules include a positive-sign negative control for development.
        constexpr int divisors[]={1,width/2,128,112,80,64,160,-width/2,1};
        L denominator=L(divisors[rule])*one;
        I scaled[width];
        const I* signal=acc;
        if(!gate.empty()){
            gate[j-1].apply(state,scaled);
            for(int k=0;k<dim;++k)scaled[k]=fn.sigmoid_mul(2*acc[k],scaled[k]);
            signal=scaled;
        }
        for(int i=0;i<bins;++i) {
            const I* row=table+i*dim;
            // Absolute bound 200 * 12 * (256*2^14)^2 < 2^56.
            L v=0;
            for(int k=0;k<dim;++k)v+=L(signal[k])*row[k];
            values[i]=clip(values[i]-v/denominator);
        }
    }
    void update(const Prior& prior,int j,int x){
        if(j>=3)return;
        const I* row=lookup(prior,j)+x*dim;
        for(int k=0;k<dim;++k)acc[k]+=row[k]-mean[k];
    }
};

struct Temporal {
    int lag;
    Matrix expand,reduce;
    Vec past;
    Temporal(Reader& r,int d,int delay):lag(delay),expand(r,d*2,d*2),reduce(r,d*2,d),past(d*lag){}
    void forward(int t,int d,I* x) {
        I z[1024],a[1024];
        rms(x,z,d);
        I* saved=past.data()+(t%lag)*d;
        if(t<lag) std::fill_n(z+d,d,0);
        else std::copy_n(saved,d,z+d);
        std::copy_n(z,d,saved);
        expand.apply(z,a);
        for(int i=0;i<2*d;++i) a[i]=fn.silu(a[i]);
        reduce.apply(a,x,true);
    }
};

struct LocalAttention {
    static constexpr int dim=32;
    int d,context;
    Matrix qkv,proj,up,down;
    Vec keys,values,slope;
    LocalAttention(Reader& r,int width_,int length,const B* powers):
        d(width_),context(length),qkv(r,d,3*d),proj(r,d,d),up(r,d,3*d),down(r,3*d,d),
        keys(d*context),values(d*context),slope(d/dim) {
        for(int h=0;h<d/dim;++h) {
            check(powers[h]<=14);
            slope[h]=one>>powers[h];
        }
    }

    void forward(int t,I* x) {
        I tmp[1024],z[320],att[320],scores[512];
        rms(x,z,d);
        qkv.apply(z,tmp);
        int slot=t%context;
#if defined(RVQ_FAST_ATTN) && defined(__ARM_NEON) && !defined(RVQ_SCALAR)
        int n=std::min(t+1,context);
        for(int h=0;h<d;h+=dim)
            head32<dim,92682,true>(slot,n,tmp+h,att+h,scores,keys.data()+h*context,
                                   values.data()+h*context,d,context,slope[h/dim]);
#else
        std::copy_n(tmp+d,d,keys.data()+slot*d);
        std::copy_n(tmp+2*d,d,values.data()+slot*d);
        int n=std::min(t+1,context);
        for(int h=0;h<d;h+=dim) {
            I mx=-limit;
            for(int age=0;age<n;++age) {
                int pos=slot-age;
                if(pos<0) pos+=context;
                const I* k=keys.data()+pos*d+h;
                L a=0;
                for(int j=0;j<dim;++j) a+=L(tmp[h+j])*k[j];
                // round(2^14 * sqrt(32)) = 92682
                scores[age]=clip(a/92682-L(age)*slope[h/dim]);
                mx=std::max(mx,scores[age]);
            }
            L total=0,v[dim]={};
            for(int age=0;age<n;++age) {
                int pos=slot-age;
                if(pos<0) pos+=context;
                const I* val=values.data()+pos*d+h;
                L a=fn.prob(mx-scores[age]);
                total+=a;
                for(int j=0;j<dim;++j) v[j]+=a*val[j];
            }
            for(int j=0;j<dim;++j) att[h+j]=I(v[j]/total);
        }
#endif
        proj.apply(att,x,true);
        rms(x,z,d);
        up.apply(z,tmp);
        for(int i=0;i<3*d;++i) tmp[i]=fn.silu(tmp[i]);
        down.apply(tmp,x,true);
    }
};

struct Depth {
    Matrix head;
    std::unique_ptr<Matrix> prefix,past;
    std::vector<Matrix> up,down;
    std::unique_ptr<Matrix> out;
    Depth(Reader& r,int dim,int d,bool cross,int depth,bool lagged):head(r,dim,d) {
        if(cross) prefix=std::make_unique<Matrix>(r,d,d);
        if(lagged) past=std::make_unique<Matrix>(r,d,d);
        for(int i=0;i<depth;++i) {
            up.emplace_back(r,d,d*2);
            down.emplace_back(r,d*2,d);
        }
        out=std::make_unique<Matrix>(r,d,bins);
    }
    void forward(int d,const I* x,const I* sum,const I* prev,I* logits,bool add)const {
        I z[512],tmp[1024],a[512];
        head.apply(x,z);
        if(past) past->apply(prev,z,true);
        if(prefix) prefix->apply(sum,z,true);
        for(size_t i=0;i<up.size();++i) {
            rms(z,a,d);
            up[i].apply(a,tmp);
            for(int j=0;j<2*d;++j) tmp[j]=fn.silu(tmp[j]);
            down[i].apply(tmp,z,true);
        }
        rms(z,a,d);
        out->apply(a,logits,add);
    }
};

class Predictor {
    // A single transmitted index can be predicted by two independently
    // trained experts. Only the final integer distribution is coded.
    std::unique_ptr<Predictor> left,right;
    int pool=0;
    struct PoolState {
        I beta=32768;
        L curvature=0;
    };
    std::array<PoolState,16> pooling{};
    I gap[bins]{},mean_gap=0;
    std::unique_ptr<Online> online;
    std::unique_ptr<Tilt> tilt;
    std::vector<Loading> basis;
    int kind,d,k,period=segment;
    // WF1. The same active projection is present in both kinds.
    // 1 reads the partial sum at this frame. 2 reads it one frame late.
    int route=0;
    bool first=false;
    Vec bank;
    bool cross,center,lagged;
    std::unique_ptr<Prior> lm;
    Innovation innovation;
    std::unique_ptr<Embeddings> book;
    std::vector<Temporal> layers;
    std::vector<LocalAttention> local;
    std::vector<Depth> levels;
    std::vector<Histogram> histograms;
    Vec start;
    I hidden[512]{},sum[512]{},old[512]{},expected[512]{};
    void expectation(int j,const I* logits) {
        I mx=*std::max_element(logits,logits+bins);
        L s=0,z[512]{};
        const I* base=book->v.data()+j*bins*d;
        for(int i=0;i<bins;++i) {
            L w=fn.prob(mx-logits[i]);
            s+=w;
            for(int r=0;r<d;++r) z[r]+=w*base[i*d+r];
        }
        for(int r=0;r<d;++r) expected[r]=I(z[r]/s);
    }
public:
    explicit Predictor(Reader& r) {
        check(!std::memcmp(r.take(4),"RVQP",4));
        int version=r.byte();
        check(version==1 || version==2);
        r.narrow=version==2;
        kind=r.byte();
        k=r.byte();
        int flags=r.byte();
        if(kind>=20 && kind<=25){
            check(version==1 && flags==1);
            route=(kind<23)?1:2;
            kind=8+(kind-20)%3;
        }
        bool corrected=kind>=16 && kind<=19;
        if(corrected){
            check(!flags && version==1);
            kind=kind==16 ? 2 : kind-9;
        }
        // In a delayed four-book model, bits 1..6 are an external
        // permutation of the rows within each independent restart block.
        // The probability engine sees the transmitted order as usual.
        if(kind==8) {
            check(flags<128);
            flags&=1;
        }
        if(kind==2){
            innovation.rule=flags>>5;
            flags&=31;
        }
        if(kind==2 || kind==3) {
            check(flags<32);
            period=segment*(1+(flags>>3));
            flags &= 7;
        }
        cross=flags&1;
        center=flags&2;
        lagged=flags&4;
        d=r.small();
        int layer_count=r.small(),depth=r.small();
        if(kind==15){
            check(version==1 && k==4 && flags<=1 && !layer_count && !depth && d>=4 && d<=width && d%4==0);
            kind=2;
            lm=std::make_unique<Prior>(r,period);
            innovation.install(r,*lm,d,flags==1);
            check(!r.left());
            return;
        }
        if(kind==14) {
            check(version==1 && (k==4 || k==12 || k==16) && !d && !layer_count && !depth);
            check(flags<=4);
            pool=flags;
            auto expert=[&](){
                I n=r.integer();
                check(n>=14 && n<=32000000);
                const B* p=r.take(n);
                check((p[5]<=3 || (p[5]>=8 && p[5]<=10)) && p[6]==k);
                check(p[5]!=8 || p[7]<=1);
                Reader child(p,n);
                return std::make_unique<Predictor>(child);
            };
            left=expert();
            right=expert();
            check(r.left()==0);
            return;
        }
        if(kind>=11 && kind<=13) {
            check(k==(kind==11?4:kind==12?12:16) && depth==0);
            online=std::make_unique<Online>(r,k,d,layer_count,flags);
            check(!r.left());
            return;
        }
        if(kind==4 || kind==5 || kind==7) {
            check(flags<4 && k==(kind==4?4:kind==5?12:16) && !d && !layer_count && !depth);
            histograms.reserve(k);
            for(int i=0;i<k;++i) histograms.emplace_back(r,flags);
            check(!r.left());
            return;
        }
        bool relative=kind>=8 && kind<=10;
        if(relative) kind=(kind==10 ? 6 : kind-8);
        bool nano=kind==6;
        if(nano) kind=1;
        check(flags<8 && (!center || cross) && (kind==3 || flags<2));
        check(kind<=3 && k==(nano?16:kind==1?12:4));
        check((kind==2 ? d==0 : 0<d && d<=512) && depth<=6 && layer_count<=16);
        check(kind<2 || layer_count==0);
        if(route)bank.resize(k*d);
        const auto* lags=r.take(layer_count);
        if(kind>=2) lm=std::make_unique<Prior>(r,period);
        if(kind!=2) {
            bool corr=kind==3;
            int nk=corr && !lagged?3:k;
            if(!corr || cross || lagged) book=std::make_unique<Embeddings>(r,nk*bins,d);
            if(!corr) {
                start=r.array(d);
                for(int j=0;j<layer_count;++j) {
                    check(lags[j]>0);
                    layers.emplace_back(r,d,lags[j]);
                }
                if(relative) {
                    int blocks=r.byte(),context=r.small();
                    check(blocks>0 && blocks<=16 && d<=320 && d%32==0 && context>0 && context<=512);
                    const B* slopes=r.take(d/32);
                    local.reserve(blocks);
                    for(int i=0;i<blocks;++i) local.emplace_back(r,d,context,slopes);
                }
            }
            for(int j=0;j<nk;++j) levels.emplace_back(r,lm?width:d,d,cross,depth,lagged);
        }
        if(corrected){
            tilt=std::make_unique<Tilt>(k,lm?width:d);
            for(int j=0;j<k;++j)
                tilt->install(j,lm?lm->alphabet(j):book->v.data()+j*bins*d);
        }
        if(r.left()){
            check(!std::memcmp(r.take(4),"PCA1",4));
            basis.resize(k*bins);
            for(auto& row:basis){
                std::memcpy(row.data(),r.take(16),16);
                for(auto v:row)check(v>=-96 && v<=96);
            }
        }
        check(!r.left());
    }
    const Loading* loadings()const {return basis.empty()?nullptr:basis.data();}
    int count() const {return k;}
    void frame(int t,const S* prev) {
        if(tilt && !t)tilt->reset();
        if(left){
            left->frame(t,prev);
            right->frame(t,prev);
            if(!t) for(auto& h:pooling)h=PoolState{};
            return;
        }
        if(online)return online->frame(t);
        if(kind>=4) {
            if(!t) for(auto& h:histograms) h.reset();
            return;
        }
        if(lagged) {
            std::fill_n(old,d,0);
            if(t) for(int j=0;j<k;++j) book->add(old,j*bins+prev[j]);
        }
        if(lm) lm->frame(t%period,prev,hidden);
        else {
            I x[512];
            if(t==0) std::copy_n(start.data(),d,x);
            else std::copy_n(sum,d,x);
            for(auto& layer:layers) layer.forward(t,d,x);
            for(auto& layer:local) layer.forward(t,x);
            rms(x,hidden,d);
        }
        if(route){
            first=t==0;
            if(first){
                std::fill(bank.begin(),bank.end(),0);
                std::fill_n(old,d,0);
            } else {
                std::copy_n(sum,d,old);
            }
        }
        std::fill_n(sum,d,0);
    }
    void scores(int j,I* logits) {
        if(lm) lm->logits(j,hidden,logits);
        if(innovation.rule)innovation.adjust(*lm,j,hidden,logits);
        if(center && j<3) expectation(j,logits);
        if(kind<2) {
            const I* input=sum;
            if(route && (!j || first))input=old;
            else if(route==2)input=bank.data()+j*d;
            levels[j].forward(d,hidden,input,old,logits,false);
        }
        if(kind==3 && (lagged || j>0)) levels[lagged?j:j-1].forward(d,hidden,sum,old,logits,true);
    }
    void predict(int j,U* cdf) {
        alignas(64) I logits[bins];
        if(left){
            // q_i proportional to p_i^(1-beta) r_i^beta. On observing
            // x, the log-likelihood derivative is gap[x]-mean_gap and
            // the negative second derivative is the variance of gap.
            // beta is Q16. Curvature is Q14, gaps in the moments are Q7.
            auto& state=pooling[j];
            I other[bins];
            left->scores(j,logits);
            right->scores(j,other);
            for(int i=0;i<bins;++i){
                I delta=other[i]-logits[i];
                logits[i]+=round_shift(L(state.beta)*delta,16);
                gap[i]=round_shift(delta,7);
            }
            probabilities(logits,cdf);
            if(!pool)return;
            L a=0,b=0;
            for(int i=0;i<bins;++i){
                L w=cdf[i+1]-cdf[i];
                a+=w*gap[i];
                b+=w*gap[i]*gap[i];
            }
            L n=cdf[bins];
            mean_gap=I(a*128/n);
            L var=std::max<L>(0,b/n-L(mean_gap)*mean_gap/one);
            int span=pool==1 ? 65536 : pool==2 ? 1024 : 128;
            state.curvature+=var-state.curvature/span;
            return;
        }
        if(online)return online->predict(j,cdf);
        if(kind>=4) return histograms[j].cdf(cdf);
        scores(j,logits);
        if(tilt)return tilt->adjust(j,logits,cdf);
        probabilities(logits,cdf);
    }
    void observe(int j,int symbol) {
        if(left) {
            if(pool){
                auto& s=pooling[j];
                L prior=(pool==4?4:32)*one;
                L step=(L(gap[symbol])*128-mean_gap)*65536/(s.curvature+prior);
                s.beta=I(std::clamp<L>(s.beta+step,0,65536));
            }
            left->observe(j,symbol);
            right->observe(j,symbol);
            return;
        }
        if(online)return online->observe(j,symbol);
        if(kind>=4) return histograms[j].observe(symbol);
        if(innovation.rule)innovation.update(*lm,j,symbol);
        if(tilt)tilt->observe(j,symbol);
        // Update only after prediction. Both arms maintain the same bank.
        if(route && j)std::copy_n(sum,d,bank.data()+j*d);
        if(book && (kind!=3 || j<3)) book->add(sum,j*bins+symbol);
        if(center && j<3) for(int i=0;i<d;++i) sum[i]-=expected[i];
    }
};
} // namespace rvq
