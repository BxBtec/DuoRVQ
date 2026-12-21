"""Compare independently reconstructed distributions and byte strings."""
from engine import *
from reference_wf import unpack
import argparse
from concurrent.futures import ProcessPoolExecutor

def one(task):
    root,source,k,s,train,used=task
    m=root/'models'/(name(k,s,train)+'.rvq')
    if used!=train:m=swapped(m,root/'swap'/m.name,k,train)
    raw=excerpt(k,source.read_bytes(),250)
    _,x=separate(raw)
    with Reader(m) as code:
        b=code.archive(raw)[0]
        witness=hashb(code.trace(x).astype('<u4').tobytes())
    independent=hashlib.sha256()
    q=unpack(m.read_bytes(),b,independent)
    assertf(witness==independent.hexdigest() and q==raw,(m,'Independent decoding mismatch'))
    return dict(codec=k,seed=s,train=train,route=used,source=hashb(raw),
          model=sha(m),archive=hashb(b),decoded=hashb(q),frames=len(x),symbols=x.size,
          cdfs_cpp=witness,cdfs_numpy=independent.hexdigest(),reference=sha(CODE/'reference_wf.py'))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--seeds',type=int,nargs='+',default=SEEDS)
    p.add_argument('--report',type=Path,default=RESULT/'independent.csv')
    p.add_argument('--root',type=Path,default=X)
    args=p.parse_args()
    tasks=[(args.root,sorted((TOKENS/'dev').glob('*.'+SUFF[k]))[0],k,s,a,u)
                  for k in KINDS for s in args.seeds for a in ARMS for u in ARMS]
    with lock('independent',args.root):
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            records=[]
            for row in pool.map(one,tasks):
                records.append(row)
                if len(records)%4==0:print(at(),len(records),len(tasks),row['codec'],row['seed'],flush=True)
        print('Independent reads',len(records),sum(r['symbols'] for r in records),'symbols',
              writerows(args.report,records))
if __name__=='__main__':main()
