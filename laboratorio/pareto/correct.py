"""Train a logit residual on top of the frozen EnCodec temporal prior."""
from paths_lab import WORK,TOKENS,put,sha,admissible
from streams import separate
from train import Parallel,Depth,rms,geometry
from mlx.utils import tree_flatten
import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from functools import partial
import argparse
import json
import numpy as np
import math
import time


class Projected(nn.Module):
    """Rank-d interaction sharing Meta's unmodified input lookup tables.

    With U_i = E_i A_i^T, the score adjustment at level j is
      -U_j diag(g_j(h)) sum_{i<j} (U_i[x_i] - p_i U_i).
    All p_i are output probabilities of the frozen temporal model. The
    smaller ablation sets the diagonal gate to the identity.
    """
    def __init__(self,cfg,weights):
        super().__init__()
        if cfg['lagged'] or not cfg['cross'] or cfg['depth'] or cfg['dropout']:
            raise ValueError('Projected interactions use direct centered inputs')
        self._e=mx.array(np.stack([weights[f'emb.{j}.weight'][1:] for j in range(4)]))
        d=cfg['width']
        self.A=mx.broadcast_to(mx.random.normal((1,d,200))*(.1/math.sqrt(d)),(4,d,200))
        self.gated=cfg['projection']=='gated'
        if self.gated:
            self.gate=Parallel(3,200,d)
            self.gate.w*=.05

    def __call__(self,h,s,base):
        u=self._e@self.A.transpose(0,2,1)
        actual=u[mx.arange(3)[None,:],s[:,:3]].transpose(1,0,2)
        expected=mx.softmax(base[:3],axis=-1)@u[:3]
        terms=mx.cumsum(actual-expected,axis=0)
        if self.gated:terms*=2*mx.sigmoid(self.gate(h[None]))
        return -terms@u[1:].transpose(0,2,1)


class Correction(nn.Module):
    def __init__(self,cfg):
        super().__init__()
        d=cfg['width']
        self.d=d
        self.cross=cfg['cross']
        self.center=cfg.get('center',False)
        self.lagged=cfg.get('lagged',False)
        n=4 if self.lagged else 3
        if self.center and not self.cross:
            raise ValueError('Centering requires a prefix')
        if cfg['geometry']:
            geom=mx.array(geometry(np.load(WORK/'ec-books.npy'),d,cfg['seed']))
        else:
            geom=mx.random.normal((4,1024,d))
        if self.cross or self.lagged:
            self.embedding=geom[:n]*.3
        if self.cross:
            self.prefix=Parallel(n,d,d)
        if self.lagged:
            self.past=Parallel(n,d,d)
        self.head=Parallel(n,200,d)
        self.depth=[Depth(n,d) for _ in range(cfg['depth'])]
        self.out=Parallel(n,d,1024)
        self.out.w=geom[-n:]*(.06/math.sqrt(d))
        self.drop=nn.Dropout(cfg['dropout'])

    def __call__(self,h,s,base):
        y=self.head(h[None])
        if self.lagged:
            # A zero sum at the start of each track. t-1 is still known at
            # ECDC segment boundaries, where the teacher itself is reset.
            p=s[:,4:]
            x=self.embedding[mx.arange(4)[None,:],mx.maximum(p,0)]
            y=y+self.past((x.sum(axis=1)*(p[:,0:1]>=0))[None])
        if self.cross:
            e=self.embedding[mx.arange(3)[None,:],s[:,:3]]
            if self.center:
                predicted=mx.softmax(base[:3],axis=-1)@self.embedding[:3]
                e=e-predicted.transpose(1,0,2)
            prefix=mx.cumsum(e,axis=1).transpose(1,0,2)
            if self.lagged:
                prefix=mx.concatenate([mx.zeros_like(prefix[:1]),prefix],axis=0)
            y=y+self.prefix(prefix)
        for layer in self.depth:
            y=layer(y)
        return self.out(self.drop(rms(y)))


def read(groups,limit):
    if set(groups)-{'train','dev','original','long','local'}:
        raise ValueError('Invalid split')
    paths=[p for g in groups for p in sorted((TOKENS/g).glob('*.ecdc'))
           if admissible(p) and p.with_suffix('.ce.json').exists()][:limit]
    codes=[]
    h=[]
    for p in paths:
        m=json.loads(p.with_suffix('.ce.json').read_text())
        if m['file_sha']!=sha(p) or sha(p.with_suffix('.state'))!=m['state_sha']:
            raise ValueError(p)
        c=separate(p.read_bytes())[1].astype('i')
        prev=np.concatenate([np.full((1,4),-1,dtype='i'),c[:-1]])
        codes.append(np.concatenate([c,prev],axis=1))
        h.append(np.memmap(p.with_suffix('.state'),mode='r',dtype='<f2',shape=tuple(m['shape'])))
    return np.concatenate(codes).astype('i'),np.concatenate(h),paths


