"""Run the released Meta encoder and decoder on WF1 audio, without a substitute LM."""
from common_wf import lock,at
from ec6x_data import *
import argparse,importlib,importlib.metadata,os,time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import numpy as np

def init():
    global torch,encodec,model,observed
    import torch,encodec
    from streams import ec_header, rebuild
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model=encodec.EncodecModel.encodec_model_48khz().eval()
    model.set_target_bandwidth(6)
    lm=model.get_lm_model()
    assertf((model.name,model.segment_length,model.segment_stride,model.frame_rate,model.channels)==
            ('encodec_48khz',48000,47520,150,2) and not lm.training,'EnCodec configuration')
    importlib.import_module('encodec.compress').MODELS[model.name]=lambda:model
    model.get_lm_model=lambda:lm
    # Observe the exact inputs to the released synthesizer on each decompression.
    # Do not substitute the entropy model, code generation, or synthesis.
    original=model.decode
    observed=[]
    def observe(frames):
        values=[]
        side=bytearray(ec_header(8640000))
        for tokens,scale in frames:
            z=tokens[0].T.detach().cpu().numpy()
            assertf(z.shape[1]==4 and z.min()>=0 and z.max()<1024,'Decoded symbol range')
            values.append(z)
            side.extend(struct.pack('!f',scale.item()))
        observed.append(rebuild(bytes(side),np.concatenate(values).astype(np.uint16)))
        return original(frames)
    model.decode=observe

def run_one(item):
    from tokens import pcm
    r,src=item
    ident=r['id']
    start=time.monotonic()
    if filenames(r,'lm')[1].is_file():
        receipt(r,'lm')
        return ident,'checked'
    raw=check_fixed(r).read_bytes()
    print(at(),'begin',r['panel'],ident,os.getpid(),flush=True)
    a=pcm(src)
    assertf(a.shape==(8640000,2) and hashb(a.tobytes())==r['pcm'],ident)
    x=torch.from_numpy(np.array(a.T,dtype='float32',order='C')).div_(32768)
    del a
    def digest(y,sr):
        assertf(sr==48000 and y.shape==x.shape and bool(torch.isfinite(y).all()),ident)
        return hashb(y.contiguous().numpy().tobytes())
    observed.clear()
    with torch.inference_mode():
        assertf(encodec.compress(model,x,use_lm=False)==raw,('Fixed encode',ident))
        baseline=digest(*encodec.decompress(raw))
        assertf(observed==[raw],('Fixed reconstruction',ident))
        print(at(),'fixed verified',ident,flush=True)
        b=encodec.compress(model,x,use_lm=True)
        header(b,'lm')
        print(at(),'official encoded',ident,flush=True)
        trial=digest(*encodec.decompress(b))
    assertf(observed==[raw,raw] and trial==baseline,('LM reconstruction',ident))
    if ident==CONTROL:
        old=read(fixed(r).with_suffix('.lm.json'))
        assertf(hashb(b)==old['lm_sha'] and baseline==old['decoded_f32_sha']
                and b==fixed(r).with_suffix('.lm').read_bytes(),('Historical control',ident))
    commit(r,'lm',b,restored=hashb(observed[1]),fixed_f32=baseline,lm_f32=trial,synthesis=SYNTH)
    print(at(),'verified',r['panel'],ident,'seconds',round(time.monotonic()-start,1),flush=True)
    return ident,'complete'

def run(jobs):
    from extract_wf import input_jobs
    check_inputs()
    assertf(importlib.metadata.version('encodec')=='0.1.1','Use encodec 0.1.1')
    code=Path(importlib.util.find_spec('encodec').origin).parent
    freeze(HOME/'lm-engine.json',dict(seal=SEAL,python=os.sys.version.split()[0],
       packages={p:importlib.metadata.version(p) for p in ['encodec','torch','torchaudio','numpy','scipy','soundfile']},
       code={str(p.relative_to(code)):sha(p) for p in sorted(code.rglob('*.py'))},
       driver=sha(Path(__file__)),shared=sha(CODE/'ec6x_data.py')))
    refs={r['id']:r for r in roster()}
    tasks=[]
    for panel in ('historical',*VALIDATION):
        for q,h in input_jobs(panel):
            if panel=='historical' and q['id']!=CONTROL:continue
            r=refs[q['id']]
            assertf(r['panel']==panel and h==r['pcm'] and q['sha256']==r['source'],q['id'])
            check_fixed(r)
            if filenames(r,'lm')[1].is_file():receipt(r,'lm')
            else:tasks.append((r,q))
    tasks.sort(key=lambda pair:(pair[0]['id']!=CONTROL,hashb(pair[0]['id'].encode())))
    print(at(),'LM pending',len(tasks),'workers',jobs,flush=True)
    if tasks:
        with ProcessPoolExecutor(max_workers=jobs,mp_context=get_context('spawn'),initializer=init) as pool:
            for _ in pool.map(run_one,tasks,chunksize=1):pass
    for r in refs.values():
        if r['panel']!='historical' or r['id']==CONTROL:receipt(r,'lm')
    print(at(),'LM complete, 238 new pairs and 1 historical positive control',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args()
    with lock('meta',HOME):run(a.jobs)
