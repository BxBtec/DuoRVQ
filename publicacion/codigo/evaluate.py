"""Independent full-archive measurements, resumable at a single archive."""
from design import *
from engine import Reader,cli
import argparse,tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

def collect(task,models,signature,operation):
    panel,k,ident,s,arm,used,fixed=task
    key=job_id(panel,k,ident,s,arm,used)
    p=SCORES/key
    receipt=p.with_suffix('.json')
    dest=p.with_suffix('.rvq1')
    model=model_path(k,s,arm,used)
    expected=models[f'{k}_{s}_{arm}_{used}']
    stable=dict(cohort=panel,codec=k,id=ident,seed=s,train=arm,route=used,
                frames=int(fixed['rows']),levels=K[k],seconds=EXCERPT,group=0,mode=MODE,
                pcm=fixed['clip'],fixed=fixed['container'],fixed_bytes=int(fixed['fixed_bytes']),
                model=expected['sha256'],model_bytes=expected['size'],evaluation=signature)
    if not receipt.exists():
        assertf(operation=='measure',('Unfinished',key))
        raw=token_path(fixed).read_bytes()
        assertf(hashb(raw)==stable['fixed'] and sha(model)==stable['model'],key)
        with Reader(model) as obj:
            stream,stats,payload=obj.archive(raw)
        if dest.is_file():assertf(dest.read_bytes()==stream,('Incomplete archive changed',key))
        else:put(dest,stream)
        with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
            restored=cli(model,dest,Path(tmp)/'restored')
        assertf(raw==restored and len(stream)==dest.stat().st_size,('Exact read failed',key))
        proof=dict(stable,bytes=len(stream),payload=payload,framing=len(stream)-payload,
                   archive=sha(dest),decoded=hashb(restored),ideal_bits=float(stats.sum()),
                   per_level=stats.tolist(),individual=1)
        save(receipt,proof)
    proof=read(receipt)
    assertf(all(proof[q]==v for q,v in stable.items()),('Stale receipt',key))
    assertf(sha(dest)==proof['archive'] and dest.stat().st_size==proof['bytes'] and
            proof['framing']+proof['payload']==proof['bytes'] and proof['individual']==1 and
            proof['decoded']==proof['fixed'] and len(proof['per_level'])==K[k] and
            abs(sum(proof['per_level'])-proof['ideal_bits'])<1.e-6,('Verification failed',key))
    if operation=='reread':
        with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
            restored=cli(model,dest,Path(tmp)/'restored')
        assertf(restored==token_path(fixed).read_bytes() and hashb(restored)==proof['fixed'],key)
    return proof

def table(panel,proofs):
    rows=[]
    levels=[]
    seen={}
    side={}
    for obj in proofs:
        q=obj.copy()
        key=(q['id'],q['codec'],q['seed'],q['train'])
        b=q.pop('per_level')
        first=seen.setdefault(key,b[0])
        assertf(first==b[0],('Switched first-level cost',key))
        common=side.setdefault(key[:2],q['framing'])
        assertf(common==q['framing'],('Different side information',key))
        ix={a:q[a] for a in ['cohort','codec','id','seed','train','route']}
        levels.append(dict(ix,**{f'l{j+1:02d}':b[j] if j<len(b) else '' for j in range(16)}))
        rows.append(dict(q,first_bits=b[0]))
    dest=score_root()/panel
    keys=sorted(rows[0])
    summary=writerows(dest/'files.csv',rows,keys)
    detail=writerows(dest/'levels.csv',levels)
    print(at(),panel,'complete',len(rows),summary,detail,flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['measure','audit','reread'])
    p.add_argument('--cohorts',nargs='+',choices=COHORTS,default=COHORTS)
    p.add_argument('--jobs',type=int,default=6)
    a=p.parse_args()
    with lock('wf-measurement'):
        spec,sig=verify()
        for panel in a.cohorts:
            start=time.monotonic()
            tasks=list(cells(panel))
            n=spec['size'][panel]*len(KINDS)*len(SEEDS)*2*(2 if panel=='external' else 1)
            assertf(len(tasks)==len({q[:6] for q in tasks})==n,'Incomplete design')
            result=[]
            print(at(),a.action,panel,n,'files',a.jobs,'workers',flush=True)
            def one(t):return collect(t,spec['model'],sig,a.action)
            with ThreadPoolExecutor(max_workers=a.jobs) as pool:
                for q in pool.map(one,tasks):
                    result.append(q)
                    if len(result)%64==0:
                        print(at(),panel,len(result),n,round(time.monotonic()-start,1),'s',flush=True)
            table(panel,result)

if __name__=='__main__':main()
