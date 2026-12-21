"""Validate and transcribe logged monitoring points without needing model runtimes."""
from common_wf import *
import math

def trace(fit):
    kind=fit['codec']
    root=X/'fit'/fit['name']
    d=read(root/'done.json')
    cfg=read(root/'config.json')
    path=root/'history.jsonl'
    assertf(sha(path)==d['files'][str(path.relative_to(X))],path)
    rows=[json.loads(t) for t in path.read_text().splitlines()]
    steps=int(fit['steps'])
    expected=[s for s in range(1,steps+1) if s%cfg['interval']==0 or s in (1,10,50,steps)]
    assertf([r['step'] for r in rows]==expected,('Missing log point',fit['name']))
    rng=[{k:r[k] for k in ('mlx','offsets','step')} for r in rows]
    assertf(digest(rng)==fit['checkpoints'],fit['name'])
    assertf(rows[-1]['offsets']==fit['offsets'] and rows[-1]['mlx']==fit['mlx'] and
            rows[-1]['valid']==float(fit['valid']) and rows[-1]['elapsed']==float(fit['elapsed']),
            ('Terminal fit',fit['name']))
    previous=0
    for r in rows:
        levels=r.pop('levels')
        assertf(len(levels)==K[kind] and all(v>0 and math.isfinite(v) for v in
                [r['valid'],r['train'],r['elapsed']]+levels),fit['name'])
        assertf(abs(sum(levels)/len(levels)-r['valid'])<5.e-6,fit['name'])
        yield dict(codec=kind,seed=fit['seed'],arm=fit['arm'],start=previous+1,
                step=r['step'],train_bits=r['train'],valid_bits=r['valid'],seconds=r['elapsed'],
                offsets=r['offsets'],mlx=r['mlx'],
                **{f'l{i+1:02d}':levels[i] if i<K[kind] else '' for i in range(16)})
        previous=r['step']

def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--partial',action='store_true')
    a=p.parse_args()
    path=X/'training-progress.csv' if a.partial else RESULT/'training.csv'
    output=X/'trace-progress.csv' if a.partial else RESULT/'history.csv'
    fits=readcsv(path)
    if not a.partial:
        assertf(len(fits)==48 and {(q['codec'],int(q['seed']),q['arm']) for q in fits}==set(schedule()),'Missing fits')
    rows=[r for f in fits for r in trace(f)]
    print(len(fits),'fits',len(rows),'checkpoints',writerows(output,rows))
if __name__=='__main__':main()
