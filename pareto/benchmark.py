"""Reproduce the EC6X vs official LM playback timing. No public audio or weights."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'publicacion/codigo'))
from common_wf import (ROOT, X, CODE, BASE, WORK, RESULT, TOKENS, assertf, read,
    readcsv, at, put, sha, hashb, freeze, lock, digest, writerows, hashes)
from ec6x_data import (PANELS, VALIDATION, OUT, SEAL, MUSIC, LM, EC, BUNDLE,
    BASELINE, SYNTH, X_SIZE, LM_SIZE, check_inputs, filenames, header, fixed)
from ec6x_audit import audit, lineage
import argparse, gc, importlib, importlib.metadata, importlib.util
import os, platform, struct, subprocess, time
from collections import Counter
from datetime import datetime

HERE = ROOT / 'pareto'
PLAN = HERE / 'plan.json'
RUN = X / 'pareto3'
PAIRS = RUN / 'pairs'
LIB = X / 'build/codec.so'
ARMS = ('lm', 'ec6x')
N = 462
DURATION = 180
SHAPE = (2, 48_000 * DURATION)
THREADS = ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'TF_NUM_INTRAOP_THREADS', 'TF_NUM_INTEROP_THREADS']


def jobs(rows):
    """Shuffle independently of the measurements. Within-panel starts are balanced."""
    groups = {panel: sorted([r for r in rows if r['panel'] == panel],
        key=lambda r: hashb(('duorvq/v1/' + r['id']).encode())) for panel in PANELS}
    legacy = {r['id'] for r in readcsv(OUT/'history.csv') if r['ec6x_historical_cpu_s']}
    repeated = {p: {r['id'] for r in sorted(groups[p],
        key=lambda r: hashb(('wf1/cpu/' + r['id']).encode()))[:12]} for p in VALIDATION}
    repeated['historical'] = legacy
    order = []
    for rep, panels in [(0, VALIDATION), (0, ('historical',)), (1, tuple(PANELS)), (2, tuple(PANELS))]:
        batch = []
        for p in panels:
            rank = list(PANELS).index(p)
            selected = [(i, r) for i, r in enumerate(groups[p]) if not rep or r['id'] in repeated[p]]
            assertf(len(selected) == (12 if rep else PANELS[p]), 'Bad selection')
            for j, (i, r) in enumerate(selected):
                d = dict(panel=p, id=r['id'], repeat=rep,
                         first=ARMS[(rank + i + rep) % 2])
                batch.append(((j + .5) / len(selected), (rank + rep) % 4, d))
        for _, _, d in sorted(batch):
            order.append(dict(seq=len(order)+1, **d))
    assertf(len(order)==N and len({(d['id'],d['repeat']) for d in order})==N,'Coverage')
    return order


def spec(rows):
    paths = [HERE/'protocol.md', HERE/'benchmark.py', BASE/'paths_lab.py', BASE/'streams.py',
             BASE/'recode.py', CODE/'common_wf.py', CODE/'ec6x_data.py', CODE/'ec6x_audit.py',
             OUT/'pairs.csv', OUT/'history.csv', OUT/'engines.json', OUT/'provenance.json',
             RESULT/'cohorts/fit-ec.csv']
    warm = next(r for r in readcsv(RESULT/'cohorts/fit-ec.csv') if r['split']=='dev')
    return dict(study='DuoRVQ-P1', storage=SEAL, inputs=hashes(paths),
                schedule=digest(jobs(rows)), warmup=warm, n=N, seconds=DURATION,
                repeats=3, model_sha256=dict(lm=BASELINE, ec6x=BUNDLE, shared= SYNTH),
                bootstrap=dict(draws=50000, seed=20261221, tails=['1/240','239/240']))


def verified_plan(rows):
    q = read(PLAN)
    assertf(q['spec']==spec(rows), 'Locked protocol, inputs or driver changed')
    return sha(PLAN)


def path_for(r, arm):
    if arm=='lm' and r['panel']=='historical':
        old = fixed(r).with_suffix('.lm')
        return old if old.exists() else RUN/'prepared'/(r['id']+'.lm')
    return filenames(r,arm)[0]


def archives(r):
    files = {}
    for arm in ARMS:
        b = path_for(r, arm).read_bytes()
        header(b,arm)
        assertf(hashb(b)==r[arm+'_hash'] and len(b)==int(r[arm+'_bytes']),r['id'])
        files[arm] = b
    return files


def warm_files():
    spec = read(PLAN)['spec']['warmup']
    f = TOKENS/'dev'/(spec['id']+'.ecdc')
    lf = f.with_suffix('.lm')
    if not lf.exists():
        lf = RUN/'prepared'/(spec['id']+'.lm')
    assertf(sha(f)==spec['container'], 'Warm-up fixed archive')
    return f.read_bytes(), lf.read_bytes()


def prepare(rows):
    """Build missing LM archives on authorized inputs, outside the stopwatch."""
    from extract_wf import input_jobs
    from tokens import pcm
    import numpy as np
    check_inputs()
    import torch, encodec
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    base=encodec.EncodecModel.encodec_model_48khz().eval()
    base.set_target_bandwidth(6)
    lm=base.get_lm_model()
    base.get_lm_model=lambda:lm
    for panel in ('fit', 'historical'):
        todo = [read(PLAN)['spec']['warmup']] if panel=='fit' else [r for r in rows if r['panel']==panel]
        src = None
        for r in todo:
            ident=r['id']
            original = TOKENS/('dev' if panel=='fit' else 'test')/(ident+'.lm')
            f=original if original.exists() else RUN/'prepared'/(ident+'.lm')
            if not f.exists():
                if src is None: src={s['id']:(s,h) for s,h in input_jobs(panel)}
                s,h=src[ident]
                a=pcm(s)
                assertf(hashb(a.tobytes())==h==r.get('pcm',r.get('clip')),ident)
                x=torch.from_numpy(np.array(a.T, dtype='float32',order='C')).div_(32768)
                with torch.inference_mode():
                    b=encodec.compress(base,x,use_lm=True)
                if panel!='fit': assertf(hashb(b)==r['lm_hash'],ident)
                put(f,b)
                print('Prepared',ident,flush=True)
            if panel!='fit': assertf(sha(f)==r['lm_hash'],ident)
    print('Historical and warm-up LM archives available.')


def preflight(rows):
    check_inputs()
    warm_files()
    for r in rows: archives(r)
    assertf(LIB.is_file(),'Build the reader with make dentro-lector')
    pkg=Path(importlib.util.find_spec('encodec').origin).parent
    for p,h in read(OUT/'engines.json')['meta']['code'].items():
        assertf(sha(pkg/p)==h,p)
    assertf(importlib.metadata.version('encodec')=='0.1.1','Expected encodec 0.1.1')
    print('Checked 732 full archives, models, source code and warm-up inputs.',flush=True)


def device():
    brand=os.environ.get('CPU_LABEL')
    if not brand and sys.platform=='darwin':
        q=subprocess.run(['sysctl','-n','machdep.cpu.brand_string'],text=True,capture_output=True)
        if not q.returncode: brand=q.stdout.strip()
    return dict(cpu=brand or platform.processor() or platform.machine(),
        machine=platform.machine(), system=platform.platform(), logical_cpus=os.cpu_count(),
        python=platform.python_version(), packages={k:importlib.metadata.version(k) for k in
        ['torch','encodec','torchaudio','numpy','scipy','soundfile']},
        device='cpu', threads={k:os.environ[k] for k in THREADS}, intra_op=1, inter_op=1,
        timers={k:time.get_clock_info(k).implementation for k in ('process_time','monotonic')},
        reader=sha(LIB), plan=sha(PLAN))


def inventory(lm):
    """The four-head case is an accounting sensitivity, never a decoder substitute."""
    model=lm.state_dict()
    assertf(set(model)==set(dict(lm.named_parameters())), 'Unexpected LM state')
    tensors=[]
    for name,t in model.items():
        parts=name.split('.')
        assertf(parts[0] in ('transformer','emb','linears') and str(t.dtype)=='torch.float32',name)
        used=parts[0]=='transformer' or int(parts[1])<4
        tensors.append(dict(key=name,shape=list(t.shape),numel=t.numel(),dtype='float32',active=used))
    full=sum(t['numel'] for t in tensors)
    active=sum(t['numel'] for t in tensors if t['active'])
    blob=MUSIC.read_bytes()
    a=struct.unpack_from('<I',blob,14)[0]
    b=struct.unpack_from('<I',blob,18+a)[0]
    models=lineage()['models']
    cfg=models['final_pair320']['config']
    assertf(22+a+b==len(blob) and [hashb(blob[18:18+a]),hashb(blob[22+a:])]==cfg['sha'],'Expert split')
    experts=[dict(key=n,bytes=s,numel=models[n]['config']['params'],sha256=h)
             for n,s,h in zip(cfg['experts'],(a,b),cfg['sha'],strict=True)]
    return dict(shared_bytes=EC.stat().st_size,lm_bytes=LM.stat().st_size,ec6x_bytes=MUSIC.stat().st_size,
        lm_parameters=full,lm_four_parameters=active,lm_four_fp32_bytes=active*4,
        ec6x_parameters=sum(e['numel'] for e in experts),lm_tensors=tensors,ec6x_experts=experts,
        ec6x_header_bytes=22,lm_heads=len(lm.emb),used_heads=4)


def validate(record, task, r, plan, cpu):
    assertf(all(record[k]==v for k,v in task.items()),('Unexpected order',task))
    assertf(record['plan']==plan and record['device']==cpu, 'Run identity')
    for arm in ARMS:
        assertf(record[arm+'_hash']==r[arm+'_hash'] and
                record[arm+'_f32']==r['fixed_f32']==r['lm_f32'],('Wrong output',task))
        for k in ('cpu','wall'):
            t=record[arm+'_'+k+'_ns']
            assertf(type(t) is int and t>0,('Invalid clock',task))
    assertf(datetime.fromisoformat(record['ended'])>=datetime.fromisoformat(record['started']),task)


def tag(task):
    return PAIRS/('%04d.json'%task['seq'])


def cached(rows):
    plan=verified_plan(rows)
    tasks=jobs(rows)
    index={r['id']:r for r in rows}
    stored=sorted(PAIRS.glob('*.json'))
    assertf(stored==[tag(t) for t in tasks[:len(stored)]],'Incomplete or duplicate sequence')
    if not stored: return []
    cpu=sha(RUN/'device.json')
    valid=[]
    for f,t in zip(stored,tasks):
        item=read(f)
        validate(item,t,index[t['id']],plan,cpu)
        valid.append(item)
    return valid


def run(rows):
    index={r['id']:r for r in rows}
    plan=verified_plan(rows)
    preflight(rows)
    dev=device()
    cpu=freeze(RUN/'device.json',dev)
    seq=jobs(rows)
    done=cached(rows)
    print(at(),len(done),'/',len(seq),'completed pairs',flush=True)
    if len(done)==len(seq):return
    import torch, encodec, recode
    recode.HERE=LIB.parent
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    assertf(torch.get_num_threads()==torch.get_num_interop_threads()==1 and
            all(os.environ[k]=='1' for k in THREADS),'Thread budget')
    base=encodec.EncodecModel.encodec_model_48khz().eval()
    base.set_target_bandwidth(6)
    lm=base.get_lm_model()
    assertf(not lm.training and lm.n_q==16 and base.channels==2 and base.frame_rate==150,'EnCodec model')
    freeze(RUN/'models.json', inventory(lm))
    importlib.import_module('encodec.compress').MODELS[base.name]=lambda:base
    base.get_lm_model=lambda:lm
    reader=recode.Codec(MUSIC)
    def play(side, archive):
        raw=reader.unpack(archive) if side=='ec6x' else archive
        return encodec.decompress(raw)
    def check(output):
        y,sr=output
        assertf(sr==48000 and tuple(y.shape)==SHAPE and y.dtype==torch.float32 and
                bool(torch.isfinite(y).all()),'Invalid output')
        return hashb(y.contiguous().numpy().tobytes())
    def pair(t,r,data):
        order=ARMS if t['first']=='lm' else ARMS[::-1]
        record=dict(**t,plan=plan,device=cpu,started=at())
        results={}
        was=gc.isenabled()
        gc.disable()
        try:
            for side in order:
                payload=data[side]
                w=time.monotonic_ns()
                c=time.process_time_ns()
                out=play(side,payload)
                elapsed_cpu=time.process_time_ns()-c
                elapsed_wall=time.monotonic_ns()-w
                results[side]=out
                record[side+'_cpu_ns']=elapsed_cpu
                record[side+'_wall_ns']=elapsed_wall
        finally:
            if was: gc.enable()
        record['ended']=at()
        for side in ARMS:
            record[side+'_hash']=hashb(data[side])
            record[side+'_f32']=check(results[side])
        validate(record,t,r,plan,cpu)
        return record
    try:
        with torch.inference_mode():
            raw,official=warm_files()
            local=reader.pack(raw,mode=4519,group=0)
            print(at(),'warming up both decoders on development only',flush=True)
            assertf(reader.unpack(local)==raw and check(play('lm',official))==check(play('ec6x',local)), 'Warm-up')
            freeze(RUN/'warmup.json',dict(lm=hashb(official),ec6x=hashb(local),reference=hashb(raw)))
            for t in seq[len(done):]:
                r=index[t['id']]
                data=archives(r)
                record=pair(t,r,data)
                freeze(tag(t),record)
                print(at(),'pair',t['seq'],'/',N,t['panel'],t['id'],'pass',1+t['repeat'],'verified',flush=True)
    finally:
        reader.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action', choices=['preflight','prepare','measure','status','export'])
    a=p.parse_args()
    rows=audit()
    verified_plan(rows)
    if a.action=='status':
        done=cached(rows)
        print(len(done),'/',N,'verified pairs.',Counter(t['panel'] for t in done))
        if done: print('Last verified',done[-1]['ended'])
        return
    with lock('playback',RUN):
        if a.action=='preflight': preflight(rows)
        if a.action=='prepare': prepare(rows)
        if a.action=='measure': run(rows)
        if a.action=='export':
            done=cached(rows)
            assertf(len(done)==N, 'Incomplete playback study')
            dst=RUN/'export'
            for name in ['models.json','device.json','warmup.json']:
                put(dst/name,(RUN/name).read_bytes())
            writerows(dst/'timings.csv',done)
            print('Verified and exported to',dst)


if __name__=='__main__':
    main()
