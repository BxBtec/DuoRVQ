"""Controlled pair of temporal and same-frame shortcuts for three fixed codecs."""
from common_wf import *
import argparse,math,shutil
from functools import partial
import numpy as np
from train import Net,read_set,sample_pool,criterion,rms,mx,nn,optim,tree_flatten
from streams import separate
import export as ex

ADJ=PROTO/'ajuste'
TSEAL=PROTO/'training-lock.json'
RECIPES=dict(ec='ec128',ss='ss128',mn='mn96')

def recipe(k,seed,arm):
    cfg=read(ADJ/(RECIPES[k]+'.json'))
    cfg.update(seed=int(seed),arm=arm,name=name(k,seed,arm))
    return cfg

def seal_items():
    items=[CODE/'training.py',CODE/'common_wf.py',PROTO/'entrenamiento.md']
    items.extend(BASE/d for d in ('train.py','export.py','paths_lab.py','streams.py'))
    items.extend(ADJ.glob('*.json'))
    return dict(seeds=list(SEEDS),schedule=list(map(list,schedule())),
          hashes=hashes(items),books={k:sha(WORK/(k+'-books.npy')) for k in KINDS})

def features(e,arm):
    """Strictly shifted historical summary. No current indices at level 0."""
    total=mx.sum(e,axis=2,keepdims=True)
    past=mx.concatenate([mx.zeros_like(total[:,:1]),total[:,:-1]],axis=1)
    prefix=mx.cumsum(e[:,:,:-1],axis=2)
    z=mx.zeros_like(prefix[:,:1])
    view=prefix[:,1:] if arm=='now' else prefix[:,:-1]
    return mx.concatenate([past,mx.concatenate([z,view],axis=1)],axis=2)

class Matched(Net):
    def __init__(self,books,cfg):
        super().__init__(books,cfg)
        assertf(self.cross and not self.partial and cfg['arm'] in ARMS,'Invalid branch')
        self.arm=cfg['arm']

    def __call__(self,c):
        b,t,k=c.shape
        e=self.embedding[mx.arange(k)[None,None,:],c]
        f=self.drop(mx.sum(e,axis=2))
        x=mx.concatenate([mx.broadcast_to(self.start,(b,1,self.d)),f[:,:-1]],axis=1)
        for layer in self.layers:x=layer(x)
        for block in self.blocks:x=block(x,self._mask)
        y=self.head(rms(x).reshape(1,b*t,self.d))
        add=features(e,self.arm).reshape(b*t,k,self.d).transpose(1,0,2)
        y=y+self.prefix(add)
        for layer in self.depth:y=layer(y)
        return self.out(rms(y))

def canon(tensors):
    h=hashlib.sha256()
    for key,v in sorted(tree_flatten(tensors)):
        x=np.array(v)
        h.update(encode([key,x.shape,str(x.dtype)]))
        h.update(x.tobytes())
    return h.hexdigest()

def newnet(books,cfg):
    mx.random.seed(cfg['seed'])
    net=Matched(books,cfg)
    mx.eval(net.parameters())
    return net

