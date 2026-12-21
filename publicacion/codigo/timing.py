"""Wall and process-CPU measurements of one resident, serial reader."""
from design import *
from engine import Reader,excerpt
from contextlib import ExitStack
import argparse,gc,platform,subprocess
import numpy as np

def cpu_model():
    if sys.platform=='darwin':
        return subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string']).decode().strip()
    return platform.processor() or platform.machine()
def machine():
    return dict(os=platform.platform(),cpu=cpu_model(),machine=platform.machine(),
        python=platform.python_version(),numpy=np.__version__,logical=os.cpu_count(),
        clock=time.get_clock_info('process_time').implementation,reader=sha(BUILD/'codec.so'),
        threads={s:os.environ.get(s) for s in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
                'VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS')})

def bench(reader,b):
    enabled=gc.isenabled()
    gc.disable()
    try:
        wall=time.monotonic_ns()
        start=time.process_time_ns()
        raw=reader.unpack(b)
        cpu=time.process_time_ns()-start
        duration=time.monotonic_ns()-wall
    finally:
        if enabled:gc.enable()
    return raw,cpu,duration

def warm(stack,paths,dev):
    readers={}
    for a in ARMS:
        readers[a]=stack.enter_context(Reader(paths[a]))
        b=readers[a].archive(dev)[0]
        for _ in range(2):
            assertf(bench(readers[a],b)[0]==dev,'Warm-up failed')
    return readers

def block(panel,k,s,readers,sig,device,mode):
    records=[]
    fixed=matrices(panel,k)
    groups=timing_groups(panel)
    for repeat in range(3):
        for i,row in enumerate(groups if not repeat else groups[:12]):
            start=(i+SEEDS.index(s)+repeat)%2
            ident=row['id']
            tag=TIMES/panel/k/f'{s}'/f'{ident}_{repeat}.json'
            arms=ARMS[start:]+ARMS[:start]
            base=dict(cohort=panel,codec=k,id=ident,seed=s,repeat=repeat,rank=i,
                      evaluation=sig,device=device,source=fixed[ident]['container'])
            refs={}
            for a in ARMS:
                p=SCORES/job_id(panel,k,ident,s,a,a)
                refs[a]=read(p.with_suffix('.json'))
                assertf(refs[a]['evaluation']==sig and refs[a]['fixed']==base['source'],p)
            if not tag.is_file():
                assertf(mode=='measure',('Missing timing pair',tag))
                raw=token_path(fixed[ident]).read_bytes()
                inputs={a:(SCORES/job_id(panel,k,ident,s,a,a)).with_suffix('.rvq1').read_bytes() for a in ARMS}
                assertf(hashb(raw)==base['source'] and all(hashb(inputs[a])==refs[a]['archive'] for a in ARMS),tag)
                measurements=[bench(readers[a],inputs[a]) for a in arms]
                assertf(all(x[0]==raw for x in measurements),tag)
                save(tag,[dict(base,arm=a,order=t,archive=refs[a]['archive'],
                       cpu_ns=measurements[t][1],wall_ns=measurements[t][2]) for t,a in enumerate(arms)])
            pair=read(tag)
            assertf(len(pair)==2,tag)
            for j,a in enumerate(arms):
                q=pair[j]
                assertf(q==dict(base,arm=a,order=j,archive=refs[a]['archive'],
                    cpu_ns=q['cpu_ns'],wall_ns=q['wall_ns']) and min(q['cpu_ns'],q['wall_ns'])>0,tag)
            records.extend(pair)
            if mode=='measure' and (i+1)%16==0:print(at(),panel,k,s,i+1,len(groups),'pairs',flush=True)
    return records

def run(mode,panels):
    spec,sig=verify()
    target=score_root()
    hw=machine()
    assertf(set(hw['threads'].values())=={'1'},'A threaded math runtime is active')
    stamp=freeze(TIMES/'device.json',hw)
    save(target/'device.json',hw)
    print(at(),mode,panels,hw,flush=True)
    rows={p:[] for p in panels}
    wall=time.monotonic()
    for n,s in enumerate(SEEDS):
        for k in KINDS[n%3:]+KINDS[:n%3]:
            with ExitStack() as stack:
                if mode=='measure':
                    paths={a:model_path(k,s,a,a) for a in ARMS}
                    dev=excerpt(k,sorted((TOKENS/'dev').glob('*.'+SUFF[k]))[0].read_bytes())
                    readers=warm(stack,paths,dev)
                else:readers={}
                for panel in panels[::(-1 if n%2 else 1)]:
                    rows[panel]+=block(panel,k,s,readers,sig,stamp,mode)
                    print(at(),panel,s,k,len(rows[panel]),'reads',round(time.monotonic()-wall,2),'s',flush=True)
    for panel in panels:
        n=spec['size'][panel]
        assertf(len(rows[panel])==(n+2*min(12,n))*len(SEEDS)*len(KINDS)*len(ARMS),'Missing timing cells')
        print(panel,writerows(target/panel/'timing.csv',rows[panel],sorted(rows[panel][0])),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['measure','audit'])
    p.add_argument('--cohorts',choices=BENCH,nargs='+',default=BENCH)
    args=p.parse_args()
    with ExitStack() as st:
        for label in ('wf-measurement','training','cohorts','acquire-music','jamendo'):
            st.enter_context(lock(label))
        run(args.command,tuple(args.cohorts))
