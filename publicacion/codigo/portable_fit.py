"""CPU PyTorch implementation of the paired graph for a short portable test.

The registered fits use training.py (MLX). Different random-number streams and
optimizers make this a graph and pipeline check, not a new research endpoint.
"""
from common_wf import *
from streams import separate
import math,argparse
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as fn
import export as ex

torch.set_num_threads(1)
torch.set_num_interop_threads(1)
def rms(x):return x*torch.rsqrt((x*x).mean(-1,keepdim=True)+1e-5)
def geometry(books,d,s):
    rng=np.random.default_rng(s)
    out=[]
    for x in books:
        e=x.astype('f8')-x.mean(0)
        v,u=np.linalg.eigh(e.T@e/len(e))
        n=min(d,len(v))
        p=(e@u[:,::-1][:,:n])/(np.maximum(v[::-1][:n],1e-5)+.005*v.max())**.25
        p=p/np.sqrt(np.mean(p*p))
        rot=np.linalg.qr(rng.normal(size=(d,n)))[0].T
        out.append((p@rot)*math.sqrt(d/n))
    return torch.from_numpy(np.stack(out).astype('f'))

class Temporal(nn.Module):
    def __init__(self,d,delay):
        super().__init__()
        self.lag=delay
        self.expand=nn.Linear(2*d,2*d)
        self.reduce=nn.Linear(2*d,d)
    def forward(self,x):
        v=rms(x)
        earlier=fn.pad(v[:,:-self.lag],(0,0,self.lag,0))
        return x+self.reduce(fn.silu(self.expand(torch.cat([v,earlier],-1))))