def perturb(k):
    books=np.load(WORK/(k+'-books.npy'))
    initial=[]
    a=np.random.default_rng(91).integers(0,1024,(1,16,K[k]),dtype='i')
    for arm in ARMS:
        cfg=recipe(k,3100,arm)
        cfg.update(seq=16,context=16)
        net=newnet(books,cfg)
        initial.append(canon(net.parameters()))
        net.eval()
        def logits(x):return np.array(net(mx.array(x))).transpose(1,0,2)
        base=logits(a)
        for t,j in [(0,0),(1,0),(8,K[k]//2),(14,K[k]-1)]:
            b=a.copy()
            b[0,t,j]^=701
            changed=np.any(base!=logits(b),axis=2)
            assertf(not changed[:t].any() and not changed[t,:j+1].any(),(k,arm,t,j,'self leak'))
            assertf(changed[t,j+1:].any()==(arm=='now' and t>0 and j+1<K[k]),(k,arm,t,j,'routing'))
            assertf(changed[t+1].any(),(k,arm,t,j,'missing past'))
        m=features(mx.array(a[...,None].astype('f')),arm)
        for t in range(16):
            for j in range(K[k]):
                v=0 if not t else a[0,t-1].sum() if not j else a[0,t-(arm=='lag'),:j].sum()
                assertf(float(m[0,t,j,0])==v,(k,arm,t,j,'feature'))
    assertf(len(set(initial))==1,'Initialization mismatch')
    print('Finite perturbation and route checks passed',k,initial[0])

def inputs(k,small=False,custom=None):
    if custom is not None:
        def customset(group):
            paths=sorted((custom/group).glob('*.'+SUFF[k]))
            return [separate(p.read_bytes())[1].astype('i') for p in paths],paths
        (train,tp),(dev,vp)=[customset(g) for g in ('train','dev')]
        manifest=hashes(tp+vp,custom)
        assertf(len(manifest) and len(set(manifest.values()))==len(manifest),'Duplicate inputs')
    else:
        train,tp=read_set(k,['train'],3 if small else None)
        dev,vp=read_set(k,['dev'],2 if small else None)
        manifest=hashes(tp+vp,TOKENS)
        if not small:
            assertf(manifest==read(ADJ/(RECIPES[k]+'-files.json')),'Unexpected fitting material')
    assertf(train and dev and set(tp).isdisjoint(vp),'Empty or overlapping splits')
    return train,dev,manifest

def pack_model(cfg,root):
    ex.WORK=root
    blob=ex.build(cfg['name'])
    index=KINDS.index(cfg['kind'])
    assertf(blob[:6]==b'RVQP'+bytes([1,8+index]) and blob[7]==1,'Exporter mismatch')
    blob[5]=20+index+3*ARMS.index(cfg['arm'])
    dst=root/'models'/(cfg['name']+'.rvq')
    put(dst,blob)
    return dst

def shorthand(cfg):
    cfg.update(batch=2,seq=16,context=16,steps=16,interval=8,valid_batches=2)
    return cfg

def fit(cfg,root,materials,precommit,short=False):
    d=root/'fit'/cfg['name']
    complete=d/'done.json'
    k=cfg['kind']
    train,dev,manifest=materials
    if complete.exists():
        meta=read(complete)
        assertf(meta['lock']==precommit and meta['inputs']==digest(manifest),'Stale checkpoint')
        assertf(meta['recipe']==digest(cfg),'Changed recipe')
        assertf(hashes([root/p for p in meta['files']],root)==meta['files'],'Damaged fit')
        print(at(),'Reusing',cfg['name'],flush=True)
        return meta
    if d.exists():
        archive=root/'interrupted'/f'{d.name}-{time.time_ns()}'
        archive.parent.mkdir(parents=True,exist_ok=True)
        d.rename(archive)
    d.mkdir(parents=True)
    steps,batch,seq=cfg['steps'],cfg['batch'],cfg['seq']
    data,idx=sample_pool(train,seq)
    vdata,vi=sample_pool(dev,seq)
    n=cfg['valid_batches']
    probe=vdata[np.random.default_rng(3377).choice(vi,size=(n,batch,1))+np.arange(seq)]
    rng=np.random.default_rng(cfg['seed'])
    books=np.load(WORK/(k+'-books.npy'))
    net=newnet(books,cfg)
    count=int(sum(v.size for _,v in tree_flatten(net.trainable_parameters())))
    got=dict(params=count,ntrain=len(train),nvalid=len(dev),frames=len(data))
    if not short:assertf(all(got[q]==cfg[q] for q in got),'Training budget mismatch')
    meta=dict(name=cfg['name'],lock=precommit,recipe=digest(cfg),inputs=digest(manifest),
              init=canon(net.parameters()),probe=hashb(probe.tobytes()),params=count,
              device=str(mx.default_device()),started=at(),steps=steps)
    save(d/'config.json',dict(cfg,**got))
    save(d/'files.json',manifest)
    save(d/'start.json',meta)
    print(at(),'Start',cfg['name'],count,steps,meta['init'],flush=True)
    offsets=hashlib.sha256()
    lr=cfg['lr']
    warm=min(200,steps//8)
    sched=optim.join_schedules([optim.linear_schedule(lr*.07,lr,warm),
                                  optim.cosine_decay(lr,steps-warm,lr*.08)],[warm])
    opt=optim.AdamW(learning_rate=sched,betas=[0.9,0.97],weight_decay=cfg['wd'])
    grad=nn.value_and_grad(net,criterion)
    state=[net.state,opt.state,mx.random.state]
    @partial(mx.compile,inputs=state,outputs=state)
    def step(x):
        (loss,levels),grads=grad(net,x)
        grads,_=optim.clip_grad_norm(grads,1.0)
        opt.update(net,grads)
        return loss,levels
    @partial(mx.compile,inputs=net.state)
    def validate(x):
        return criterion(net,x)[1]
    start=time.monotonic()
    losses=[]
    with (d/'history.jsonl').open('x') as log:
        for i in range(1,steps+1):
            off=rng.choice(idx,size=(batch,1))
            offsets.update(off.astype('<i4').tobytes())
            loss,levels=step(mx.array(data[off+np.arange(seq)]))
            mx.eval(state,loss,levels)
            losses.append(float(loss))
            if i%cfg['interval']==0 or i in (1,10,50,steps):
                net.eval()
                v=np.array(mx.mean(mx.stack([validate(mx.array(x)) for x in probe]),0))
                net.train()
                rec=dict(step=i,train=float(np.mean(losses)),valid=float(v.mean()),levels=v.tolist(),
                         elapsed=time.monotonic()-start,offsets=offsets.hexdigest(),mlx=canon(mx.random.state))
                print(json.dumps(rec,sort_keys=True,allow_nan=False),file=log,flush=True)
                print(at(),cfg['name'],i,round(rec['train'],4),round(rec['valid'],4),
                      round(rec['elapsed'],1),'s',flush=True)
                losses=[]
    # The exporter expects best.npz. This file always contains the terminal step.
    np.savez(d/'best.npz',**{q:np.asarray(v) for q,v in tree_flatten(net.parameters())})
    model=pack_model(cfg,root)
    files=hashes([d/'config.json',d/'history.jsonl',d/'files.json',d/'start.json',d/'best.npz',model],root)
    meta.update(ended=at(),elapsed=rec['elapsed'],offsets=offsets.hexdigest(),
                mlx=rec['mlx'],export_bytes=model.stat().st_size,export=sha(model),
                terminal=canon(net.parameters()),valid=rec['valid'],files=files)
    save(complete,meta)
    print(at(),'Done',cfg['name'],meta['export'],flush=True)
    return meta
def audit_pair(root,k,s):
    folders=[root/'fit'/name(k,s,a) for a in ARMS]
    metas=[read(d/'done.json') for d in folders]
    for field in ('params','lock','probe','inputs','init','steps','offsets','mlx','export_bytes'):
        assertf(metas[0][field]==metas[1][field],(k,s,field,'pair mismatch'))
    c,d=[read(p/'config.json') for p in folders]
    assertf({q for q in c if c[q]!=d[q]}=={'name','arm'},'Pair mismatch')
    histories=[[json.loads(x) for x in (p/'history.jsonl').read_text().splitlines()] for p in folders]
    trace=[[{q:z[q] for q in ('mlx','offsets','step')} for z in obs] for obs in histories]
    assertf(trace[0]==trace[1] and trace[0][-1]['step']==c['steps'],'Randomness or schedule mismatch')
    assertf(metas[0]['terminal']!=metas[1]['terminal'],'Inactive treatment')
    print(at(),'Verified pair',k,s,digest(trace[0]),flush=True)
    return [dict(codec=k,seed=s,arm=a,checkpoints=digest(trace[0]),
             **{q:m[q] for q in m if q!='files'}) for m,a in zip(metas,ARMS)]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['check','seal','train','audit','own'])
    parser.add_argument('--inputs',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--codec',choices=KINDS,nargs='+',default=KINDS)
    parser.add_argument('--cpu',action='store_true')
    args=parser.parse_args()
    if args.cpu:mx.set_default_device(mx.cpu)
    mode=args.command
    short=mode in ['check','own']
    if mode=='seal':
        for k in KINDS:inputs(k)
        print('Training seal',freeze(TSEAL,seal_items()))
        return
    if short:
        if mode=='own':
            assertf(args.inputs and args.out,'Supply --inputs and --out')
            root=args.out.resolve()
            assertf(root!=X,'Use a separate directory')
        else:root=X/'training-smoke'/str(time.time_ns())
        jobs=[(k,3100,a) for k in args.codec for a in ARMS]
        stamp=digest(dict(code=hashes([CODE/'training.py',BASE/'train.py',BASE/'export.py']),
                          books={k:sha(WORK/(k+'-books.npy')) for k in args.codec}))
    else:
        assertf(seal_items()==read(TSEAL),'Invalid or missing training seal')
        jobs=list(schedule())
        stamp=sha(TSEAL)
        root=X
    with lock('training',root):
        print(at(),'Root',root,'device',mx.default_device(),flush=True)
        rows=[]
        cache={}
        for i,(k,s,a) in enumerate(jobs):
            if mode!='audit':
                if k not in cache:
                    if short:perturb(k)
                    cache[k]=inputs(k,small=short,custom=(args.inputs if mode=='own' else None))
                cfg=recipe(k,s,a)
                fit(shorthand(cfg) if short else cfg,root,cache[k],stamp,short)
            else:
                m=read(root/'fit'/name(k,s,a)/'done.json')
                assertf(m['lock']==stamp and m['recipe']==digest(recipe(k,s,a)),'Recipe')
                assertf(hashes([root/p for p in m['files']],root)==m['files'],'Output changed')
                assertf(m['inputs']==digest(read(ADJ/(RECIPES[k]+'-files.json'))),'Provenance')
            if i%2==1:
                rows+=audit_pair(root,k,s)
                writerows(root/'training-progress.csv',rows)
        target=(root/'summary.csv') if short else (RESULT/'training.csv')
        print('Verified exports',len(rows),writerows(target,rows),target,flush=True)

if __name__=='__main__':main()
