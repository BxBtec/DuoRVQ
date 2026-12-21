"""Freeze original music codec bitstreams. No training or tuning in this step."""
from paths_lab import WORK, ROOT, TOKENS, OLD, DATA, put, sha
import argparse
import csv
import hashlib
import json
import math
import time
import struct
import multiprocessing as mp
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

RATE = 48000
HIST = ('fishin','choice','brahms','sweetwaltz','pistachio','goldberg','lucky','nin4','nin7')


def get_cases(split,*,include_mono=False):
    if split in ('original','long'):
        return [dict(split=split, id=k, path=str(OLD / 'in' / (k+'.wav'))) for k in HIST]
    if split == 'local':
        return [dict(split=split, id=p.stem, path=str(p)) for p in
                sorted((ROOT/'laboratorio/datos').glob('*/*')) if p.suffix in ('.flac','.wav')]
    with (WORK/'split.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['split']==split]
    seen=set()
    distinct=[]
    for r in rows:
        path=DATA/r['path']
        if not include_mono and path.is_file() and sf.info(path).channels!=2:
            # Technical exclusion prespecified in the protocol. Never replace.
            print('Excluded non-stereo source',split,r['id'],flush=True)
            continue
        if r['sha256'] not in seen:
            distinct.append(r)
        elif split!='train':
            raise ValueError('Duplicate outside the training set')
        seen.add(r['sha256'])
    return distinct


def pcm(r):
    if r['split']=='original':
        a, sr = sf.read(r['path'],dtype='int16')
        assert sr==RATE and a.shape==(8*RATE,2)
        return a
    if r['split']=='long':
        path=next((OLD/'src').glob(r['id']+'.*'))
    elif r['split']=='local':
        path=Path(r['path'])
    else:
        path=DATA/r['path']
        if sha(path)!=r['sha256']:
            raise ValueError(f'Source hash mismatch: {path}')
    with sf.SoundFile(path) as audio:
        sr = audio.samplerate
        if audio.channels != 2:
            raise ValueError(f'Expected stereo: {path}')
        n = min(len(audio), int(r.get('seconds', 99999))*sr)
        audio.seek((len(audio)-n)//2)
        a = audio.read(n, dtype='float32',always_2d=True)
    if sr != RATE:
        g=math.gcd(sr,RATE)
        a=resample_poly(a,RATE//g,sr//g,axis=0)
    a *= min(1.0, 0.88 / (abs(a).max() + 1e-12))
    return np.rint(a*32768).astype('<i2')


def init(codec):
    global model, torch, enc, q
    if codec=='ec':
        import torch
        from encodec import EncodecModel
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        model=EncodecModel.encodec_model_48khz().eval()
        model.set_target_bandwidth(6)
        assert (model.segment_length,model.segment_stride,model.frame_rate)==(48000,47520,150)
    elif codec=='mn':
        import moss
        enc=moss.setup('encode')
    else:
        from absl import logging
        logging.set_verbosity(logging.ERROR)
        import tensorflow as tf
        enc=tf.saved_model.load(str(WORK/'ss/encoder'))
        q=tf.saved_model.load(str(WORK/'ss/quantizer'))


def ec_bytes(a):
    from encodec import compress
    x=torch.from_numpy(np.array(a.T,dtype='float32',order='C')).div_(32768)
    with torch.inference_mode():
        return compress(model,x,use_lm=False)


def ss_bytes(a):
    # Exactly one continuous inference call per sample. For long audio, split
    # only the quantizer (independent nearest neighbours at each position).
    if len(a)%1920:
        raise ValueError('SS10 needs an integer number of 40 ms frames')
    emb=enc(a[None].astype('f')/32768)
    blocks=[]
    for off in range(0,int(emb.shape[1]),250):
        t,_=q.inference_encoding_with_tf_function(emb[:,off:off+250],num_quantizers=12)
        blocks.append(t.numpy()[:,0,:].T)
    t=np.concatenate(blocks,axis=0)
    if t.shape!=(len(a)//1920,12) or not 0<=t.min()<=t.max()<1024:
        raise ValueError(t.shape)
    return struct.pack('<4sIH',b'SS10',*t.shape)+np.packbits(t.reshape(-1,1)>>np.arange(9,-1,-1)&1).tobytes()


def run(args):
    r,codec=args
    start=time.monotonic()
    folder=TOKENS/r['split']
    path=folder/(r['id']+'.'+{'ec':'ecdc','ss':'ss','mn':'mn'}[codec])
    side=path.with_suffix(path.suffix+'.json')
    if path.exists() and side.exists() and sha(path)==json.loads(side.read_text())['encoded_hash']:
        return
    a=pcm(r)
    if codec=='ss':
        a=a[:(len(a)//1920)*1920]
    if codec=='mn':
        import moss
        a=a[:len(a)//moss.T*moss.T]
        b=moss.encode(enc,a)
    else:
        b=(ec_bytes if codec=='ec' else ss_bytes)(a)
    put(path,b)
    info={'id':r['id'],'codec':codec,'frames':len(a),'pcm_hash':hashlib.sha256(a.tobytes()).hexdigest(),
          'encoded_hash':sha(path),'bytes':len(b)}
    put(side,json.dumps(info,sort_keys=True).encode())
    print(r['split'],r['id'],codec,len(a)/RATE,len(b),round(time.monotonic()-start,2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('codec',choices=('ec','ss','mn'))
    p.add_argument('splits',nargs='+')
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--limit',type=int)
    p.add_argument('--available',action='store_true')
    opt=p.parse_args()
    rows=[(r,opt.codec) for s in opt.splits for r in get_cases(s)[:opt.limit]]
    if opt.available:
        rows=[(r,c) for r,c in rows if (DATA/r['path']).is_file()]
    if not rows:
        p.error('No files matched')
    if opt.jobs<=1:
        init(opt.codec)
        for item in rows:
            run(item)
    else:
        with mp.get_context('spawn').Pool(opt.jobs,initializer=init,initargs=(opt.codec,)) as pool:
            pool.map(run,rows,chunksize=1)
