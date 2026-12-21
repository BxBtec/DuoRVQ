"""Training-only MLX implementation of a causal predictor for frozen RVQ codes.

The output is a distribution over symbols. No gradient crosses into the audio
codec. Model selection is always separated from the 128 reserved recordings.
"""
from paths_lab import WORK, TOKENS, put, sha, admissible
from streams import separate
from pathlib import Path
from functools import partial
import argparse
import json
import time
import math
import numpy as np
import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten,tree_map


def rms(x):
    return mx.fast.rms_norm(x,None,1e-5)


def geometry(books,width,seed):
    """Orthonormal low-rank projection with partial whitening for conditioning."""
    rng=np.random.default_rng(seed)
    out=[]
    for book in books:
        e=book.astype('f8')-book.mean(axis=0)
        d,v=np.linalg.eigh(e.T@e/len(e))
        n=min(width,len(d))
        p=(e@v[:,::-1][:,:n])/(np.maximum(d[::-1][:n],1e-5)+0.005*d.max())**.25
        p=p/np.sqrt(np.mean(p*p))
        rot=np.linalg.qr(rng.normal(size=(width,n)))[0].T
        out.append((p@rot)*math.sqrt(width/n))
    return np.stack(out).astype('f')


def quadratic(books):
    """Basis of a quadratic log-density over the actual 8-D MOSS vectors."""
    if books.shape[-1]!=8:raise ValueError('8D dictionaries only')
    q=(books-books.mean(1,keepdims=True))/books.std(1,keepdims=True)
    i,j=np.triu_indices(8)
    return np.concatenate((q,q[...,i]*q[...,j]),axis=-1)


class Temporal(nn.Module):
    def __init__(self,d,lag):
        super().__init__()
        self.lag=lag
        self.expand=nn.Linear(2*d,2*d)
        self.reduce=nn.Linear(2*d,d)

    def __call__(self,x):
        a=rms(x)
        b=mx.concatenate([mx.zeros_like(a[:,:self.lag]),a[:,:-self.lag]],axis=1)
        return x+self.reduce(nn.silu(self.expand(mx.concatenate([a,b],axis=-1))))


