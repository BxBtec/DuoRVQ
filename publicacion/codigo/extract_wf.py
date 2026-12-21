"""Recreate the immutable codec inputs. All model inference is CPU-only."""
from common_wf import *
from cohort import COHORTS,FOLDERS,AUDIT,selected,source_rows,prior_rows,write_locked
from paths_lab import QUARANTINE,DATA
from streams import inspect
import tokens
import argparse,multiprocessing as mp
from collections import Counter

def input_jobs(target):
    if target=='fit':
        tr,audit=prior_rows()
        pairs=[(r,audit[r['id']]['pcm_sha256']) for r in tr
               if r['split'] in ('train','dev') and r['id'] in audit and r['id'] not in QUARANTINE]
        assertf(Counter(z[0]['split'] for z in pairs)=={'train':525,'dev':32},'Fitting roster')
        return pairs
    if target=='transfer':
        from transfer import transfer_inputs
        source=transfer_inputs()
        planned=readcsv(AUDIT/'transfer.csv')
    else:
        source=source_rows(target)
        planned=selected(target)
    checks={r['id']:r for r in planned}
    assertf(len(planned)==len(source)==len(checks),target)
    for r in source:
        assertf(r['split']==FOLDERS.get(target,'transfer') and checks[r['id']]['sha256']==r['sha256'],r['id'])
    return [(r,checks[r['id']]['pcm']) for r in source]

def check(row,expected,k):
    p=TOKENS/row['split']/(row['id']+'.'+SUFF[k])
    q=read(p.with_suffix(p.suffix+'.json'))
    assertf(q['id']==row['id'] and q['codec']==k and sha(p)==q['encoded_hash'] and
            p.stat().st_size==q['bytes'] and q['pcm_hash']==expected and int(q['frames'])==8640000,p)
    spec=inspect(p.read_bytes())
    assertf(spec.length==q['bytes'] and spec.samples==8640000 and spec.kind==k and spec.levels==K[k],p)
    return dict(split=row['split'],id=row['id'],source=row['sha256'],clip=expected,codec=k,
          levels=spec.levels,rows=spec.rows,fixed_bytes=spec.length,container=q['encoded_hash'])
def main():
    p=argparse.ArgumentParser()
    p.add_argument('target',choices=[*COHORTS,'fit','transfer'])
    p.add_argument('codec',choices=KINDS)
    p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    k=a.codec
    with lock('extract-'+a.target+'-'+k):
        inputs=input_jobs(a.target)
        pending=[]
        for r,clip in inputs:
            path=TOKENS/r['split']/(r['id']+'.'+SUFF[k])
            if path.exists() and path.with_suffix(path.suffix+'.json').exists():
                check(r,clip,k)
            else:
                assertf(not a.check,('Missing input',path))
                assertf(sha(DATA/r['path'])==r['sha256'],r['id'])
                pending.append((r,k))
        print(at(),a.target,k,'new',len(pending),'reused',len(inputs)-len(pending),flush=True)
        if pending:
            if a.jobs==1:
                tokens.init(k)
                for task in pending:tokens.run(task)
            else:
                with mp.get_context('spawn').Pool(a.jobs,initializer=tokens.init,initargs=(k,)) as pool:
                    pool.map(tokens.run,pending,chunksize=1)
        out=[check(r,c,k) for r,c in inputs]
        if a.target=='fit':
            expected=read(PROTO/'ajuste'/({'ec':'ec128','ss':'ss128','mn':'mn96'}[k]+'-files.json'))
            assertf({r['split']+'/'+r['id']+'.'+SUFF[k]:r['container'] for r in out}==expected,
                    'Training representations differ from sealed run. Compare runtime and numerical stack.')
        print(at(),len(out),'verified',write_locked(AUDIT/(a.target+'-'+k+'.csv'),out))
if __name__=='__main__':main()
