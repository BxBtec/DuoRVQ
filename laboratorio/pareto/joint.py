"""Jointly refine the temporal prior and, optionally, a same-frame correction.

Only entropy parameters are trainable. This module never loads a waveform
model. The file decoder always runs on the previously read symbols.
"""
from paths_lab import WORK,TOKENS,put,sha
from train import read_set,Parallel
from correct import Correction
from mlx.utils import tree_flatten
import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from functools import partial
import argparse,json,time,math
import numpy as np

D,HEADS,T=200,8,150


def position(length):
    import torch
    from encodec.modules.transformer import create_sin_embedding
    return create_sin_embedding(torch.arange(length).reshape(1,-1,1),D).numpy()


def initialize(layer,params,name):
    layer.weight=mx.array(params[name+'.weight'])
    layer.bias=mx.array(params[name+'.bias'])
    return layer


class Layer(nn.Module):
    def __init__(self,i,params,dropout):
        super().__init__()
        pre=f'transformer.layers.{i}.'
        self.qkv=nn.Linear(D,3*D)
        self.qkv.weight=mx.array(params[pre+'self_attn.in_proj_weight'])
        self.qkv.bias=mx.array(params[pre+'self_attn.in_proj_bias'])
        self.project=initialize(nn.Linear(D,D),params,pre+'self_attn.out_proj')
        self.norm1=initialize(nn.LayerNorm(D),params,pre+'norm1')
        self.norm2=initialize(nn.LayerNorm(D),params,pre+'norm2')
        self.linear1=initialize(nn.Linear(D,4*D),params,pre+'linear1')
        self.linear2=initialize(nn.Linear(4*D,D),params,pre+'linear2')
        self.drop=nn.Dropout(dropout)

    def __call__(self,h):
        n,t,_=h.shape
        # The initial empty key/value is a zero input to each layer, exactly
        # as in EnCodec. Drop the dummy query to keep the mask unambiguous.
        z=mx.concatenate([mx.zeros_like(h[:,:1]),h],axis=1)
        qkv=self.qkv(z).reshape(n,t+1,3,HEADS,D//HEADS).transpose(2,0,3,1,4)
        a=mx.fast.scaled_dot_product_attention(qkv[0],qkv[1],qkv[2],
                                              scale=1/math.sqrt(D//HEADS),mask='causal')
        h=self.norm1(h+self.drop(self.project(a.transpose(0,2,1,3).reshape(n,t+1,D)[:,1:])))
        # Same tanh approximation as deployed in fixed-point arithmetic.
        x=self.linear1(h)
        z=x*mx.sigmoid(x*(1.59576912+.07135482*x*x))
        return self.norm2(h+self.drop(self.linear2(self.drop(z))))


class Joint(nn.Module):
    def __init__(self,cfg):
        super().__init__()
        with np.load(WORK/'teacher.npz') as f:
            p=dict(f)
        self.emb=mx.array(np.stack([p[f'emb.{i}.weight'] for i in range(4)]))
        self.norm=initialize(nn.LayerNorm(D),p,'transformer.norm_in')
        self.layers=[Layer(i,p,cfg['temporal_dropout']) for i in range(5)]
        self.proj=Parallel(4,D,1024)
        self.proj.w=mx.array(np.stack([p[f'linears.{i}.weight'] for i in range(4)]))
        self.proj.b=mx.array(np.stack([p[f'linears.{i}.bias'] for i in range(4)])[:,None])
        self.drop=nn.Dropout(cfg['temporal_dropout'])
        self._pos=mx.array(position(T*cfg.get('cycles',1)))
        if cfg['start']:
            self.residual=Correction(cfg)
            self.residual.load_weights(str(WORK/'fit'/cfg['start']/'best.npz'))

    def temporal(self,c):
        prev=mx.concatenate([mx.zeros_like(c[:,:1]),1+c[:,:-1]],axis=1)
        x=self.emb[mx.arange(4)[None,None,:],prev].sum(axis=2)
        h=self.drop(self.norm(x))+self._pos
        for layer in self.layers:
            h=layer(h)
        return h

    def __call__(self,c):
        h=self.temporal(c).reshape(-1,D)
        v=self.proj(h[None])
        if hasattr(self,'residual'):
            extra=self.residual(h,c.reshape(-1,4),v)
            v=mx.concatenate([v[:1],v[1:]+extra],axis=0)
        return v

    def publish(self,path):
        def save(data,name,layer):
            data[name+'.weight']=np.array(layer.weight)
            data[name+'.bias']=np.array(layer.bias)
        p={}
        for i in range(4):
            p[f'emb.{i}.weight']=np.array(self.emb[i])
            p[f'linears.{i}.weight']=np.array(self.proj.w[i])
            p[f'linears.{i}.bias']=np.array(self.proj.b[i,0])
        save(p,'transformer.norm_in',self.norm)
        for i,l in enumerate(self.layers):
            pre=f'transformer.layers.{i}.'
            p[pre+'self_attn.in_proj_weight']=np.asarray(l.qkv.weight)
            p[pre+'self_attn.in_proj_bias']=np.asarray(l.qkv.bias)
            save(p,pre+'self_attn.out_proj',l.project)
            for s in ('linear1','linear2','norm1','norm2'):
                save(p,pre+s,getattr(l,s))
        np.savez(path/'teacher.npz',**p)
        if hasattr(self,'residual'):
            np.savez(path/'best.npz',**{k:np.asarray(v) for k,v in tree_flatten(self.residual.parameters())})


def blocks(rows,length):
    return np.concatenate([r[:len(r)//length*length].reshape(-1,length,4) for r in rows])


def main(cfg):
    mx.random.seed(cfg['seed'])
    rng=np.random.default_rng(cfg['seed'])
    folder=WORK/'fit'/cfg['name']
    folder.mkdir(exist_ok=True,parents=True)
    original={}
    if cfg['start']:
        path=WORK/'fit'/cfg['start']
        c=json.loads((path/'config.json').read_text())
        if (c['kind']!='correction' or c.get('lagged') or c.get('center') or
            c['train']!=['train'] or c['val']!=['dev'] or c['name']==cfg['name']):
            raise ValueError('Required a plain depth correction fitted on train/dev')
        for k in ('width','geometry','depth','cross','dropout'):
            cfg[k]=c[k]
        original=json.loads((path/'files.json').read_text())
        cfg['initial_sha']=sha(path/'best.npz')
        cfg['kind']='correction'
    else:
        cfg.update(kind='metalite',width=0,cross=False,depth=0)
    train,ps=read_set('ec',['train'],cfg['limit'])
    dev,vs=read_set('ec',['dev'])
    length=cfg['cycles']*T
    x=blocks(train,length)
    hold=blocks(dev,length)
    n=cfg['batch']
    idx=np.random.default_rng(500).permutation(len(hold))[:n*cfg['valid_batches']]
    probe=hold[idx]
    files={str(f.relative_to(TOKENS)):sha(f) for f in ps+vs}
    if any(files.get(k)!=v for k,v in original.items()):
        raise ValueError('The initial model used files outside the current partition')
    put(folder/'files.json',json.dumps(files,sort_keys=True,indent=2).encode())
    net=Joint(cfg)
    mx.eval(net.parameters())
    count=sum(a.size for k,a in tree_flatten(net.parameters()))
    cfg.update(joint=True,train=['train'],val=['dev'],ntrain=len(ps),nvalid=len(vs),
               frames=len(x)*length,params=int(count))
    put(folder/'config.json',json.dumps(cfg,sort_keys=True,indent=2).encode())
    print(cfg,flush=True)
    lr=cfg['lr']
    steps=cfg['steps']
    warm=min(150,max(1,steps//8))
    schedule=optim.join_schedules([optim.linear_schedule(lr*.1,lr,warm),
                                   optim.cosine_decay(lr,steps-warm,lr*.07)],[warm])
    opt=optim.AdamW(learning_rate=schedule,betas=[.9,.98],weight_decay=cfg['wd'])
    def cost(model,arr):
        a=nn.losses.cross_entropy(model(arr),arr.reshape(-1,4).T)/math.log(2)
        return a.mean(),a.mean(axis=1)
    gradient=nn.value_and_grad(net,cost)
    state=[net.state,opt.state,mx.random.state]
    @partial(mx.compile,inputs=state,outputs=state)
    def step(c):
        (loss,_),grads=gradient(net,c)
        grads,_=optim.clip_grad_norm(grads,1)
        opt.update(net,grads)
        return loss

    @partial(mx.compile,inputs=net.state)
    def valid(c):
        return cost(net,c)[1]

    def validate():
        net.eval()
        z=mx.stack([valid(mx.array(probe[i:i+n])) for i in range(0,len(probe),n)])
        v=np.array(z.mean(0))
        net.train()
        return v

    net.eval()
    a=mx.array(hold[:2])
    h=net.temporal(a)
    shifted=mx.concatenate([a[:,:75],(a[:,75:]+37)%1024],axis=1)
    if not mx.allclose(h[:,:76],net.temporal(shifted)[:,:76],atol=0.,rtol=0.):
        raise ValueError('Causal mask failure')
    net.train()
    t=time.monotonic()
    best=float('inf')
    log=[]
    with (folder/'history.jsonl').open('w') as f:
        for i in range(steps+1):
            if i:
                c=mx.array(x[rng.integers(len(x),size=n)])
                loss=step(c)
                mx.eval(state,loss)
                log.append(float(loss))
            if i%cfg['interval']==0 or i in (10,50,steps):
                v=validate()
                val=float(v.mean())
                if not math.isfinite(val):raise ValueError('Diverged')
                if i==0: reference=v
                if val<best:
                    best=val
                    net.publish(folder)
                u=time.monotonic()-t
                data=dict(step=i,train=float(np.mean(log)) if log else None,valid=val,levels=v.tolist(),
                          best=best,elapsed=u,gain=float((reference-v).mean()))
                print(i,'valid',round(val,5),v.round(4),'change',round(data['gain'],5),'s',round(u,2),flush=True)
                print(json.dumps(data),file=f,flush=True)
                log=[]


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('--start')
    p.add_argument('--limit',type=int)
    p.add_argument('--steps',type=int,default=4000)
    p.add_argument('--batch',type=int,default=16)
    p.add_argument('--interval',type=int,default=250)
    p.add_argument('--valid-batches',type=int,default=20)
    p.add_argument('--lr',type=float,default=1.2e-5)
    p.add_argument('--wd',type=float,default=.03)
    p.add_argument('--temporal-dropout',type=float,default=0.)
    p.add_argument('--cycles',type=int,default=1,choices=[1,2,3,4])
    p.add_argument('--seed',type=int,default=89731)
    main(vars(p.parse_args()))