class Attention(nn.Module):
    def __init__(self,d,drop):
        super().__init__()
        self.qkv=nn.Linear(d,3*d)
        self.proj=nn.Linear(d,d)
        self.up=nn.Linear(d,3*d)
        self.down=nn.Linear(3*d,d)
        self.drop=nn.Dropout(drop)
    def forward(self,x,bias):
        b,t,d=x.shape
        q,k,v=self.qkv(rms(x)).reshape(b,t,3,d//32,32).permute(2,0,3,1,4)
        attn=fn.scaled_dot_product_attention(q,k,v,attn_mask=bias)
        x=x+self.drop(self.proj(attn.transpose(1,2).reshape(b,t,d)))
        return x+self.drop(self.down(fn.silu(self.up(rms(x)))))

class Separate(nn.Module):
    def __init__(self,k,n,m):
        super().__init__()
        self.w=nn.Parameter(torch.empty(k,m,n).uniform_(-1/math.sqrt(n),1/math.sqrt(n)))
        self.b=nn.Parameter(torch.zeros(k,1,m))
    def forward(self,x):
        return x@self.w.transpose(1,2)+self.b

class Inner(nn.Module):
    def __init__(self,k,d):
        super().__init__()
        self.up=Separate(k,d,2*d)
        self.down=Separate(k,2*d,d)
    def forward(self,x):
        return x+self.down(fn.silu(self.up(rms(x))))

class Pair(nn.Module):
    def __init__(self,cfg,books):
        super().__init__()
        self.k=k=len(books)
        self.d=d=cfg['width']
        self.now=cfg['arm']=='now'
        self.context=cfg['context']
        emb=geometry(books,d,cfg['seed'])
        self.embedding=nn.Parameter(emb*.2)
        self.start=nn.Parameter(torch.randn(1,1,d)*.2)
        self.layers=nn.ModuleList([Temporal(d,v) for v in cfg['lags']])
        self.blocks=nn.ModuleList([Attention(d,cfg['residual_drop']) for _ in range(cfg['attention'])])
        self.head=Separate(k,d,d)
        self.prefix=Separate(k,d,d)
        self.depth=nn.ModuleList([Inner(k,d) for _ in range(cfg['depth'])])
        self.out=Separate(k,d,1024)
        self.out.w=nn.Parameter(emb*(.7/math.sqrt(d)))
        self.drop=nn.Dropout(cfg['dropout'])
    def forward(self,a):
        b,t,k=a.shape
        d=self.d
        levels=torch.arange(k)
        e=self.embedding[levels,a]
        full=e.sum(2)
        history=fn.pad(full[:,:-1],(0,0,1,0))
        x=torch.cat((self.start.expand(b,1,d),self.drop(full)[:,:-1]),1)
        for l in self.layers:x=l(x)
        slopes=2.**(-torch.linspace(1,8,d//32).round())
        positions=torch.arange(t)
        gap=positions[:,None]-positions
        bias=torch.where((gap>=0)&(gap<self.context),-gap[None]*slopes[:,None,None],-1.e9)
        for l in self.blocks:x=l(x,bias[None])
        base=self.head(rms(x).reshape(1,b*t,d))
        # Explicit per-level reductions instead of cumsum or a rolling bank.
        extras=[history.reshape(b*t,d)]
        for j in range(1,k):
            pieces=e[:,1:,:j] if self.now else e[:,:-1,:j]
            extras.append(fn.pad(pieces.sum(2),(0,0,1,0)).reshape(b*t,d))
        y=base+self.prefix(torch.stack(extras))
        for l in self.depth:y=l(y)
        return self.out(rms(y))

def arrays(net):
    return {q:v.detach().numpy() for q,v in net.state_dict().items()}
def tensor_hash(net):
    h=hashlib.sha256()
    for p,v in sorted(arrays(net).items()):
        h.update(encode([p,v.shape,str(v.dtype)]));h.update(v.tobytes())
    return h.hexdigest()

def fit(cfg,books,x,probe,root):
    k=cfg['kind']
    key=cfg['name']
    torch.manual_seed(cfg['seed'])
    rng=np.random.default_rng(cfg['seed'])
    net=Pair(cfg,books)
    init=tensor_hash(net)
    count=sum(p.numel() for p in net.parameters())
    assertf(count==cfg['params'],'Wrong parameter count')
    opt=torch.optim.AdamW(net.parameters(),lr=cfg['lr'],betas=(.9,.97),weight_decay=cfg['wd'])
    offsets=hashlib.sha256()
    log=[]
    for i in range(cfg['steps']):
        offs=rng.integers(0,len(x)-cfg['seq']+1,(cfg['batch'],1),dtype='i4')
        offsets.update(offs.astype('<i4').tobytes())
        t=torch.from_numpy(x[offs+np.arange(cfg['seq'])].astype(np.int64))
        scale=.07+.93*i/2 if i<2 else .08+.92*(1+math.cos(math.pi*(i-2)/(cfg['steps']-2)))/2
        opt.param_groups[0]['lr']=cfg['lr']*scale
        opt.zero_grad(set_to_none=True)
        output=net(t)
        loss=fn.cross_entropy(output.reshape(-1,1024),t.reshape(-1,len(books)).T.flatten())/math.log(2)
        loss.backward()
        gradient=torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        log.append(dict(step=i+1,train=float(loss.detach()),gradient=float(gradient)))
    net.eval()
    with torch.no_grad():
        p=torch.from_numpy(probe[:cfg['seq']][None].astype(np.int64))
        val=float(fn.cross_entropy(net(p).reshape(-1,1024),p[0].T.flatten())/math.log(2))
    assertf(math.isfinite(val),'Non-finite loss')
    output=root/'fit'/key
    save(output/'config.json',cfg)
    save(output/'trace.json',log)
    np.savez(output/'best.npz',**arrays(net))
    ex.WORK=root
    blob=ex.build(key)
    blob[5]=20+KINDS.index(k)+3*ARMS.index(cfg['arm'])
    target=root/'models'/(key+'.rvq')
    put(target,blob)
    result=dict(codec=k,arm=cfg['arm'],init=init,offsets=offsets.hexdigest(),params=count,bytes=len(blob),
                seed=cfg['seed'],steps=cfg['steps'],model=sha(target),torch=hashb(torch.get_rng_state().numpy().tobytes()),
                valid=val)
    print('CPU check',key,count,'parameters',len(blob),'bytes',flush=True)
    return result

def run(inputs,dest,kinds):
    records=[]
    for k in kinds:
        x,dev=[separate((inputs/g/('segment.'+SUFF[k])).read_bytes())[1] for g in ('train','dev')]
        assertf(len(x)>=16 and len(dev)>=16 and not np.array_equal(x,dev),'Distinct crops needed')
        books=np.load(WORK/(k+'-books.npy'))
        for arm in ARMS:
            cfg=read(PROTO/'ajuste'/({'ec':'ec128','ss':'ss128','mn':'mn96'}[k]+'.json'))
            cfg.update(arm=arm,seed=3100,name=name(k,3100,arm),batch=2,seq=16,steps=16,
                       context=16,interval=8,valid_batches=1,frames=len(x),ntrain=1,nvalid=1)
            records.append(fit(cfg,books,x,dev,dest))
        for q in ('init','offsets','params','bytes','torch'):
            assertf(records[-2][q]==records[-1][q],(k,q))
    writerows(dest/'summary.csv',records)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--inputs',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--codec',nargs='+',default=KINDS,choices=KINDS)
    a=p.parse_args()
    run(a.inputs,a.out,a.codec)
