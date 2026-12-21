"""Serial P2 replay, resident models and two complete counterbalanced passes."""
import argparse
import gc
import importlib
import os
import time
from pathlib import Path
import mp3_panel as p
from common_wf import assertf, sha, hashb, read, freeze, lock, put, at, writerows

CLOCK = p.RUN/'clock.json'
RECEIPTS = p.RUN/'clocks'
N = 80


def stamp(job):
    return RECEIPTS/f"{job['seq']:03d}.json"


def check(item,job,ref,seal,device):
    p.b.validate(item,job,dict(ref,fixed_f32=ref['f32']),seal,device)


def prior(jobs,refs,seal):
    files=sorted(RECEIPTS.glob('*.json'))
    assertf(len(jobs)==N and files==[stamp(t) for t in jobs[:len(files)]],'Missing or extra clock receipt')
    done=[]
    for t,src in zip(jobs,files):
        entry=read(src)
        check(entry,t,refs[t['id'],t['version']],seal,sha(CLOCK))
        done.append(entry)
    return done


def warm_files(model):
    try:
        return p.b.warm_files()
    except FileNotFoundError:
        import torch, encodec, numpy as np
        from extract_wf import input_jobs
        from tokens import pcm
        dev=read(p.b.PLAN)['spec']['warmup']
        args=next(q for q,h in input_jobs('fit') if q['id']==dev['id'])
        x=pcm(args)
        assertf(hashb(x.tobytes())==dev['clip'],'Warm-up PCM')
        wav=torch.from_numpy(np.array(x.T,dtype='float32',order='C')).div_(32768)
        return (encodec.compress(model,wav,use_lm=False),encodec.compress(model,wav,use_lm=True))


def run(jobs,refs,seal):
    from mp3_measure import toolchain
    env=toolchain()
    assertf(env==read(p.RUN/'environment.json'),'Inconsistent engine or device')
    device=freeze(CLOCK,dict(environment=sha(p.RUN/'environment.json'),driver=sha(Path(__file__)),
                             seal=seal,warmup=read(p.b.HERE/'results/warmup.json')))
    done=prior(jobs,refs,seal)
    print(at(),len(done),'of',N,'completed',flush=True)
    if len(done)==N:
        return
    import torch, encodec, recode
    recode.HERE=p.b.LIB.parent
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    assertf(torch.get_num_threads()==torch.get_num_interop_threads()==1 and
            all(os.environ[k]=='1' for k in p.b.THREADS),'Thread budget')
    model=encodec.EncodecModel.encodec_model_48khz().eval()
    model.set_target_bandwidth(6)
    lm=model.get_lm_model()
    assertf(not lm.training and lm.n_q==16 and model.channels==2 and model.frame_rate==150,'EnCodec setup')
    assertf(p.b.inventory(lm)==read(p.b.HERE/'results/models.json'),'Predictor inventory')
    importlib.import_module('encodec.compress').MODELS[model.name]=lambda:model
    model.get_lm_model=lambda:lm
    reader=recode.Codec(p.MUSIC)

    def play(side,blob):
        fixed=reader.unpack(blob) if side=='ec6x' else blob
        return encodec.decompress(fixed)

    def wave(result):
        y,sr=result
        assertf(sr==48000 and tuple(y.shape)==p.b.SHAPE and y.dtype==torch.float32 and
                bool(torch.isfinite(y).all()),'Bad float32 output')
        return hashb(y.contiguous().numpy().tobytes())

    def pair(t):
        row=refs[t['id'],t['version']]
        folder=p.path(t['id'],t['version'])
        data={side:(folder/(side+'.bin')).read_bytes() for side in p.ARMS}
        order=p.ARMS if t['first']=='lm' else p.ARMS[::-1]
        entry=dict(t,plan=seal,device=device,started=at())
        outputs={}
        was=gc.isenabled()
        gc.disable()
        try:
            for side in order:
                blob=data[side]
                w=time.monotonic_ns()
                c=time.process_time_ns()
                y=play(side,blob)
                cpu=time.process_time_ns()-c
                wall=time.monotonic_ns()-w
                outputs[side]=y
                entry[side+'_cpu_ns']=cpu
                entry[side+'_wall_ns']=wall
        finally:
            if was:
                gc.enable()
        entry['ended']=at()
        for side in order:
            entry[side+'_hash']=hashb(data[side])
            entry[side+'_f32']=wave(outputs[side])
        check(entry,t,row,seal,device)
        return entry

    try:
        with torch.inference_mode():
            fixed,official=warm_files(model)
            local=reader.pack(fixed,mode=4519,group=0)
            expected=read(CLOCK)['warmup']
            assertf(dict(reference=hashb(fixed),lm=hashb(official),ec6x=hashb(local))==expected,'Warm-up digests')
            print(at(),'Warming up both readers on the P1 development recording',flush=True)
            assertf(reader.unpack(local)==fixed and wave(play('lm',official))==wave(play('ec6x',local)),
                    'Warm-up reconstruction')
            for t in jobs[len(done):]:
                freeze(stamp(t),pair(t))
                print(at(),'verified',t['seq'],'/',N,t['id'],t['version'],'pass',t['repeat']+1,flush=True)
    finally:
        reader.close()


def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('action',choices=['measure','status','export'])
    args=arg.parse_args()
    rows=p.roster()
    seal=p.plan(rows)
    jobs=p.jobs(rows)
    if args.action=='status' and not CLOCK.exists():
        print('No P2 timing run started.')
        return
    refs={(r['id'],v):p.receipt(r,v,seal) for r in rows for v in p.VERSIONS}
    if args.action=='status':
        records=prior(jobs,refs,seal)
        print('Verified P2 pairs',len(records),'/',N)
        if records:
            print('Last completed',records[-1]['ended'])
        return
    with lock('playback',p.b.RUN), lock('archives',p.RUN):
        if args.action=='measure':
            run(jobs,refs,seal)
        else:
            done=prior(jobs,refs,seal)
            assertf(len(done)==N and read(CLOCK)['driver']==sha(Path(__file__)),'Incomplete or changed run')
            put(p.RUN/'export/clock.json',CLOCK.read_bytes())
            writerows(p.RUN/'export/clocks.csv',done)
            print('All 160 outputs matched. Timing export complete.')


if __name__=='__main__':
    main()