def main(cfg):
    dst=WORK/'fit'/cfg['name']
    dst.mkdir(exist_ok=True,parents=True)
    mx.random.seed(cfg['seed'])
    rng=np.random.default_rng(cfg['seed'])
    codes,h,ps=read(cfg['train'],cfg['limit'])
    vc,vh,vs=read(cfg['val'],None)
    if set(ps)&set(vs):
        raise ValueError('Overlapping sets')
    manifest={str(p.relative_to(TOKENS)):sha(p) for p in ps+vs}
    put(dst/'files.json',json.dumps(manifest,sort_keys=True,indent=2).encode())
    idx=np.random.default_rng(500).permutation(len(vc))[:cfg['batch']*cfg['valid_batches']]
    vc,vh=vc[idx],vh[idx]
    pre=np.load(WORK/'teacher.npz')
    net=Projected(cfg,pre) if cfg.get('projection') else Correction(cfg)
    W=mx.array(np.stack([pre[f'linears.{j}.weight'].T for j in range(4)]))
    B=mx.array(np.stack([pre[f'linears.{j}.bias'] for j in range(4)])[:,None,:])
    start_level=0 if cfg['lagged'] else 1
    steps=cfg['steps']
    lr=cfg['lr']
    warm=min(150,steps//8)
    schedule=optim.join_schedules([optim.linear_schedule(lr*.07,lr,warm),
                                   optim.cosine_decay(lr,steps-warm,lr*.08)],[warm])
    opt=optim.AdamW(learning_rate=schedule,betas=[0.9,0.975],weight_decay=cfg['wd'])
    count=sum(v.size for _,v in tree_flatten(net.parameters()))
    if cfg.get('projection'):
        assert count==cfg['width']*(800+603*(cfg['projection']=='gated')),count
    cfg.update(kind='correction',params=int(count),ntrain=len(ps),nvalid=len(vs),frames=len(codes))
    put(dst/'config.json',json.dumps(cfg,sort_keys=True,indent=2).encode())
    print(cfg,flush=True)

    def cost(model,x,c):
        base=mx.addmm(B,x[None],W)
        logits=base[start_level:]+model(x,c,base)
        targets=c[:,start_level:4].T
        ce=nn.losses.cross_entropy(logits,targets)/math.log(2)
        return ce.mean()

    loss_grad=nn.value_and_grad(net,cost)
    state=[net.state,opt.state,mx.random.state]
    @partial(mx.compile,inputs=state,outputs=state)
    def step(x,c):
        loss,grads=loss_grad(net,x,c)
        grads,_=optim.clip_grad_norm(grads,1.0)
        opt.update(net,grads)
        return loss

    def audit():
        net.eval()
        diffs=[]
        for n in range(0,len(vc),cfg['batch']):
            c=mx.array(vc[n:n+cfg['batch']])
            x=mx.array(vh[n:n+cfg['batch']].astype('f'))
            base=mx.addmm(B,x[None],W)
            b=base[start_level:]
            z=b+net(x,c,base)
            f=lambda a: nn.losses.cross_entropy(a,c[:,start_level:4].T)/math.log(2)
            diffs.append(f(b)-f(z))
        result=np.array(mx.mean(mx.concatenate(diffs,axis=-1),axis=-1))
        net.train()
        return result

    start=time.monotonic()
    best=-1e9
    trainloss=[]
    with (dst/'history.jsonl').open('w') as log:
        for i in range(1,steps+1):
            pos=rng.integers(0,len(codes),cfg['batch'])
            x=mx.array(h[pos].astype('f'))
            c=mx.array(codes[pos])
            loss=step(x,c)
            mx.eval(state,loss)
            trainloss.append(float(loss))
            if i%cfg['interval']==0 or i in (1,10,50,steps):
                v=audit()
                gain=float(v.sum()/4)
                if not math.isfinite(gain):
                    raise ValueError('Diverged')
                if gain>best:
                    best=gain
                    np.savez(dst/'best.npz',**{k:np.asarray(arr) for k,arr in tree_flatten(net.parameters())})
                rec=dict(step=i,train=float(np.mean(trainloss)),gain=gain,levels=v.tolist(),elapsed=time.monotonic()-start,best=best)
                print(f'{i:6}  {rec["train"]:.4f}  gain {gain:.4f}  {v.round(4)} {rec["elapsed"]:.1f}s',flush=True)
                print(json.dumps(rec),file=log,flush=True)
                trainloss=[]


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('--train',nargs='+',default=['train'])
    p.add_argument('--val',nargs='+',default=['dev'])
    p.add_argument('--limit',type=int)
    p.add_argument('--width',type=int,default=128)
    p.add_argument('--depth',type=int,default=1)
    p.add_argument('--seed',type=int,default=2781)
    p.add_argument('--batch',type=int,default=2048)
    p.add_argument('--steps',type=int,default=6000)
    p.add_argument('--interval',type=int,default=250)
    p.add_argument('--valid-batches',type=int,default=24)
    p.add_argument('--lr',type=float,default=.002)
    p.add_argument('--dropout',type=float,default=.05)
    p.add_argument('--wd',type=float,default=.025)
    p.add_argument('--no-cross',dest='cross',action='store_false')
    p.add_argument('--no-geometry',dest='geometry',action='store_false')
    p.add_argument('--center',action='store_true')
    p.add_argument('--lagged',action='store_true')
    p.add_argument('--projection',choices=['linear','gated'])
    main(vars(p.parse_args()))
