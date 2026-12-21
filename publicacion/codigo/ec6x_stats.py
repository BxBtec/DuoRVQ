"""Complete-file statistics. Keep all panels and all gains separate from WF1."""
from ec6x_data import *
from ec6x_audit import audit,check_history
from common_wf import writerows
import argparse,statistics,numpy as np
from collections import defaultdict

SEED=20261219
NBOOT=20_000
PROB=[.025,.975,1/120,119/120]

def pct(a,b):
    return 100*(a-b)/a

def values(rows,group='artist'):
    pairs=defaultdict(lambda:[0,0])
    for r in rows:
        q=pairs[r[group]]
        q[0]+=int(r['lm_bytes'])
        q[1]+=int(r['ec6x_bytes'])
    return np.array([pairs[k] for k in sorted(pairs)],dtype=np.int64).T

def sample(rows,seed=SEED,group='artist'):
    a,b=values(rows,group)
    assertf(a.shape==b.shape and len(a)>=2 and np.all(a>0) and np.all(b>0),'Pair sizes')
    indexes=np.random.default_rng(seed).integers(0,len(a),(NBOOT,len(a)))
    return pct(a[indexes].sum(axis=1),b[indexes].sum(axis=1))

def counts(rows):
    a,b=values(rows)
    n=len(rows)
    assertf(n==len(a),'Repeated artist')
    x,y=int(a.sum()),int(b.sum())
    return dict(n=n,lm_bytes=x,ec6x_bytes=y,saved_bytes=x-y,lm_mean=x/n,ec6x_mean=y/n,
       lm_kbps=x*8/(n*180000),ec6x_kbps=y*8/(n*180000),saving_pct=pct(x,y),
       wins=int((a>b).sum()),ties=int((a==b).sum()),losses=int((a<b).sum()),
       median_pct=float(np.median(pct(a,b))))

def summarize(panel,rows,reference):
    s=counts(rows)
    a,b=values(rows)
    loo=pct(a.sum()-a,b.sum()-b)
    draw=sample(rows)
    lo,hi,al,ah=map(float,np.quantile(draw,PROB,method='linear'))
    s.update(artist95_lo=lo,artist95_hi=hi,loo_min=float(loo.min()),loo_max=float(loo.max()))
    if panel=='historical':
        assertf((s['lm_bytes'],s['ec6x_bytes'])==BENCH,'Original benchmark')
        assertf(np.allclose([lo,hi],[13.488155177103262,15.561582284104375],rtol=0,atol=1e-10),'Historical bootstrap')
        s.update(adjusted_lo='',adjusted_hi='',gap_pp='',gap95_lo='',gap95_hi='',direction='historical',benchmark='historical')
    else:
        ll,hh=map(float,np.quantile(draw-reference,PROB[:2],method='linear'))
        x=pct(*BENCH)
        s.update(adjusted_lo=al,adjusted_hi=ah,gap_pp=s['saving_pct']-x,gap95_lo=ll,gap95_hi=hh,
            direction='smaller' if al>0 else 'larger' if ah<0 else 'inconclusive',
            benchmark='above' if al>x else 'below' if ah<x else 'overlaps')
    return dict(panel=panel,**s)

def sensitivity(panel,rows):
    if panel=='replica':
        group='artist'
        rows=[r for r in rows if not int(r['flagged'])]
        label='omit acoustic flag or dual mono'
    else:
        group='group'
        label='resample linked performers together'
    lo,hi=map(float,np.quantile(sample(rows,group=group),PROB[:2],method='linear'))
    return dict(panel=panel,rule=label,units=len(set(r[group] for r in rows)),
                **counts(rows),artist95_lo=lo,artist95_hi=hi)

