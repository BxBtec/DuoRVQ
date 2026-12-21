"""Export only the inference graph used by the reader, in deterministic order."""
from paths_lab import WORK, put, sha
import argparse
import json
from pathlib import Path
import struct
import numpy as np

ONE=1<<14
VERSION=1


def quant(a):
    x=np.rint(np.asarray(a,dtype='f8')*ONE)
    if not (np.isfinite(x).all() and np.abs(x).max()<256*ONE):
        raise ValueError('Invalid coefficient')
    return x.astype('<i4').tobytes()


def mat(w,b):
    """Q28 row scale, Q14 bias, signed 8-bit weights."""
    w=w.astype('f8')
    scale=np.maximum(1e-7,np.max(np.abs(w),axis=1)/127)
    q=np.rint(w/scale[:,None])
    if not np.isfinite(q).all() or np.abs(q).max()>127 or scale.max()>0.5:
        raise ValueError('Outside weight range')
    return (np.rint(scale*(1<<28)).astype('<i4').tobytes()
            +quant(b)+q.astype('i1').tobytes())


def table(w):
    """One int8 vector and its Q24 scale for every embedding."""
    shapes=w.shape
    w=w.reshape(-1,shapes[-1]).astype('f8')
    scale=np.maximum(1e-7,np.max(np.abs(w),axis=1)/127)
    if not np.isfinite(w).all() or scale.max()>0.5:
        raise ValueError('Outside embedding range')
    return (np.rint(scale*(1<<24)).astype('<i4').tobytes()
            +np.rint(w/scale[:,None]).astype('i1').tobytes())


def teacher(path=None,cycles=1):
    import torch
    from encodec.modules.transformer import create_sin_embedding
    with np.load((path or WORK)/'teacher.npz') as f:
        v=dict(f)
    pos=create_sin_embedding(torch.arange(150*cycles).reshape(1,-1,1),200).numpy()
    def affine(p):
        return quant(v[p+'.weight'])+quant(v[p+'.bias'])
    def dense(p):
        return mat(v[p+'.weight'],v[p+'.bias'])
    blob=bytearray()
    blob+=table(np.stack([v[f'emb.{k}.weight'] for k in range(4)]))
    blob+=affine('transformer.norm_in')
    blob+=quant(pos)
    for j in range(5):
        pre=f'transformer.layers.{j}.'
        blob+=mat(v[pre+'self_attn.in_proj_weight'],v[pre+'self_attn.in_proj_bias'])
        blob+=dense(pre+'self_attn.out_proj')
        blob+=affine(pre+'norm1')
        blob+=dense(pre+'linear1')
        blob+=dense(pre+'linear2')
        blob+=affine(pre+'norm2')
    for k in range(4):
        blob+=dense(f'linears.{k}')
    return blob


def build(name,encoder=None):
    weight=mat if encoder is None else encoder.mat
    lookup=table if encoder is None else encoder.table
    if name in ('meta8',*(f'base_innov{j}' for j in range(1,8))):
        cfg=dict(kind='metalite',width=0,cross=False,depth=0)
        v={}
    else:
        path=WORK/'fit'/name
        cfg=json.loads((path/'config.json').read_text())
        if cfg['kind']!='metalite':
            with np.load(path/'best.npz') as f:
                v=dict(f)
        if cfg.get('tied'):
            from public_dictionary import build as from_dict
            return from_dict(v,cfg)[0]
    kind={'ec':0,'ss':1,'metalite':2,'correction':3,'mn':6}[cfg['kind']]
    if cfg.get('projection'):
        d=cfg['width']
        gated=int(cfg['projection']=='gated')
        buf=bytearray(struct.pack('<4sBBBBHHH',b'RVQP',VERSION,15,4,gated,d,0,0))
        buf+=teacher()
        for j in range(4):buf+=weight(v['A'][j],np.zeros(d))
        if gated:
            for j in range(3):buf+=weight(v['gate.w'][j],v['gate.b'][j])
        return buf
    if cfg.get('attention'):
        kind={0:8,1:9,6:10}[kind]
    k=16 if kind in (6,10) else 12 if kind in (1,9) else 4
    old=cfg.get('lagged',False)
    levels=3 if kind==3 and not old else k
    lags=cfg.get('lags',[])
    flags=int(cfg['cross'])+2*int(cfg.get('center',False))+4*int(old)
    if cfg.get('delays'):
        shifts=cfg['delays']
        if kind!=8 or len(shifts)!=3 or min(shifts)<0 or max(shifts)>3:
            raise ValueError('Delayed models need three offsets from 0 to 3')
        flags+=sum(value<<(1+2*j) for j,value in enumerate(shifts))
    cycles=cfg.get('cycles',1)
    if kind in (2,3): flags+=8*(cycles-1)
    if name.startswith('base_innov'):
        flags+=32*int(name[-1])
    buf=bytearray(struct.pack('<4sBBBBHHH',b'RVQP',VERSION,kind,k,flags,
                              cfg['width'],len(lags),cfg['depth']))
    buf+=bytes(lags)
    if kind in (2,3):
        buf+=teacher(path if cfg.get('joint') else None,cycles)
    if kind==2:
        return buf
    if kind!=3 or cfg['cross'] or old:
        buf+=lookup(v['embedding'])
    if kind in (0,1,6,8,9,10):
        buf+=quant(v['start'])
        for i in range(len(lags)):
            for name_ in ('expand','reduce'):
                p=f'layers.{i}.{name_}'
                buf+=weight(v[p+'.weight'],v[p+'.bias'])
    if kind>=8:
        heads=cfg['width']//32
        slopes=np.rint(np.linspace(1,8,heads)).astype('u1')
        buf+=struct.pack('<BH',cfg['attention'],cfg['context'])+slopes.tobytes()
        for i in range(cfg['attention']):
            for name_ in ('qkv','proj','up','down'):
                p=f'blocks.{i}.{name_}'
                buf+=weight(v[p+'.weight'],v[p+'.bias'])
    for j in range(levels):
        def block(p):
            return weight(v[p+'.w'][j],v[p+'.b'][j])
        buf+=block('head')
        if cfg['cross']:
            buf+=block('prefix')
        if old:
            buf+=block('past')
        for i in range(cfg['depth']):
            buf+=block(f'depth.{i}.up')
            buf+=block(f'depth.{i}.down')
        buf+=block('out')
    return buf


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('names',nargs='+')
    for name in p.parse_args().names:
        dst=WORK/'models'/(name+'.rvq')
        put(dst,build(name))
        print(dst, dst.stat().st_size,sha(dst))
        if name=='meta8' or name.startswith('base_innov'):continue
        path=WORK/'fit'/name
        cfg=json.loads((path/'config.json').read_text())
        if cfg.get('tied'):
            from public_dictionary import build as from_dict,restore
            with np.load(path/'best.npz') as f:
                raw,src=from_dict(dict(f),cfg)
            if restore(src,np.load(WORK/'ec-books.npy'))!=raw or raw!=dst.read_bytes():
                raise ValueError('Portable model mismatch')
            put(dst.with_suffix('.rvd'),src)
            print(dst.with_suffix('.rvd'),len(src),sha(dst.with_suffix('.rvd')))
