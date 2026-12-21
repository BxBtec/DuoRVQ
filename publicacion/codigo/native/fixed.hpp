#pragma once
// Fixed point primitives shared by compression and decompression.
// All normative math is integer, including softmax and layer normalization.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <utility>
#include <vector>
#ifdef RVQ_SME2
#include <arm_sme.h>
#endif
#if defined(__ARM_NEON) && !defined(RVQ_SCALAR)
#include <arm_neon.h>
#if defined(__ARM_FEATURE_DOTPROD) && !defined(RVQ_WIDEN)
#define RVQ_SDOT
#if defined(RVQ_TILE)
#define RVQ_PACKED
#endif
#endif
#endif

namespace rvq {
using I = int32_t;
using U = uint32_t;
using L = int64_t;
using V = uint64_t;
using B = uint8_t;
using S = uint16_t;
using Vec = std::vector<I>;
constexpr I one = 1<<14;
constexpr I limit = 256*one;
constexpr int bins = 1024;
inline void check(bool ok) {
#ifdef RVQ_WASI
    // The browser host runs a single operation per instance in a worker.
    if(!ok)__builtin_trap();
#else
    if(!ok)throw std::invalid_argument("bad model or input");
#endif
}
inline I clip(L x) { return static_cast<I>(std::max<L>(-limit, std::min<L>(x,limit))); }
inline I round_shift(L x,int bits) {
    // Round to nearest, including the exact tie toward positive infinity.
    L y=x+(L(1)<<(bits-1));
    return I(y>=0 ? y>>bits : -1-((-1-y)>>bits));
}
inline I mul(I x,I y) { return clip(round_shift(L(x)*y,14)); }

class Reader {
    const B* p;
    size_t remaining;
public:
    bool narrow=false;
    Reader(const B* ptr,size_t n):p(ptr),remaining(n){}
    size_t left()const { return remaining; }
    const B* take(size_t n) {
        check(n<=remaining);
        const B* q=p;
        p+=n; remaining-=n;
        return q;
    }
    int byte(){return *take(1);}
    int small(){int x=byte();return x+256*byte();}
    I integer(){
        const B* q=take(4);
        U u=U(q[0])|(U(q[1])<<8)|(U(q[2])<<16)|(U(q[3])<<24);
        return I(u<=0x7fffffffU ? L(u) : L(u)-4294967296LL);
    }
    Vec array(size_t n,I lo=-limit,I hi=limit) {
        check(n<=remaining/4);
        Vec v(n);
        for(I& x:v) { x=integer(); check(x>=lo && x<=hi); }
        return v;
    }
};

inline U root_floor(V a) {
    if(!a) return 0;
    V x=V(1)<<((64-__builtin_clzll(a)+1)/2);
    for(;;) {
        V y=(x+a/x)>>1;
        if(y>=x) return U(x);
        x=y;
    }
}

struct Functions {
    std::array<U,22*1024+1> ex{};
    Functions(){
        // Successive powers of exp(-1/1024) rounded on a Q48 grid.
        V v=V(1)<<48;
        for(auto& e:ex) {
            e=U((v+(V(1)<<17))>>18);
            v=V((__uint128_t(v)*281200232977760ULL+(__uint128_t(1)<<47))>>48);
        }
        ex.back()=0;
    }
    U prob(I gap) const {return ex[std::min<U>((U(gap)+8)>>4,22*1024)];}
    I sigmoid_mul(I x,I gate)const {
        if(gate>=16*one) return x;
        if(gate<=-16*one) return 0;
        L e=prob(std::abs(gate));
        return I(L(x)*(gate>=0 ? (L(1)<<30) : e)/((L(1)<<30)+e));
    }
    I silu(I x) const {return sigmoid_mul(x,x);}
    I gelu(I x) const {
        // Standard tanh approximation, written as a logistic CDF.
        if(x>=6*one) return x;
        if(x<=-6*one) return 0;
        I x3=round_shift(L(x)*x*x,28);
        return sigmoid_mul(x,round_shift(L(26145)*x+L(1169)*x3,14));
    }
};
inline const Functions fn{};

inline void rms(const I* x,I* y,int n) {
    V ss=0;
    for(int i=0;i<n;++i) ss+=V(L(x[i])*x[i]);
    const V den=root_floor(ss/n+2684);
    L gain=(L(one)<<24)/L(den);
    for(int i=0;i<n;++i) y[i]=round_shift(L(x[i])*gain,24);
}

struct Norm {
    Vec w,b;
    explicit Norm(Reader& r):w(r.array(200,-32*one,32*one)),b(r.array(200)){}
    void apply(I* x)const {
        constexpr int n=200;
        L s=0,ss=0;
        for(int i=0;i<n;++i) {s+=x[i]; ss+=L(x[i])*x[i];}
        const L den=root_floor(V(ss*n-s*s+2684LL*n*n));
        for(int i=0;i<n;++i)
            x[i]=clip((L(x[i])*n-s)*w[i]/den+b[i]);
    }
};

inline I dot8(const int8_t* a,const int16_t* b,int n) {
    // n <= 1024, |a| <= 128, |b| <= 16383. Every partial sum fits int32.
#if defined(__ARM_NEON) && !defined(RVQ_SCALAR)
    int32x4_t r0=vdupq_n_s32(0),r1=r0,r2=r0,r3=r0;
    int j=0;
    for(;j+16<=n;j+=16) {
        int8x16_t m=vld1q_s8(a+j);
        int16x8_t w0=vmovl_s8(vget_low_s8(m)),w1=vmovl_high_s8(m);
        int16x8_t v0=vld1q_s16(b+j),v1=vld1q_s16(b+j+8);
        r0=vmlal_s16(r0,vget_low_s16(w0),vget_low_s16(v0));
        r1=vmlal_high_s16(r1,w0,v0);
        r2=vmlal_s16(r2,vget_low_s16(w1),vget_low_s16(v1));
        r3=vmlal_high_s16(r3,w1,v1);
    }
    I result=vaddvq_s32(vaddq_s32(vaddq_s32(r0,r1),vaddq_s32(r2,r3)));
    for(;j<n;++j) result+=I(a[j])*b[j];
#else
    I result=0;
    for(int j=0;j<n;++j) result+=I(a[j])*b[j];
#endif
    return result;
}

#ifdef RVQ_SME2
// Optional 512-bit streaming implementation for Apple M4 and M5. Accumulate
// the two signed parts in distinct ZA slices and rescale outside streaming
// mode. Compile this implementation separately with -mcpu=apple-m4.
__arm_locally_streaming __arm_new("za")
inline bool wide_product(const int8_t* q,const int8_t* hi,const int8_t* lo,
                         I* out,I* low,int stride,int rows,bool narrow){
    if(svcntb()!=64)return false;
    const auto all=svptrue_b8();
    const auto p=svptrue_c8();
    const auto d=svptrue_c32();
    for(int i=0;i<rows;i+=64){
        svzero_za();
        for(int j=0;j<stride;j+=16){
            auto a=svld1rq_s8(all,hi+j);
            auto b=svld1rq_s8(all,(narrow?hi:lo)+j);
            auto w0=svld1_s8_x4(p,q);
            auto w1=svld1_s8_x4(p,q+256);
            auto w2=svld1_s8_x4(p,q+512);
            auto w3=svld1_s8_x4(p,q+768);
            svdot_lane_za32_s8_vg1x4(0,w0,a,0);
            svdot_lane_za32_s8_vg1x4(1,w0,b,0);
            svdot_lane_za32_s8_vg1x4(0,w1,a,1);
            svdot_lane_za32_s8_vg1x4(1,w1,b,1);
            svdot_lane_za32_s8_vg1x4(0,w2,a,2);
            svdot_lane_za32_s8_vg1x4(1,w2,b,2);
            svdot_lane_za32_s8_vg1x4(0,w3,a,3);
            svdot_lane_za32_s8_vg1x4(1,w3,b,3);
            q+=1024;
        }
        svst1_s32_x4(d,out+i,svread_za32_s32_vg1x4(0));
        svst1_s32_x4(d,low+i,svread_za32_s32_vg1x4(1));
    }
    return true;
}
#endif
struct Matrix {
    int cols,rows;
    bool narrow;
    Vec scale,bias;
    std::vector<int8_t> q;
#ifdef RVQ_PACKED
    static constexpr int tile=RVQ_TILE;
#ifdef RVQ_SME2
    static_assert(tile==64);
#else
    static_assert(tile==4 || tile==8 || tile==16);
#endif
    // Within each group of four rows and four columns, a lane of a dot
    // product is the complete accumulator of one output. The conversion
    // happens at model load time and never changes the file format.
    void init_packed(Reader& r) {
        const int stride=(cols+15)&~15;
        const int padded=(rows+tile-1)&~(tile-1);
        const B* base=r.take(size_t(rows)*cols);
        q.resize(size_t(padded)*stride);
        for(int i=0;i<rows;i+=tile)
            for(int j=0;j<cols;j+=4)
                for(int a=0;a<tile && i+a<rows;++a)
                    std::memcpy(q.data()+i*stride+j*tile+4*a,base+(i+a)*cols+j,
                                size_t(std::min(4,cols-j)));
    }
    template<int lane,bool single>
    static inline void group(const int8_t* p,int32x4_t* u,int32x4_t* v,int8x16_t a,int8x16_t b) {
        for(int s=0;s<tile/4;++s) {
            int8x16_t m=vld1q_s8(p+4*tile*lane+16*s);
            u[s]=vdotq_laneq_s32(u[s],m,a,lane);
            if constexpr(!single)v[s]=vdotq_laneq_s32(v[s],m,b,lane);
        }
    }
    template<bool single>
    void product(int stride,int shift,const int8_t* hi,const int8_t* lo,I* y,bool add)const {
        int64x2_t shiftv=vdupq_n_s64(shift-28);
#ifdef RVQ_SME2
        alignas(64) I tall[2048],low[2048];
        check(rows<=2048 && wide_product(q.data(),hi,lo,tall,low,stride,rows,single));
#endif
        for(int i=0;i<rows;i+=tile) {
#ifndef RVQ_SME2
            int32x4_t u[tile/4]={},v[tile/4]={};
            const int8_t* p=q.data()+i*stride;
            for(int j=0;j<stride;j+=16) {
                auto a=vld1q_s8(hi+j);
                auto b=single?vdupq_n_s8(0):vld1q_s8(lo+j);
                group<0,single>(p,u,v,a,b);
                group<1,single>(p,u,v,a,b);
                group<2,single>(p,u,v,a,b);
                group<3,single>(p,u,v,a,b);
                p+=16*tile;
            }
#endif
            for(int s=0;s<tile/4 && i+s*4<rows;++s) {
                int at=i+s*4;
#ifdef RVQ_SME2
                auto first=vld1q_s32(tall+at);
                auto acc=single?first:vaddq_s32(vshlq_n_s32(first,7),vld1q_s32(low+at));
#else
                auto acc=single?u[s]:vaddq_s32(vshlq_n_s32(u[s],7),v[s]);
#endif
                if(at+4<=rows) {
                    auto sc=vld1q_s32(scale.data()+at);
                    auto t0=vmull_s32(vget_low_s32(acc),vget_low_s32(sc));
                    auto t1=vmull_high_s32(acc,sc);
                    // Round exactly as floor((x + 2^(s-1))/2^s), saturating
                    // only outside the interval reachable after clipping.
                    auto z=vcombine_s32(vqmovn_s64(vrshlq_s64(t0,shiftv)),
                                        vqmovn_s64(vrshlq_s64(t1,shiftv)));
                    auto extra=vld1q_s32(bias.data()+at);
                    if(add)extra=vaddq_s32(extra,vld1q_s32(y+at));
                    z=vqaddq_s32(z,extra);
                    vst1q_s32(y+at,vminq_s32(vdupq_n_s32(limit),vmaxq_s32(vdupq_n_s32(-limit),z)));
                } else {
                    I tmp[4];vst1q_s32(tmp,acc);
                    L step=L(1)<<(28-shift);
                    for(int u=at;u<rows;++u) {
                        L r=L(tmp[u-at])*scale[u]+step/2;
                        L z=r>=0?r/step:-1-((-1-r)/step);
                        y[u]=clip(z+bias[u]+(add?y[u]:0));
                    }
                }
            }
        }
    }
#endif
    Matrix(Reader& r,int in,int out):cols(in),rows(out),narrow(r.narrow),scale(r.array(out,1,1<<27)),bias(r.array(out)){
        check(in<=1024 && in>0);
#ifdef RVQ_PACKED
        init_packed(r);
#elif defined(RVQ_SDOT)
        const int stride=(cols+15)&~15;
        q.resize(size_t(stride)*rows);
        for(int i=0;i<rows;++i) std::memcpy(q.data()+i*stride,r.take(cols),cols);
#else
        q.resize(size_t(cols)*rows);
        std::memcpy(q.data(),r.take(q.size()),q.size());
#endif
    }
    void apply(const I* x,I* y,bool add=false)const {
        I peak=1;
        for(int i=0;i<cols;++i) peak=std::max(peak,std::abs(x[i]));
        int shift=std::max(0,32-__builtin_clz(U(peak))-(narrow?7:14));
        auto scaled=[&](I v)->I {
            if(narrow && shift)return std::clamp<I>(round_shift(v,shift),-127,127);
            return v<0?-((-v)>>shift):v>>shift;
        };
#ifdef RVQ_SDOT
        // Split an exact signed 14-bit activation into 128*hi + lo with
        // -128 <= hi <= 127 and 0 <= lo <= 127. SDOT can use both parts.
        // No loss of precision relative to the widening or scalar kernels.
        const int stride=(cols+15)&~15;
        alignas(64) int8_t lo[1024],hi[1024];
#ifdef RVQ_PACKED
        if(narrow){
            int j=0;
            auto sh=vdupq_n_s32(-shift);
            for(;j+16<=cols;j+=16){
                auto a=vrshlq_s32(vld1q_s32(x+j),sh);
                auto b=vrshlq_s32(vld1q_s32(x+j+4),sh);
                auto c=vrshlq_s32(vld1q_s32(x+j+8),sh);
                auto d=vrshlq_s32(vld1q_s32(x+j+12),sh);
                auto ab=vcombine_s16(vmovn_s32(a),vmovn_s32(b));
                auto cd=vcombine_s16(vmovn_s32(c),vmovn_s32(d));
                auto q8=vcombine_s8(vqmovn_s16(ab),vqmovn_s16(cd));
                vst1q_s8(hi+j,vmaxq_s8(q8,vdupq_n_s8(-127)));
            }
            for(;j<cols;++j)hi[j]=int8_t(scaled(x[j]));
            for(;j<stride;++j)hi[j]=0;
            return product<true>(stride,shift,hi,nullptr,y,add);
        }
#endif
        for(int j=0;j<cols;++j) {
            I a=scaled(x[j]);
            lo[j]=int8_t(U(a)&127U);
            hi[j]=int8_t((a-I(lo[j]))/128);
        }
        for(int j=cols;j<stride;++j) lo[j]=hi[j]=0;
#ifdef RVQ_PACKED
        return product<false>(stride,shift,hi,lo,y,add);
#endif
#else
        alignas(64) int16_t v[1024];
        // Truncate in magnitude. Shifting a negative integer directly can
        // depend on the implementation and reach -16384 on row boundaries.
        for(int i=0;i<cols;++i)
            v[i]=int16_t(scaled(x[i]));
#endif
        for(int i=0;i<rows;++i) {
#ifdef RVQ_SDOT
            const int8_t* w=q.data()+i*stride;
            int32x4_t a=vdupq_n_s32(0),b=a;
            for(int j=0;j<stride;j+=16) {
                int8x16_t m=vld1q_s8(w+j);
                a=vdotq_s32(a,m,vld1q_s8(hi+j));
                b=vdotq_s32(b,m,vld1q_s8(lo+j));
            }
            I acc=vaddvq_s32(vaddq_s32(vshlq_n_s32(a,7),b));
#else
            I acc=dot8(q.data()+size_t(i)*cols,v,cols);
#endif
            L tmp=L(acc)*scale[i];
            L step=L(1)<<(28-shift);
            L u=(tmp+step/2);
            L z=u>=0 ? (u>>(28-shift)) : -1-((-1-u)>>(28-shift));
            y[i]=clip(z+bias[i]+(add ? y[i] : 0));
        }
    }
};

struct Embeddings {
    int dim;
    Vec v;
    Embeddings(Reader& r,int rows,int d):dim(d) {
        auto scale=r.array(rows,1,1<<23);
        auto q=reinterpret_cast<const int8_t*>(r.take(size_t(rows)*d));
        v.resize(size_t(rows)*d);
        for(int i=0;i<rows;++i) for(int j=0;j<d;++j) {
            size_t p=size_t(i)*d+j;
            v[p]=round_shift(L(scale[i])*q[p],10);
        }
    }
    void add(I* dst,int row)const {
        const I* src=v.data()+size_t(row)*dim;
        for(int i=0;i<dim;++i) dst[i]+=src[i];
    }
};
} // namespace rvq