def combined(rows):
    # This describes one library. Do not treat its tracks as a random population.
    n=len(rows)
    x,y=(sum(int(r[k+'_bytes']) for r in rows) for k in ('lm','ec6x'))
    p,q=x+LM_SIZE,y+X_SIZE
    return dict(n=n,hours=n/20,lm_bytes=x,ec6x_bytes=y,saved_bytes=x-y,saving_pct=pct(x,y),
         lm_predictor=LM_SIZE,ec6x_predictor=X_SIZE,lm_installed=p,ec6x_installed=q,
         installed_delta_bytes=p-q,installed_saving_pct=pct(p,q),wins=sum(
             int(r['lm_bytes'])>int(r['ec6x_bytes']) for r in rows))

def generate(rows):
    groups={k:[r for r in rows if r['panel']==k] for k in PANELS}
    ref=sample(groups['historical'],20261220)
    reports=[summarize(k,groups[k],ref) for k in ('historical',*VALIDATION)]
    subsets=[sensitivity(k,groups[k]) for k in VALIDATION]
    library=combined([r for r in rows if r['panel'] in VALIDATION])
    playback=statistics.median(float(r['ec6x_historical_cpu_s']) for r in check_history().values()
                                if r['ec6x_historical_cpu_s'])
    decision=dict(schema='ec6x-1',seal=SEAL,cohorts=list(VALIDATION),bootstrap=NBOOT,seed=SEED,
                  historical_seed_for_difference=20261220,benchmark_pct=pct(*BENCH),
                  all_lower_bounds_positive=all(d['adjusted_lo']>0 for d in reports[1:]),
                  direction={q['panel']:q['direction'] for q in reports[1:]},
                  benchmark_comparison={q['panel']:q['benchmark'] for q in reports[1:]},
                  validation_library=library,original_playback_median_s=playback)
    return reports,subsets,decision

def write_results(rows,record=False):
    reports,subsets,decision=generate(rows)
    dst=HOME/'recomputed'
    for name,table in [('summary',reports),('sensitivity',subsets)]:
        writerows(dst/(name+'.csv'),table)
    save(dst/'decision.json',decision)
    for fname in ['summary.csv','sensitivity.csv','decision.json']:
        path=OUT/fname
        blob=(dst/fname).read_bytes()
        if record and not path.exists():put(path,blob)
        assertf(path.read_bytes()==blob,('Comparison differs',path))
        print('Verified',fname,sha(path))
    for q in reports:
        print(q['panel'],q['n'],q['lm_bytes'],q['ec6x_bytes'],round(q['saving_pct'],5),q['wins'],q['losses'],q['benchmark'])
    print('All adjusted lower endpoints positive:',decision['all_lower_bounds_positive'])

def test():
    old=list(check_history().values())
    q=summarize('historical',old,None)
    assertf(q['wins']==128 and q['n']==128 and round(q['saving_pct'],2)==14.46,q)
    tiny=[dict(artist=k,group=g,lm_bytes=a,ec6x_bytes=b)
            for k,g,a,b in [('b','g1',100,80),('a','g1',10,30),('c','g2',50,50)]]
    c=counts(tiny)
    assertf(c['saving_pct']==0 and c['wins']==c['ties']==c['losses']==1,'Ratio of sums')
    assertf((sample(tiny,group='group')==0).all(),'Group resampling')
    assertf(np.array_equal(sample(tiny),sample(tiny[::-1])),'Artist order')
    for factor,label in [(.5,'smaller'),(1,'inconclusive'),(1.5,'larger')]:
        x=[dict(r,ec6x_bytes=int(factor*r['lm_bytes'])) for r in tiny]
        d=summarize('replica',x,np.zeros(NBOOT))
        assertf(d['direction']==label and d['saving_pct']==(1-factor)*100,d)
    print('Historical effect and original 95% limits verified. Weighting, ties, grouping, order and direction checks passed.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--test-only',action='store_true')
    parser.add_argument('--record',action='store_true')
    a=parser.parse_args()
    test()
    if not a.test_only:write_results(audit(),a.record)
