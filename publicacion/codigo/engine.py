"""WF1 archive engine. Only the 256 compact-side-information flag is enabled."""
from common_wf import *
from streams import separate,inspect,rebuild,compact,ec_header
import ctypes as ct,subprocess,tempfile,struct
import numpy as np
import recode

BUILD=X/'build'
READER=BUILD/'wf'
recode.HERE=BUILD

def route(k,arm):
    return 20+KINDS.index(k)+3*ARMS.index(arm)

def swapped(src,dst,k,original):
    blob=bytearray(src.read_bytes())
    assertf(blob[5]==route(k,original) and blob[:5]==b'RVQP\x01' and blob[7]==1,'Weight kind')
    blob[5]=route(k,ARMS[1-ARMS.index(original)])
    if dst.is_file():assertf(blob==dst.read_bytes(),dst)
    else:put(dst,blob)
    return dst

class Reader(recode.Codec):
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def trace(self,a):
        p=ct.c_void_p
        i=ct.c_int
        f=self.lib.rvq_trace
        f.argtypes=[p,p,i,i,p,i]
        f.restype=i
        a=np.ascontiguousarray(a,dtype=np.uint16)
        assertf(a.ndim==2 and a.shape[1]==self.k and a.max()<1024,'Invalid trace input')
        cdf=np.empty((len(a),self.k,1025),'uint32')
        assertf(f(self.ctx,a.ctypes.data,len(a),0,cdf.ctypes.data,a.size)==0,'Trace failed')
        assertf((cdf[...,0]==0).all() and (cdf[...,1:]>cdf[...,:-1]).all(),'CDF')
        return cdf
    def archive(self,raw):
        stats=np.zeros(self.k,dtype=np.float64)
        b=self.pack(raw,mode=256,group=0,stats=stats)
        spec,aux,payload,stride,off,mode,_=self._parse(b)
        assertf(mode==256 and len(off)==2 and stride==spec.rows,'Mode')
        assertf(len(b)==28+len(compact(aux))+len(payload),'Framing')
        assertf(np.isfinite(stats).all() and np.all(stats>0),'Accounting')
        return b,stats,len(payload)

def standalone(model,b,command='unpack',reject=False):
    with tempfile.TemporaryDirectory(dir=BUILD) as scratch:
        tmp=Path(scratch)
        source=tmp/'input'
        dest=tmp/'output'
        source.write_bytes(b)
        return cli(model,source,dest,command,reject)
def cli(model,source,dest,command='unpack',reject=False):
    result=subprocess.run([READER,command,model,source,dest],capture_output=True,timeout=300)
    if reject:
        assertf(result.returncode==1 and not dest.exists(),'Invalid input accepted or crash')
        return None
    assertf(result.returncode==0,(model,source,result.stderr[:120]))
    return dest.read_bytes()

def excerpt(k,raw,n=250):
    aux,x=separate(raw)
    n=min(n,len(x))
    if k=='ec':
        src=inspect(aux)
        samples=(n//150)*47520+(n%150)*320 if n%150 else (n//150-1)*47520+48000
        # An input of exactly 48,000 samples generates a second overlap frame.
        # Choose a final partial packet, away from this boundary.
        assertf(0<n%150<149,'Use a partial last EnCodec packet')
        h=ec_header(samples)
        side=h+aux[src.header:src.header+4*len(inspect(h).sizes)]
    else:
        side=struct.pack('<4sIH',raw[:4],n,K[k])
    return rebuild(side,x[:n].copy())

def causal(net,a,arm):
    ref=net.trace(a)
    n=0
    for t in [0,1,7]:
        for j in range(net.k):
            b=a.copy()
            b[t,j]^=613
            diff=np.any(ref!=net.trace(b),axis=-1)
            assertf(not diff[:t].any() and not diff[t,:j+1].any(),('Self leakage',t,j))
            assertf(diff[t,j+1:].any()==(arm=='now' and t>0 and j+1<net.k),('Prefix leakage',t,j,arm))
            assertf(diff[t+1].any(),('Missing temporal path',t,j))
            n+=1
    assertf(np.array_equal(ref,net.trace(a)),'Residual state after trace')
    return n

def check_one(root,k,s,source):
    raw=excerpt(k,source.read_bytes())
    _,x=separate(raw)
    reports=[]
    for arm in ARMS:
        model=root/'models'/(name(k,s,arm)+'.rvq')
        other=root/'models'/(name(k,s,ARMS[1-ARMS.index(arm)])+'.rvq')
        alt=swapped(model,root/'swap'/model.name,k,arm)
        with Reader(model) as a,Reader(model,scalar=True) as slow,Reader(alt) as second:
            ref=a.trace(x)
            assertf(np.array_equal(ref,slow.trace(x)),(k,arm,'Scalar/optimized traces differ'))
            shifted=second.trace(x)
            assertf(np.array_equal(shifted[:,0],ref[:,0]) and np.array_equal(shifted[0],ref[0]),'Route invariance')
            assertf(np.any(shifted[1:,1:]!=ref[1:,1:]),'Inactive input')
            changes=causal(a,x[:12],arm)
            b,stats,payload=a.archive(raw)
            assertf(slow.archive(raw)[0]==b==a.archive(raw)[0]==standalone(model,raw,'pack'),'Writers disagree')
            assertf(slow.unpack(b)==a.unpack(b)==standalone(model,b)==raw,'Readers disagree')
            # Cross-check the ideal lengths against the observed-symbol CDF intervals.
            y=x.astype(np.int32)
            p=np.take_along_axis(np.diff(ref,axis=-1),y[...,None],axis=2)[...,0]
            bits=-np.log2(p/ref[...,-1]).sum(0)
            assertf(np.allclose(bits,stats,rtol=1e-10,atol=1e-7),'Level lengths')
            standalone(other,b,reject=True)
            standalone(model,b[:-1],reject=True)
            damaged=bytearray(b)
            damaged[len(b)//2]^=1
            standalone(model,damaged,reject=True)
            reports.append(dict(codec=k,arm=arm,seed=s,nlevels=a.k,rows=len(x),
                perturbations=changes,negative_tests=3,model=sha(model),reference=hashb(raw),
                archive=hashb(b),reader=sha(READER),scalar=sha(BUILD/'scalar.so'),fast=sha(BUILD/'codec.so'),
                payload_bytes=payload,total_bytes=len(b),byte_exact=1))
            print(k,s,arm,'passed',len(x),'frames',changes,'perturbations',len(b),'bytes',flush=True)
    return reports

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--models',type=Path)
    p.add_argument('--sources',type=Path,default=TOKENS/'dev')
    p.add_argument('--seeds',type=int,nargs='+')
    p.add_argument('--codec',choices=KINDS,nargs='+',default=KINDS)
    p.add_argument('--report',type=Path)
    args=p.parse_args()
    root=args.models or X
    seeds=args.seeds or SEEDS
    with lock('conformance',root):
        rows=[]
        for k in args.codec:
            source=sorted(args.sources.glob('*.'+SUFF[k]))[0]
            for s in seeds:rows+=check_one(root,k,s,source)
        print('Conformance',len(rows),writerows(args.report or (root/'checks.csv'),rows))
