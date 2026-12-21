"""Small independent WF1 decoder, implemented with Python integers and NumPy.

Only canonical complete profiles, mode 256 and group 0. There is no dependency
on the C++ sources, codec toolkits, recode, streams, MLX, PyTorch or test input.
This deliberately slow reference is intended for conformance on short files.
"""
import argparse,bisect,hashlib,math,struct,zlib
from collections import deque
from pathlib import Path
import numpy as np
Q=16384
LIMIT=1<<22

def check(ok):
    if not ok:raise ValueError('Invalid reference model or archive')

def div(x,d):
    """Signed truncation toward zero, also for negative values."""
    return np.sign(x)*(np.abs(x)//d)
def shift(x,n):
    return (x+(1<<(n-1)))>>n
def clip(x):return np.clip(x,-LIMIT,LIMIT)

def powers():
    table=[]
    a=2**48
    for _ in range(22*1024):
        table.append(shift(a,18))
        a=shift(a*281200232977760,48)
    return np.asarray([*table,0],np.int64)
EXP=powers()
def expq(u):
    return EXP[np.minimum((u+8)//16,len(EXP)-1)]
def silu(u):
    v=expq(abs(u))
    r=div(u*np.where(u>=0,2**30,v),2**30+v)
    return np.where(u>=16*Q,u,np.where(u<=-16*Q,0,r))
def norm(x):
    den=math.isqrt(int(x@x)//len(x)+2684)
    return shift(x*((1<<38)//den),24)
def cdf(x):
    m=expq(x.max()-x)
    e=int(m.sum()).bit_length()-28
    return np.r_[np.int64(0),np.cumsum(1+(m>>e))]

class Weights:
    def __init__(self,buf):
        self.buf=memoryview(buf)
        self.p=0
    def field(self,fmt):
        x=struct.unpack_from('<'+fmt,self.buf,self.p)
        self.p+=struct.calcsize('<'+fmt)
        return x
    def vec(self,n,typ='<i4'):
        a=np.frombuffer(self.buf,dtype=typ,count=n,offset=self.p)
        self.p+=a.nbytes
        return a.astype(np.int64)
    def dense(self,n,m):
        scale,bias=self.vec(m),self.vec(m)
        weight=self.vec(n*m,'i1').reshape(m,n)
        def layer(x,skip=0):
            e=max(0,int(abs(x).max()).bit_length()-14)
            rounded=div(x,1<<e)
            return clip(shift((weight@rounded)*scale,28-e)+bias+skip)
        return layer

class Network:
    def __init__(self,buf):
        f=Weights(buf)
        magic,version,kind,k,flags,d,n,depth=f.field('4s4B3H')
        check(magic==b'RVQP' and version==1 and 20<=kind<=25 and flags==1)
        check(k==(4,12,16)[(kind-20)%3] and d in (96,128) and n in (1,2) and depth in (1,2))
        self.k,self.d,self.now=k,d,kind<23
        self.zero=np.zeros(d,dtype='i8')
        lags=f.field('B'*n)
        check(all(0<lag<=2 for lag in lags))
        rows=k*1024
        scales=f.vec(rows)
        self.lookup=shift(scales[:,None]*f.vec(rows*d,'i1').reshape(rows,d),10).reshape(k,1024,d)
        self.start=f.vec(d)
        self.temporal=[]
        for lag in lags:
            queue=deque([self.zero]*lag,maxlen=lag)
            self.temporal.append((queue,f.dense(2*d,2*d),f.dense(2*d,d)))
        blocks,context=f.field('BH')
        check(0<context<=512 and 0<blocks<=16)
        self.slopes=Q>>f.vec(d//32,'u1')
        self.network=[]
        for _ in range(blocks):
            self.network.append((deque(maxlen=context),deque(maxlen=context),
                  f.dense(d,3*d),f.dense(d,d),f.dense(d,3*d),f.dense(3*d,d)))
        self.levels=[]
        for _ in range(k):
            head,prefix=f.dense(d,d),f.dense(d,d)
            inner=[(f.dense(d,2*d),f.dense(2*d,d)) for _ in range(depth)]
            self.levels.append((head,prefix,inner,f.dense(d,1024)))
        check(f.p==len(buf))

    def past(self,prev):
        x=prev
        for queue,up,down in self.temporal:
            v=norm(x)
            z=np.concatenate((v,queue[0]))
            queue.append(v)
            x=down(silu(up(z)),x)
        for keys,values,qkv,output,up,down in self.network:
            q,k,v=qkv(norm(x)).reshape(3,-1,32)
            keys.appendleft(k)
            values.appendleft(v)
            scores=div((np.stack(keys)*q).sum(-1),92682)
            logits=clip(scores-np.arange(len(keys))[:,None]*self.slopes)
            att=expq(logits.max(0)-logits)
            ctx=div((np.stack(values)*att[...,None]).sum(0),att.sum(0)[:,None])
            x=output(ctx.ravel(),x)
            x=down(silu(up(norm(x))),x)
        return norm(x)

    def decode(self,rows,get):
        previous=[]
        for t in range(rows):
            state=self.past(sum(previous,self.zero) if t else self.start)
            current=[]
            for j,(head,aux,layers,out) in enumerate(self.levels):
                # Direct mathematical definition, with no rolling prefix cache.
                before=[] if not t else previous if j==0 else (current if self.now else previous[:j])
                x=aux(sum(before,self.zero),head(state))
                for up,down in layers:
                    x=down(silu(up(norm(x))),x)
                u=get(cdf(out(norm(x))))
                check(0<=u<1024)
                current.append(self.lookup[j,u])
                yield u
            previous=current

class Decoder:
    def __init__(self,payload):
        self.data=payload
        self.n=0
        self.low=0
        self.high=(1<<32)-1
        self.val=0
        for _ in range(32):self.val=self.val*2+self.bit()
    def bit(self):
        i,j=divmod(self.n,8)
        self.n+=1
        return (self.data[i]>>(7-j))&1 if i<len(self.data) else 0
    def symbol(self,c):
        width=self.high+1-self.low
        count=int(c[-1])
        rank=((self.val-self.low+1)*count-1)//width
        j=bisect.bisect_right(c,rank)-1
        check(0<=j<1024)
        self.high=self.low+width*int(c[j+1])//count-1
        self.low+=width*int(c[j])//count
        half=2**31
        quarter=2**30
        while True:
            if self.high<half:origin=0
            elif self.low>=half:origin=half
            elif self.low>=quarter and self.high<3*quarter:origin=quarter
            else:break
            self.low=(self.low-origin)*2
            self.high=(self.high-origin)*2+1
            self.val=(self.val-origin)*2+self.bit()
        return j

def ecdc(buf):
    rice,n=struct.unpack_from('<BI',buf)
    check(0<n<=320000000 and (rice<=30 or rice==254))
    header=('{"m": "encodec_48khz", "al": '+str(n)+', "nc": 4, "lm": false}').encode()
    prefix=struct.pack('>4sBI',b'ECDC',0,len(header))+header
    parts=[(min(n-i,48000)+319)//320 for i in range(0,n,47520)]
    if rice==254:
        end=5+len(parts)*4
        return prefix,parts,[buf[p:p+4] for p in range(5,end,4)],end
    position=72
    def lowbits(n):
        nonlocal position
        value=0
        for j in range(n):
            i,b=divmod(position,8)
            value|=((buf[i]>>b)&1)<<j
            position+=1
        return value
    prev=int.from_bytes(buf[5:9],'big')
    words=[buf[5:9]]
    for _ in parts[1:]:
        q=0
        while q<7 and not lowbits(1):q+=1
        if q==7:prev=lowbits(32)
        else:
            code=(q<<rice)|lowbits(rice)
            prev+=-((code+1)//2) if code&1 else code//2
        words.append(prev.to_bytes(4,'big'))
    return prefix,parts,words,(position+7)//8

def unpack(weights,archive,trace=None):
    check(len(archive)>=32 and len(weights)>=14)
    magic,model,group,mode,checksum=struct.unpack_from('<4s12sHHI',archive)
    check(magic==b'RVQ1' and model==hashlib.sha256(weights).digest()[:12] and group==0 and mode==256)
    check(zlib.crc32(archive[:-4])==int.from_bytes(archive[-4:],'little'))
    net=Network(weights)
    k=net.k
    data=archive[24:-4]
    if k==4:
        head,sizes,words,offset=ecdc(data)
    else:
        n=int.from_bytes(data[:3],'little')
        head=struct.pack('<4sIH',b'SS10' if k==12 else b'MS10',n,k)
        sizes,words,offset=[n],[b''],3
    check(0<sum(sizes)<=1000000 and offset<len(data))
    dec=Decoder(data[offset:])
    def get(c):
        if trace is not None:trace.update(c.astype('<u4').tobytes())
        return dec.symbol(c)
    symbols=net.decode(sum(sizes),get)
    out=bytearray(head)
    for rows,side in zip(sizes,words):
        out+=side
        for _ in range(rows*k//4):
            a,b,c,d=(next(symbols) for _ in range(4))
            if k==4:out+=(a+(b<<10)+(c<<20)+(d<<30)).to_bytes(5,'little')
            else:out+=((a<<30)+(b<<20)+(c<<10)+d).to_bytes(5,'big')
    check(zlib.crc32(out)==checksum)
    return bytes(out)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',type=Path)
    parser.add_argument('archive',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    result=unpack(args.model.read_bytes(),args.archive.read_bytes())
    with args.output.open('xb') as f:f.write(result)
    print('Recovered',len(result),'bytes',hashlib.sha256(result).hexdigest())
