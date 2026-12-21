"""Independent check via cluster multiplicities, integer matrix products and manual quantiles."""
import csv, json, math, statistics
from pathlib import Path
from collections import Counter
import numpy as np

ROOT=Path(__file__).resolve().parents[1]/'resultados'
E=ROOT/'ec6x'
N={'historical':128,'external':62,'replica':127,'transfer':49}

def records(path):
    with open(path,newline='') as f:return list(csv.DictReader(f))

def same(a,b,name):
    if isinstance(b,(int,float)):ok=math.isclose(float(a),b,rel_tol=1e-12,abs_tol=1e-10)
    else:ok=a==b
    if not ok:raise ValueError((name,a,b))

def compare(row,values):
    same(set(row),set(values),'Fields')
    for k,v in values.items():same(row[k],v,k)

def bounds(values,q=.025):
    y=np.sort(values).tolist()
    def at(p):
        h=(len(y)-1)*p
        w=h-int(h)
        return (1-w)*y[math.floor(h)]+w*y[math.ceil(h)]
    return at(q),at(1-q)

def draw(rows,field='artist',seed=20261219):
    names=sorted(set(r[field] for r in rows))
    n=len(names)
    sums=np.zeros((n,2),dtype=np.int64)
    for r in rows:
        sums[names.index(r[field])]+=int(r['lm_bytes']),int(r['ec6x_bytes'])
    # Count repeated clusters in chunks, then compute the ratio of weighted sums.
    rng=np.random.Generator(np.random.PCG64(seed))
    blocks=[]
    for _ in range(40):
        q=rng.integers(n,size=(500,n),dtype=np.int64)+np.arange(500)[:,None]*n
        mult=np.bincount(q.ravel(),minlength=500*n).reshape(500,n)
        b=mult@sums
        blocks.extend((100*(1-b[:,1]/b[:,0])).tolist())
    return np.array(blocks)

def summarize(panel,rows):
    data=[(int(r['lm_bytes']),int(r['ec6x_bytes'])) for r in rows]
    n=len(data)
    lm=sum(a for a,b in data)
    x=sum(b for a,b in data)
    return dict(panel=panel,n=n,lm_bytes=lm,ec6x_bytes=x,saved_bytes=lm-x,
        lm_mean=lm/n,ec6x_mean=x/n,lm_kbps=lm/22500/n,ec6x_kbps=x/22500/n,
        saving_pct=100*(1-x/lm),wins=sum(a>b for a,b in data),ties=sum(a==b for a,b in data),
        losses=sum(a<b for a,b in data),median_pct=statistics.median(100*(1-b/a) for a,b in data))

def run():
    data=records(E/'pairs.csv')
    same(Counter(v['panel'] for v in data),N,'Coverage')
    table={k:[v for v in data if v['panel']==k] for k in N}
    for panel,items in table.items():
        refs={q['id']:q for q in records(ROOT/'cohorts'/(panel+'.csv'))}
        same({r['id'] for r in items},set(refs),'Cohort membership')
        for row in items:
            source=refs[row['id']]
            same(row['artist'],source['artist'],'Artist ID')
            same(row['group'],source['performer_group'],'Group ID')
            same(row['flagged'],int(source['acoustic_flag']=='1' or source['dual_mono']=='1'),'Flag')
    prior=table['historical']
    reference=draw(prior,seed=20261220)
    target=100*(1-10297737/12038414)
    summary=records(E/'summary.csv')
    same(Counter(v['panel'] for v in summary),Counter(N.keys()),'Panels')
    positive=[]
    directions={}
    comparisons={}
    for obs in summary:
        p=obs['panel']
        rows=table[p]
        s=summarize(p,rows)
        z=draw(rows)
        low,high=bounds(z)
        loo=[summarize(p,rows[:j]+rows[j+1:])['saving_pct'] for j in range(len(rows))]
        s.update(artist95_lo=low,artist95_hi=high,loo_min=min(loo),loo_max=max(loo))
        if p=='historical':
            s.update(adjusted_lo='',adjusted_hi='',gap_pp='',gap95_lo='',gap95_hi='',
                     direction='historical',benchmark='historical')
        else:
            a,b=bounds(z,1/120)
            c,d=bounds(z-reference)
            positive.append(a>0)
            directions[p]='smaller' if a>0 else ('larger' if b<0 else 'inconclusive')
            comparisons[p]='above' if a>target else ('below' if b<target else 'overlaps')
            s.update(adjusted_lo=a,adjusted_hi=b,gap_pp=s['saving_pct']-target,gap95_lo=c,gap95_hi=d,
                     direction=directions[p],benchmark=comparisons[p])
        compare(obs,s)
    checks=records(E/'sensitivity.csv')
    same(Counter(v['panel'] for v in checks),Counter(directions.keys()),'Sensitivities')
    for obs in checks:
        p=obs['panel']
        subset=table[p]
        if p=='replica':
            subset=[q for q in subset if q['flagged']=='0']
            rule='omit acoustic flag or dual mono'
            name='artist'
        else:
            rule='resample linked performers together'
            name='group'
        lo,hi=bounds(draw(subset,name))
        compare(obs,dict(**summarize(p,subset),rule=rule,units=len({r[name] for r in subset}),
                         artist95_lo=lo,artist95_hi=hi))
    result=json.loads((E/'decision.json').read_text())
    same(result['all_lower_bounds_positive'],all(positive),'Decision')
    same(result['benchmark_comparison'],comparisons,'Magnitudes')
    same(result['direction'],directions,'Signs')
    same(result['benchmark_pct'],target,'Old effect')
    same(result['bootstrap'],20000,'Bootstrap count')
    same(result['seed'],20261219,'Seed')
    same(result['historical_seed_for_difference'],20261220,'Independent seed')
    same(result['cohorts'],['replica','external','transfer'],'Validation membership')
    x=[float(r['ec6x_historical_cpu_s']) for r in records(E/'history.csv') if r['ec6x_historical_cpu_s']]
    same(result['original_playback_median_s'],statistics.median(x),'Playback')
    s=summarize('new',[r for r in data if r['panel']!='historical'])
    lm,trial=s['lm_bytes'],s['ec6x_bytes']
    a,b=lm+35981157,trial+20568304
    compare(result['validation_library'],dict(n=238,hours=11.9,lm_bytes=lm,ec6x_bytes=trial,
        saved_bytes=lm-trial,saving_pct=100*(1-trial/lm),lm_predictor=35981157,ec6x_predictor=20568304,
        lm_installed=a,ec6x_installed=b,installed_delta_bytes=a-b,installed_saving_pct=100*(1-b/a),wins=s['wins']))
    print('EC6X independent cross-check passed for 4 panels, 3 sensitivity analyses, 3 differences, decisions and installed sizes.')

if __name__=='__main__':run()
