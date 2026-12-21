// Standalone reader and writer for the three canonical, full-depth profiles.
// Shares only integer prediction and arithmetic primitives with codec.cpp.
// ECDC headers with extra fields/spacing and experimental delay orders must
// use the Python front end. No waveform weights or ML runtime are needed.
#include "predict.hpp"
#include "memory.hpp"
#include "coder.hpp"
#include <string>
#include <cstdio>
#include <cstdlib>

namespace wire {
using namespace rvq;
using Bytes=std::vector<B>;
constexpr U max_rows=1000000;
constexpr U compact=256;
U crc(const B* data,size_t size){
    static const auto table=[](){
        std::array<U,256> t{};
        for(U i=0;i<256;i++){
            U x=i;
            for(int j=0;j<8;j++)x=(x>>1)^((x&1)?0xedb88320U:0U);
            t[i]=x;
        }
        return t;
    }();
    U value=~U(0);
    for(size_t i=0;i<size;i++)value=table[(value^data[i])&255]^(value>>8);
    return ~value;
}
void append(Bytes& b,const B* src,size_t n){b.insert(b.end(),src,src+n);}
void tag(Bytes& b,const char* x){append(b,reinterpret_cast<const B*>(x),4);}
void little(Bytes& b,U v,int n=4){for(int i=0;i<n;i++)b.push_back(B(v>>(8*i)));}
void big(Bytes& b,U v){for(int i=3;i>=0;i--)b.push_back(B(v>>(8*i)));}
U le(const B* x){return U(x[0])|U(x[1])<<8|U(x[2])<<16|U(x[3])<<24;}
U be(const B* x){return U(x[3])|U(x[2])<<8|U(x[1])<<16|U(x[0])<<24;}

struct Spec {
    int k;
    U count,rows;
    std::vector<U> sizes,scales;
    Spec(int levels,U n):k(levels),count(n),rows(0) {
        check(n>0 && (k==4||k==12||k==16));
        if(k==4){
            check(n<=320*max_rows);
            for(U i=0;i<n;i+=47520){
                U r=(std::min(n-i,U(48000))+319)/320;
                sizes.push_back(r);
                rows+=r;
            }
        }else{rows=n;sizes.push_back(n);}
        check(rows<=max_rows);
    }
    void header(Bytes& b) const {
        if(k!=4){
            tag(b,k==12?"SS10":"MS10");little(b,count);little(b,k,2);
        }else{
            std::string s="{\"m\": \"encodec_48khz\", \"al\": "+std::to_string(count)+", \"nc\": 4, \"lm\": false}";
            tag(b,"ECDC");b.push_back(0);big(b,U(s.size()));
            append(b,reinterpret_cast<const B*>(s.data()),s.size());
        }
    }
    U stride(int group)const {
        if(!group)return rows;
        return k==4?150*group:k==12?25*group:(25*group+1)/2;
    }
    static Spec parse(Reader& r,int k){
        const B* x=r.take(9);
        U n;
        if(k==4){
            U length=be(x+5);
            check(length<128 && length>=48);
            std::string s(reinterpret_cast<const char*>(r.take(length)),length);
            auto offset=s.find("\"al\": ");
            check(offset!=std::string::npos);
            V v=0;
            for(auto j=offset+6;j<s.size() && s[j]>='0' && s[j]<='9';j++){
                v=10*v+s[j]-'0';
                check(v<=320*max_rows);
            }
            n=U(v);
        }else{r.take(1);n=le(x+4);}
        Spec sp(k,n);
        Bytes canonical;
        sp.header(canonical);
        check(canonical.size()==(k==4?9+be(x+5):10));
        check(!std::memcmp(x,canonical.data(),canonical.size()));
        return sp;
    }
    void unpack_symbols(Reader& r,S* dst){
        check(r.left()==(k==4?sizes.size()*4:0)+rows*k*10/8);
        for(U n:sizes){
            if(k==4)scales.push_back(be(r.take(4)));
            for(U j=0;j<n*k;j+=4){
                const B* x=r.take(5);
                V v=0;
                for(int t=0;t<5;t++)v=(v<<8)|x[k==4?4-t:t];
                for(int t=0;t<4;t++)*dst++=S((v>>(10*(k==4?t:3-t)))&1023);
            }
        }
    }
    Bytes rebuild(const S* src)const {
        Bytes b;
        header(b);
        size_t i=0;
        for(U n:sizes){
            if(k==4)big(b,scales[i++]);
            for(U j=0;j<n*k;j+=4){
                V v=0;
                for(int t=0;t<4;t++)v|=V(*src++)<<(10*(k==4?t:3-t));
                for(int t=0;t<5;t++)b.push_back(B(v>>(8*(k==4?t:4-t))));
            }
        }
        return b;
    }
    void side(Bytes& b,bool packed) const {
        if(!packed){
            header(b);for(U a:scales)big(b,a);
            return;
        }
        if(k!=4){little(b,rows,3);return;}
        std::vector<V> zig;
        for(size_t j=1;j<scales.size();j++){
            L a=L(scales[j])-scales[j-1];
            zig.push_back(V(a<0?-2*a-1:2*a));
        }
        U best=~U(0),p=0;
        for(U j=0;j<=30;j++){
            U cost=0;
            for(V v:zig)cost+=v>>j>=7?39:U(v>>j)+1+j;
            if(cost<best){best=cost;p=j;}
        }
        if((best+7)/8>=zig.size()*4)p=254;
        b.push_back(B(p));little(b,count);big(b,scales.front());
        V acc=0;U used=0;
        for(size_t j=0;j<zig.size();j++){
            if(p==254){big(b,scales[j+1]);continue;}
            V v=zig[j],q=v>>p;
            if(q>=7){
                acc|=V(scales[j+1])<<(used+7);
                used+=39;
            }else{
                acc|=(1+2*(v&((V(1)<<p)-1)))<<(used+q);
                used+=U(q)+1+p;
            }
            while(used>=8){b.push_back(B(acc));acc>>=8;used-=8;}
        }
        if(used)b.push_back(B(acc));
    }
    static Spec read(Reader& r,int k,bool packed) {
        if(!packed){
            Spec sp=parse(r,k);
            if(k==4)for(size_t j=0;j<sp.sizes.size();j++)sp.scales.push_back(be(r.take(4)));
            return sp;
        }
        if(k!=4){U n=r.small();return Spec(k,n+U(r.byte())*65536);}
        U p=r.byte();
        if(p==255)return read(r,k,false);
        check(p==254 || p<=30);
        Spec sp(k,le(r.take(4)));
        L last=be(r.take(4));
        sp.scales.push_back(U(last));
        V acc=0;
        U used=0;
        auto take=[&](U n){
            while(used<n){acc|=V(r.byte())<<used;used+=8;}
            V v=acc&((V(1)<<n)-1);
            acc>>=n;used-=n;return v;
        };
        for(size_t j=1;j<sp.sizes.size();j++){
            if(p==254)last=be(r.take(4));
            else{
                U q=0;
                while(q<7 && !take(1))q++;
                if(q==7)last=L(take(32));
                else{
                    V v=(V(q)<<p)+take(p);
                    last+=(v&1)?-L(v>>1)-1:L(v>>1);
                    check(last>=0 && last<=0xffffffffLL);
                }
            }
            sp.scales.push_back(U(last));
        }
        check(!acc);
        return sp;
    }
};

class Portable {
    Predictor model;
    int k;
    std::array<B,12> id;
    size_t process(int mode,S* start,int rows,const B* src,B* out,size_t capacity) {
        Memory memory(mode,k,model.loadings());
        Arithmetic ac(src,out,capacity);
        U cdf[bins+1];
        for(int t=0;t<rows;t++){
            S* row=start+t*k;
            model.frame(t,t?row-k:nullptr);
            for(int j=0;j<k;j++){
                model.predict(j,cdf);
                if(mode)memory.adjust(cdf,row,t,j);
                int x=ac.symbol(cdf,src?0:row[j]);
                row[j]=S(x);
                model.observe(j,x);
                if(mode)memory.observe(j,x,t);
            }
        }
        return ac.finish();
    }
public:
    Portable(Reader& r,const B* sha):model(r),k(model.count()){
        std::copy_n(sha,id.size(),id.begin());
    }
    Bytes pack(const B* src,size_t n,int mode,int group){
        check(mode>=0 && mode<65536 && group>=0 && group<65536);
        Reader r(src,n);
        Spec sp=Spec::parse(r,k);
        std::vector<S> codes(sp.rows*k);
        sp.unpack_symbols(r,codes.data());
        Bytes b;
        tag(b,"RVQ1");append(b,id.data(),12);little(b,group,2);little(b,mode,2);
        little(b,crc(src,n));sp.side(b,mode&compact);
        U stride=sp.stride(group);
        Bytes blocks,buf(std::min(stride,sp.rows)*k*4+32);
        for(U i=0;i<sp.rows;i+=stride){
            if(i)little(b,U(blocks.size()));
            size_t bytes=process(mode&~compact,codes.data()+i*k,std::min(stride,sp.rows-i),nullptr,buf.data(),buf.size());
            append(blocks,buf.data(),bytes);
        }
        append(b,blocks.data(),blocks.size());
        little(b,crc(b.data(),b.size()));
        return b;
    }
    Bytes unpack(const B* src,size_t n) {
        check(n>=32 && crc(src,n-4)==le(src+n-4));
        Reader r(src,n-4);
        check(!std::memcmp(r.take(4),"RVQ1",4) && !std::memcmp(r.take(12),id.data(),12));
        int group=r.small(),mode=r.small();
        U raw=le(r.take(4));
        Spec sp=Spec::read(r,k,mode&compact);
        U stride=sp.stride(group);
        U count=(sp.rows+stride-1)/stride;
        check(r.left()>=4*(count-1)+count);
        const B* indexes=r.take(4*(count-1));
        U total=U(r.left()),prev=0;
        std::vector<S> codes(sp.rows*k);
        for(U j=0;j<count;j++){
            U stop=j+1==count?total:le(indexes+4*j);
            U rows=std::min(stride,sp.rows-j*stride);
            check(stop>prev && stop<=total && stop-prev<=rows*k*4+32);
            process(mode&~compact,codes.data()+j*stride*k,rows,r.take(stop-prev),nullptr,stop-prev);
            prev=stop;
        }
        Bytes b=sp.rebuild(codes.data());
        check(!r.left() && crc(b.data(),b.size())==raw);
        return b;
    }
};

Bytes run(const B* weights,size_t n,const B* hash,const B* file,size_t size,int mode,int group){
    check(n>=14 && n<=67108864 && size>0 && size<=134217728 && (weights[5]!=8 || !(weights[7]&126)));
    Reader r(weights,n);
    Portable c(r,hash);
    if(mode<0)return c.unpack(file,size);
    return c.pack(file,size,mode,group);
}
}

