#include "predict.hpp"
#include "coder.hpp"
#include "memory.hpp"
using namespace rvq;

extern "C" {
void* rvq_new(const B* data,size_t bytes,int levels) {
    try {
        Reader r(data,bytes);
        auto p=std::make_unique<Predictor>(r);
        check(p->count()==levels);
        return p.release();
    } catch(...) { return nullptr; }
}
void rvq_free(void* ctx) {delete static_cast<Predictor*>(ctx);}

// The only non-integer computation is optional, retrospective accounting.
// It does not enter the probability model or the coder.
int rvq_prefix(void* ctx,S* tokens,int n,const B* source,B* dest,int capacity,int mode,double* stats,
               const B* lengths) {
    try {
        check(ctx && tokens && n>0 && n<=1000000 && capacity>0);
        Predictor& model=*static_cast<Predictor*>(ctx);
        int k=model.count();
        // The full-track offset indices in Votes and Repetition assume
        // rectangular streams. Prefix files use only the per-book policies.
        if(lengths) check(!(mode&224));
        Memory memory(mode,k,model.loadings());
        Arithmetic ac(source,dest,size_t(capacity));
        U cdf[bins+1];
        for(int t=0;t<n;++t) {
            S* row=tokens+t*k;
            model.frame(t,t ? row-k : nullptr);
            int kept=lengths ? lengths[t] : k;
            check(kept>=1 && kept<=k);
            if(lengths)std::fill(row+kept,row+k,S(0));
            for(int j=0;j<kept;++j) {
                model.predict(j,cdf);
                if(mode) memory.adjust(cdf,row,t,j);
                int symbol=ac.symbol(cdf,source ? 0 : row[j]);
                if(stats) stats[j]+=std::log2(double(cdf[bins])/(cdf[symbol+1]-cdf[symbol]));
                if(source) row[j]=S(symbol);
                model.observe(j,symbol);
                if(mode) memory.observe(j,symbol,t);
            }
        }
        auto size=ac.finish();
        return source ? 0 : int(size);
    } catch(...) { return -1; }
}
int rvq_block(void* ctx,S* tokens,int n,const B* source,B* dest,int capacity,int mode,double* stats) {
    return rvq_prefix(ctx,tokens,n,source,dest,capacity,mode,stats,nullptr);
}
}

// Measurement accelerator. Every file owns a complete arithmetic state,
// complete bytes and independent causal memory. On read, decode all copies
// of the next symbol and compare them BEFORE advancing the shared model.
// No original tokens are needed on read. Not used for timing.
extern "C" int rvq_many(void* ctx,S* tokens,int n,int count,const int* modes,
                         int* lengths,int stride,B* streams,int reading,double* costs) {
    try {
        check(ctx && tokens && modes && lengths && streams && stride>0);
        check(count>=1 && count<=64 && n>0 && n<=1000000 && (reading==0 || reading==1));
        auto& model=*static_cast<Predictor*>(ctx);
        int k=model.count();
        std::vector<Memory> policies;
        std::vector<Arithmetic> coders;
        policies.reserve(count);
        coders.reserve(count);
        for(int i=0;i<count;++i) {
            policies.emplace_back(modes[i],k,model.loadings());
            auto* p=streams+size_t(stride)*i;
            check(lengths[i]>0 && lengths[i]<=stride);
            coders.emplace_back(reading?p:nullptr,reading?nullptr:p,size_t(lengths[i]));
        }
        U base[bins+1],cdf[bins+1];
        for(int t=0;t<n;++t) {
            S* row=tokens+t*k;
            model.frame(t,t ? row-k : nullptr);
            for(int j=0;j<k;++j) {
                model.predict(j,base);
                int x=reading ? -1 : row[j];
                for(int i=0;i<count;++i) {
                    std::copy_n(base,bins+1,cdf);
                    if(modes[i]) policies[i].adjust(cdf,row,t,j);
                    int symbol=coders[i].symbol(cdf,reading?0:x);
                    if(x<0) x=symbol;
                    else check(x==symbol);
                    if(costs) costs[i*k+j]+=std::log2(double(cdf[bins])/(cdf[x+1]-cdf[x]));
                    if(modes[i]) policies[i].observe(j,x,t);
                }
                if(reading) row[j]=S(x);
                model.observe(j,x);
            }
        }
        for(int i=0;i<count;++i) {
            auto size=coders[i].finish();
            if(!reading) lengths[i]=int(size);
        }
        return 0;
    } catch(...) {return -1;}
}

// Exploratory ideal code lengths, separate from actual files.
extern "C" int rvq_costs(void* ctx,const S* tokens,int n,const int* modes,int count,double* costs) {
    try {
        check(ctx && tokens && modes && costs && count>0 && count<=64 && n>0 && n<=1000000);
        Predictor& model=*static_cast<Predictor*>(ctx);
        int k=model.count();
        std::vector<Memory> policies;
        for(int i=0;i<count;++i) policies.emplace_back(modes[i],k,model.loadings());
        U base[bins+1],cdf[bins+1];
        for(int t=0;t<n;++t) {
            const S* row=tokens+t*k;
            model.frame(t,t ? row-k : nullptr);
            for(int j=0;j<k;++j) {
                int x=row[j];
                check(x<bins);
                model.predict(j,base);
                for(int i=0;i<count;++i) {
                    std::copy_n(base,bins+1,cdf);
                    policies[i].adjust(cdf,row,t,j);
                    costs[i*k+j]+=std::log2(double(cdf[bins])/(cdf[x+1]-cdf[x]));
                    policies[i].observe(j,x,t);
                }
                model.observe(j,x);
            }
        }
        return 0;
    } catch(...) {return -1;}
}

// A complete prefix of integer CDFs for conformance and causality tests.
// Deliberately takes the entire input so that tests can perturb the suffix.
extern "C" int rvq_trace(void* ctx,const S* tokens,int n,int mode,U* output,int through) {
    try {
        check(ctx && tokens && n>0 && n<=1000000 && output && through>0);
        auto& model=*static_cast<Predictor*>(ctx);
        int k=model.count();
        check(through<=n*k);
        Memory memory(mode,k,model.loadings());
        for(int i=0;i<through;++i) {
            int t=i/k,j=i%k;
            auto* row=tokens+t*k;
            if(!j) model.frame(t,t ? row-k : nullptr);
            model.predict(j,output);
            if(mode) memory.adjust(output,row,t,j);
            if(i==through-1) break;
            int x=row[j];
            check(x<bins);
            model.observe(j,x);
            memory.observe(j,x,t);
            output+=bins+1;
        }
        return 0;
    } catch(...) {return -1;}
}