class LocalAttention(nn.Module):
    """Bounded causal ALiBi heads. Width 32 per head, bias in powers of two.

    The relative bias is independent of the container's artificial 0.99-s
    boundaries. The decoder stores a ring of keys and values per layer.
    """
    def __init__(self,d,dropout):
        super().__init__()
        if d%32: raise ValueError('Attention requires a multiple of 32')
        self.d=d
        self.qkv=nn.Linear(d,3*d)
        self.proj=nn.Linear(d,d)
        self.up=nn.Linear(d,3*d)
        self.down=nn.Linear(3*d,d)
        self.drop=nn.Dropout(dropout)

    def __call__(self,x,bias):
        b,t,d=x.shape
        qkv=self.qkv(rms(x)).reshape(b,t,3,d//32,32).transpose(2,0,3,1,4)
        a=mx.fast.scaled_dot_product_attention(qkv[0],qkv[1],qkv[2],scale=1/math.sqrt(32),mask=bias)
        y=x+self.drop(self.proj(a.transpose(0,2,1,3).reshape(b,t,d)))
        return y+self.drop(self.down(nn.silu(self.up(rms(y)))))


def attention_bias(d,t,context):
    slopes=2.**(-np.rint(np.linspace(1,8,d//32)).astype(int))
    gap=np.arange(t)[:,None]-np.arange(t)[None,:]
    mask=np.where((gap>=0)&(gap<context),-gap[None,:,:]*slopes[:,None,None],-1.e9)
    return mx.array(mask[None].astype('f'))


class Parallel(nn.Module):
    def __init__(self,k,d_in,d_out):
        super().__init__()
        self.w=mx.random.uniform(-1/math.sqrt(d_in),1/math.sqrt(d_in),(k,d_out,d_in))
        self.b=mx.zeros((k,1,d_out))

    def __call__(self,x):
        return mx.addmm(self.b,x,self.w.transpose(0,2,1))


class Depth(nn.Module):
    def __init__(self,k,d):
        super().__init__()
        self.up=Parallel(k,d,2*d)
        self.down=Parallel(k,2*d,d)

    def __call__(self,x):
        return x+self.down(nn.silu(self.up(rms(x))))


class Net(nn.Module):
    def __init__(self,book,cfg):
        super().__init__()
        d=cfg['width']
        k=len(book)
        self.k=k
        self.partial=bool(cfg.get('active'))
        self.cross=cfg['cross']
        self.d=d
        if cfg['geometry']:
            if cfg.get('quadratic'):book=quadratic(book)
            emb=mx.array(geometry(book,d,cfg['seed']))
        else:
            emb=mx.random.normal((k,1024,d))
        self.embedding=emb*0.20
        self.start=mx.random.normal((1,1,d))*0.2
        self.layers=[Temporal(d,r) for r in cfg['lags']]
        self.blocks=[LocalAttention(d,cfg['residual_drop']) for _ in range(cfg.get('attention',0))]
        if self.blocks:
            self._mask=attention_bias(d,cfg['seq'],cfg['context'])
        self.head=Parallel(k,d,d)
        if self.cross:
            self.prefix=Parallel(k,d,d)
        self.depth=[Depth(k,d) for _ in range(cfg['depth'])]
        self.out=Parallel(k,d,1024)
        self.out.w=emb*(0.7/math.sqrt(d))
        if cfg.get('tied'):
            from public_dictionary import constants
            inp,out=constants(book,d)
            self.embedding=mx.array(inp)
            self.out.w=mx.array(out)
        self.drop=nn.Dropout(cfg['dropout'])

    def __call__(self,c,mask=None):
        b,t,k=c.shape
        e=self.embedding[mx.arange(k)[None,None,:],c]
        if mask is not None:e=e*mask[...,None]
        # Strict temporal shift. For the depth predictor the prefix is exclusive.
        f=self.drop(mx.sum(e,axis=2))
        x=mx.concatenate([mx.broadcast_to(self.start,(b,1,self.d)),f[:,:-1]],axis=1)
        for block in self.layers:
            x=block(x)
        for block in self.blocks:
            x=block(x,self._mask)
        y=self.head(rms(x).reshape(1,b*t,self.d))
        if self.cross:
            sums=mx.cumsum(e[:,:,:-1],axis=2)
            before=mx.concatenate([mx.zeros_like(e[:,:,:1]),sums],axis=2)
            y=y+self.prefix(before.reshape(b*t,k,self.d).transpose(1,0,2))
        for block in self.depth:
            y=block(y)
        return self.out(rms(y))


def read_set(kind,groups,limit=None):
    suffix='*.'+{'ec':'ecdc','ss':'ss','mn':'mn'}[kind]
    if any(g not in {'local','original','long','train','dev'} for g in groups):
        raise ValueError('Invalid training/validation split')
    paths=[p for g in groups for p in sorted((TOKENS/g).glob(suffix)) if admissible(p)][:limit]
    if not paths:
        raise ValueError(f'Missing {groups} for {kind}')
    return [separate(p.read_bytes())[1].astype('i') for p in paths],paths


def sample_pool(rows,n):
    data=np.concatenate(rows)
    offsets=np.cumsum([0]+[len(r) for r in rows[:-1]])
    idx=np.concatenate([np.arange(i,i+len(r)-n+1,dtype=np.int32) for r,i in zip(rows,offsets) if len(r)>=n])
    return data,idx


def criterion(model,x):
    if model.partial:
        c=x[:,:,:-1]
        mask=mx.arange(model.k)<x[:,:,-1:]
        ce=nn.losses.cross_entropy(model(c,mask),c.reshape(-1,model.k).T)/math.log(2)
        weight=mask.reshape(-1,model.k).T
        return (ce*weight).sum()/weight.sum(),(ce*weight).sum(1)/mx.maximum(1,weight.sum(1))
    targets=x.reshape(-1,x.shape[-1]).T
    costs=nn.losses.cross_entropy(model(x),targets)/math.log(2)
    return costs.mean(),costs.mean(axis=1)


def rounded_loss(bits):
    """Straight-through refinement with fixed signed centroids.

    Use one scale update in the training pass. The exporter refines the
    scales four times, then quantizes them for the integer implementation.
    A lookup on the 1/4 grid resolves the nearest-centroid boundaries.
    """
    from compact_model import Packed
    enc=Packed(bits)
    axis=np.arange(-640,641)*.25
    tab=mx.array(enc.table8[np.searchsorted(enc.boundaries,axis)].astype('f'))
    def project(w):
        if w.ndim<=1 or w.shape[-2]==1:return w
        x=mx.stop_gradient(w)
        scale=mx.maximum(1.e-7,mx.sqrt(mx.mean(x*x,-1,keepdims=True))/enc.unit)
        def closest(s):
            i=mx.clip(mx.round(4*x/s)+640,0,1280).astype(mx.int32)
            return tab[i]
        q=closest(scale)
        scale=mx.maximum(1.e-7,mx.sum(x*q,-1,keepdims=True)/mx.sum(q*q,-1,keepdims=True))
        return w+mx.stop_gradient(closest(scale)*scale-x)
    def objective(model,x):
        src=model.parameters()
        model.update(tree_map(project,src))
        try:return criterion(model,x)
        finally:model.update(src)
    return objective


def main(cfg):
    path=WORK/'fit'/cfg['name']
    path.mkdir(exist_ok=True,parents=True)
    kind=cfg['kind']
    train,trpaths=read_set(kind,cfg['train'],cfg['limit'])
    valid,vpaths=read_set(kind,cfg['val'])
    if cfg.get('delays'):
        from recode import reorder
        p=cfg['delays']
        if kind!='ec' or not cfg['attention'] or cfg.get('active') or min(p)<0 or max(p)>3:
            raise ValueError('A complete EnCodec packet is required for delayed ordering')
        train=[reorder(x,p) for x in train]
        valid=[reorder(x,p) for x in valid]
    if cfg['name'].startswith(('final_','base_')) and (len(trpaths),len(vpaths))!=(525,32):
        raise ValueError('All eligible files are needed for a final model')
    if cfg.get('active') and (min(cfg['active'])<1 or max(cfg['active'])>train[0].shape[-1]):
        raise ValueError('Expected valid prefix lengths')
    if set(cfg['train'])&set(cfg['val']) or set(trpaths)&set(vpaths):
        raise ValueError('Overlapping splits')
    mx.random.seed(cfg['seed'])
    rng=np.random.default_rng(cfg['seed'])
    rng_val=np.random.default_rng(3377)
    batch,seq=cfg['batch'],cfg['seq']
    data,indices=sample_pool(train,seq)
    vd,vi=sample_pool(valid,seq)
    n=cfg['valid_batches']
    probe=vd[rng_val.choice(vi,size=(n,batch,1))+np.arange(seq)]
    if cfg.get('active'):
        # The final column describes the number of levels actually sent.
        # Each validation batch includes the entire range of supported levels.
        active=np.resize(np.array(cfg['active'],dtype='i'),batch)
        probe=np.concatenate((probe,np.broadcast_to(active[None,:,None,None],(n,batch,seq,1))),axis=-1)
    books=np.load(WORK/(kind+'-books.npy'))
    net=Net(books,cfg)
    if cfg.get('fixed_embedding'):
        net.freeze(keys=['embedding'],recurse=False)
    if cfg.get('fixed_output'):
        net.out.freeze(keys=['w'],recurse=False)
    if cfg.get('resume'):
        source=WORK/'fit'/cfg['resume']
        initial=json.loads((source/'files.json').read_text())
        available={str(p.relative_to(TOKENS)):sha(p) for p in trpaths+vpaths}
        if any(available.get(k)!=v for k,v in initial.items()):
            raise ValueError('Resume data outside this experiment')
        net.load_weights(str(source/'best.npz'))
    steps=cfg['steps']
    lr=cfg['lr']
    warm=min(200,steps//8)
    schedule=optim.join_schedules([optim.linear_schedule(lr*.07,lr,warm),
                                   optim.cosine_decay(lr,steps-warm,lr*.08)],[warm])
    opt=optim.AdamW(learning_rate=schedule,betas=[0.9,0.97],weight_decay=cfg['wd'])
    mx.eval(net.parameters())
    count=sum(v.size for _,v in tree_flatten(net.parameters()))
    manifest={str(p.relative_to(TOKENS)):sha(p) for p in trpaths+vpaths}
    cfg.update(params=int(count),ntrain=len(trpaths),nvalid=len(vpaths),frames=len(data))
    put(path/'files.json',json.dumps(manifest,sort_keys=True,indent=2).encode())
    put(path/'config.json',json.dumps(cfg,sort_keys=True,indent=2).encode())
    print(cfg,flush=True)
    objective=rounded_loss(cfg['qat']) if cfg.get('qat') else criterion
    loss_grad=nn.value_and_grad(net,objective)
    state=[net.state,opt.state,mx.random.state]
    @partial(mx.compile,inputs=state,outputs=state)
    def step(x):
        (loss,by_level),grads=loss_grad(net,x)
        grads,_=optim.clip_grad_norm(grads,1.0)
        opt.update(net,grads)
        return loss,by_level

    @partial(mx.compile,inputs=net.state)
    def valid_step(x):
        return objective(net,x)[1]

    def val():
        net.eval()
        z=mx.stack([valid_step(mx.array(x)) for x in probe])
        result=np.array(mx.mean(z,0))
        net.train()
        return result

    start=time.monotonic()
    best=float('inf')
    losses=[]
    with (path/'history.jsonl').open('w') as log:
        for i in range(1,steps+1):
            off=rng.choice(indices,size=(batch,1))
            rows=data[off+np.arange(seq)]
            if cfg.get('active'):
                active=rng.choice(np.array(cfg['active'],dtype='i'),size=(batch,1,1))
                rows=np.concatenate((rows,np.broadcast_to(active,(batch,seq,1))),axis=-1)
            x=mx.array(rows)
            loss,layers=step(x)
            mx.eval(state,loss,layers)
            losses.append(float(loss))
            if (i%cfg['interval']==0 or i in (1,10,50,steps)):
                v=val()
                now=time.monotonic()-start
                avg=float(v[:max(cfg['active'])].mean()) if cfg.get('active') else float(v.mean())
                if avg<best:
                    best=avg
                    np.savez(path/'best.npz',**{k:np.asarray(arr) for k,arr in tree_flatten(net.parameters())})
                rec=dict(step=i,train=float(np.mean(losses)),valid=avg,levels=v.tolist(),elapsed=now,best=best)
                if not math.isfinite(avg):
                    raise ValueError('Diverged')
                print(f'{i:6}  {rec["train"]:.4f}  {avg:.4f}  {v.round(3)}  {now:.1f}s {i*seq*batch/now:.0f} frames/s',flush=True)
                print(json.dumps(rec),file=log,flush=True)
                losses=[]


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('--kind',choices=['ec','ss','mn'],default='ec')
    p.add_argument('--train',nargs='+',default=['train'])
    p.add_argument('--val',nargs='+',default=['dev'])
    p.add_argument('--limit',type=int)
    p.add_argument('--width',type=int,default=128)
    p.add_argument('--depth',type=int,default=1)
    p.add_argument('--lags',type=int,nargs='+',default=[1,2,4,8,16,32])
    p.add_argument('--seed',type=int,default=8128)
    p.add_argument('--batch',type=int,default=32)
    p.add_argument('--seq',type=int,default=96)
    p.add_argument('--steps',type=int,default=6000)
    p.add_argument('--interval',type=int,default=250)
    p.add_argument('--valid-batches',type=int,default=10)
    p.add_argument('--lr',type=float,default=.003)
    p.add_argument('--dropout',type=float,default=.05)
    p.add_argument('--wd',type=float,default=.025)
    p.add_argument('--no-cross',dest='cross',action='store_false')
    p.add_argument('--no-geometry',dest='geometry',action='store_false')
    p.add_argument('--resume')
    p.add_argument('--qat',type=int,choices=[3,4,5,6])
    p.add_argument('--attention',type=int,default=0)
    p.add_argument('--context',type=int,default=128)
    p.add_argument('--residual-drop',type=float,default=.02)
    p.add_argument('--active',nargs='+',type=int)
    p.add_argument('--delays',type=int,nargs=3)
    p.add_argument('--quadratic',action='store_true')
    p.add_argument('--fixed-embedding',action='store_true')
    p.add_argument('--fixed-output',action='store_true')
    p.add_argument('--tied',action='store_true',
                   help='Reconstruct both frozen lookups from installed EnCodec weights')
    main(vars(p.parse_args()))