#ifdef RVQ_WASI
extern "C" {
using namespace wire;
B* allocate(U n){check(n && n<=67108864);return static_cast<B*>(std::malloc(n));}
void release(B* p){std::free(p);}
static Bytes output;
U convert(const B* model,U bytes,const B* sha,const B* audio,U length,int mode,int group){
    output=run(model,bytes,sha,audio,length,mode,group);
    return U(output.size());
}
const B* result(){return output.data();}
}
#else
#include <fstream>
#ifdef __APPLE__
#include <CommonCrypto/CommonDigest.h>
#else
#include <openssl/sha.h>
#endif
using namespace wire;
static Bytes file(const char* name){
    std::ifstream f(name,std::ios::binary|std::ios::ate);
    const auto size=f.tellg();
    check(f && size>0 && size<=134217728);
    Bytes b(static_cast<size_t>(size));
    f.seekg(0);f.read(reinterpret_cast<char*>(b.data()),size);
    check(bool(f));return b;
}
int main(int argc,char** argv){
    if(argc<5 || argc>7){
        std::fprintf(stderr,"rvq unpack model.rvq archive.rvq1 restored.bin\nrvq pack model.rvq base.bin archive.rvq1 [mode [group]]\n");
        return 2;
    }
    try{
        bool decode=std::string(argv[1])=="unpack";
        check((decode && argc==5)||std::string(argv[1])=="pack");
        Bytes weights=file(argv[2]),data=file(argv[3]);
        B hash[32];
#ifdef __APPLE__
        CC_SHA256(weights.data(),CC_LONG(weights.size()),hash);
#else
        SHA256(weights.data(),weights.size(),hash);
#endif
        auto integer=[](const char* s){
            char* end=nullptr;
            long value=std::strtol(s,&end,10);
            check(end && *s && !*end && value>=0 && value<=65535);
            return int(value);
        };
        int mode=decode?-1:argc>5?integer(argv[5]):256;
        int group=argc>6?integer(argv[6]):0;
        auto out=run(weights.data(),weights.size(),hash,data.data(),data.size(),mode,group);
        std::FILE* f=std::fopen(argv[4],"wbx");
        if(!f){std::perror(argv[4]);return 3;}
        auto n=std::fwrite(out.data(),1,out.size(),f);
        check(std::fclose(f)==0 && n==out.size());
        std::printf("%zu -> %zu bytes\n",data.size(),out.size());
        return 0;
    }catch(const std::exception& e){
        std::fprintf(stderr,"rvq: %s\n",e.what());return 1;
    }
}
#endif
