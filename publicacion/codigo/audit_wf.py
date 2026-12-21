"""Offline study audit from the package only. No model or numerical runtime imports."""
import argparse, csv, hashlib, itertools, json, math, re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

F=Path(__file__).resolve().parents[1]
ROOT=F.parent
DATA=F/'resultados'
P=F/'protocolo'
COH=DATA/'cohorts'
LEVELS={'ec':4,'ss':12,'mn':16}
ARMS=['lag','now']
SEEDS=list(range(202701,202709))
PANELS=['external','replica','historical','transfer']

def check(value,message):
    if not value:raise ValueError(message)
def ser(x):
    return (json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()
def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()
def digest(obj):
    return hashlib.sha256(ser(obj)).hexdigest()
def read(p):
    return json.loads(p.read_text())
def rows(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def lookup(xs,key):
    m={key(x):x for x in xs}
    check(len(m)==len(xs),'Non-unique primary key')
    return m
def keyed(p):
    return lookup(rows(p),lambda q:q['id'])
def verify_hashes(d):
    for f,h in d.items():
        p=(ROOT/f).resolve()
        check(p.is_relative_to(ROOT) and not Path(f).is_absolute() and sha(p)==h,f)
def setup():
    for path in [P/'plan.sha256',P/'releases.sha256',P/'transfer-plan.sha256',
                 P/'transfer-releases.sha256',ROOT/'06_pareto/replica.sha256']:
        for line in path.read_text().splitlines():
            h,name=line.split('  ',1)
            verify_hashes({name:h})
    lock=read(P/'training-lock.json')
    verify_hashes(lock['hashes'])
    scheduled={tuple(p) for p in lock['schedule']}
    check(scheduled==set(itertools.product(LEVELS,SEEDS,ARMS)) and len(lock['schedule'])==48
          and lock['seeds']==SEEDS,'Training schedule')
    weights=read(P/'frozen-codecs.json')
    check({k:weights[k]['book'] for k in LEVELS}==lock['books'],'Codec geometry')
    print('Verified plans, prior reservation, catalogue decisions and training specification')
    return lock

def fitting_sets():
    known=keyed(ROOT/'06_pareto/muestra.csv')
    ref=None
    inputs={}
    for k in LEVELS:
        people=keyed(COH/('fit-'+k+'.csv'))
        check(Counter(r['split'] for r in people.values())=={'train':525,'dev':32},k)
        seen={}
        for i,r in people.items():
            check(i!='track_0114924' and r['source']==known[i]['sha256'] and r['split']==known[i]['split']
                  and int(r['levels'])==LEVELS[k] and r['codec']==k,i)
            seen[i]=(r['split'],r['source'],r['clip'],known[i]['artist'])
        if ref is None:ref=seen
        check(ref==seen,k+' fit roster')
        ext={'ec':'ecdc','ss':'ss','mn':'mn'}[k]
        plan={'ec':'ec128','ss':'ss128','mn':'mn96'}[k]
        manifest={r['split']+'/'+i+'.'+ext:r['container'] for i,r in people.items()}
        check(manifest==read(P/'ajuste'/(plan+'-files.json')),k+' training material')
        inputs[k]=digest(manifest)
    train,dev=[{q[-1] for q in ref.values() if q[0]==part} for part in ('train','dev')]
    check(len(train)==362 and len(dev)==32 and not train&dev,'Fitting split')
    print('Verified 3 × 557 fitting/development containers by manifest, 362 + 32 artists')
    return ref,inputs

def samples(ref,check_tokens=True):
    ids=set(ref)
    artists={x[-1] for x in ref.values()}
    source={x[1] for x in ref.values()}
    clips={x[2] for x in ref.values()}
    counts={}
    for panel in PANELS:
        roster=keyed(COH/(panel+'.csv'))
        for i,q in roster.items():
            check(q['cohort']==panel and q['seconds']=='180' and q['id'] not in ids and
                q['artist'] not in artists and q['sha256'] not in source and q['pcm'] not in clips,
                ('Overlap, duration or label',panel,i))
            for s,key in [(ids,'id'),(artists,'artist'),(source,'sha256'),(clips,'pcm')]:
                s.add(q[key])
        counts[panel]=len(roster)
        if panel in ['external','transfer']:
            src=keyed(DATA/panel/'sources.csv')
            check({i for i,r in src.items() if not r['reason']}==set(roster),panel)
            check(all(src[i]['source_sha']==r['sha256'] and src[i]['pcm_sha']==r['pcm']
                      for i,r in roster.items()),panel+' source digests')
        if check_tokens:
            for k,n in LEVELS.items():
                f=keyed(COH/(panel+'-'+k+'.csv'))
                check(set(f)==set(roster),panel)
                for i,r in f.items():
                    check(r['clip']==roster[i]['pcm'] and r['source']==roster[i]['sha256'] and
                          r['codec']==k and int(r['levels'])==n and
                          int(r['rows'])=={'ec':27272,'ss':4500,'mn':2250}[k] and
                          int(r['fixed_bytes'])=={'ec':137156,'ss':67510,'mn':45010}[k],i)
    print('Verified separate cohorts by ID, file, artist key and clip digest',counts)
    return counts

def models(inputs,precommit,fit_csv,history_csv,partial=False):
    key=lambda r:(r['codec'],int(r['seed']),r['arm'])
    fits=lookup(rows(fit_csv),key)
    scope=set(itertools.product(LEVELS,SEEDS,ARMS))
    check(set(fits)<=scope if partial else set(fits)==scope,'Fit count')
    checks=defaultdict(list)
    for r in rows(history_csv):
        checks[key(r)].append(r)
    check(set(checks)==set(fits),'History coverage')
    configs={k:read(P/'ajuste'/(file+'.json')) for k,file in
             [('ec','ec128'),('ss','ss128'),('mn','mn96')]}
    for (k,s,arm),r in fits.items():
        cfg=configs[k]
        name=f'wf_{k}_{s}_{arm}'
        check(r['lock']==precommit and r['inputs']==inputs[k] and
           int(r['params'])==cfg['params'] and int(r['steps'])==cfg['steps'] and r['name']==name and
           r['recipe']==digest(dict(cfg,name=name,seed=s,arm=arm)),name)
        alt=fits[k,s,'lag' if arm=='now' else 'now']
        check(r['terminal']!=alt['terminal'] and all(r[t]==alt[t] for t in
            ['params','steps','init','probe','offsets','mlx','checkpoints','export_bytes','inputs']),name)
        trace=checks[k,s,arm]
        epochs=[1,10,50]+list(range(cfg['interval'],cfg['steps']+1,cfg['interval']))
        check([int(q['step']) for q in trace]==epochs,name)
        points=[]
        start=1
        for q in trace:
            check(int(q['start'])==start,name)
            point=dict(mlx=q['mlx'],step=int(q['step']),offsets=q['offsets'])
            points.append(point)
            start=point['step']+1
            v=[float(q[f'l{j+1:02d}']) for j in range(LEVELS[k])]
            check(abs(sum(v)/len(v)-float(q['valid_bits']))<5e-6 and
                  all(math.isfinite(t) and t>0 for t in v+[float(q['train_bits'])]),(name,start))
        check(digest(points)==r['checkpoints'] and r['valid']==trace[-1]['valid_bits'] and
              r['offsets']==points[-1]['offsets'] and r['mlx']==points[-1]['mlx'],name)
    print('Verified',len(fits)//2,'pairs and',sum(map(len,checks.values())),'monitoring observations')
    return fits
def software(fits):
    key=lambda r:(r['codec'],int(r['seed']),r['arm'])
    tests=lookup(rows(DATA/'conformance.csv'),key)
    graph=lookup(rows(DATA/'graph.csv'),key)
    both=lookup(rows(DATA/'independent.csv'),lambda r:(r['codec'],int(r['seed']),r['train'],r['route']))
    check(set(tests)==set(fits)==set(graph) and len(both)==2*len(fits),'Missing reader or graph tests')
    compared=changes=negative=0
    for tag,r in fits.items():
        k,s,arm=tag
        q=tests[tag]
        check(q['model']==r['export'] and int(q['perturbations'])==3*LEVELS[k] and
              q['negative_tests']=='3' and q['byte_exact']=='1',tag)
        changes+=int(q['perturbations'])
        negative+=int(q['negative_tests'])
        g=graph[tag]
        check(int(g['active_heads'])==LEVELS[k] and g['parameters_in_tensors']==r['params'] and
              g['parameters']==r['terminal'] and float(g['max_abs'])<1e-3 and
              int(g['min_nonzero_branch_gradient'])>0 and float(g['min_projection_change'])>0,tag)
        for route in ARMS:
            z=both[k,s,arm,route]
            check(z['source']==z['decoded'] and z['cdfs_cpp']==z['cdfs_numpy'] and
                  int(z['symbols'])==250*LEVELS[k] and int(z['frames'])==250 and
                  z['reference']==sha(F/'codigo/reference_wf.py'),tag)
            if arm==route:check(z['model']==r['export'],tag)
            compared+=int(z['symbols'])
    print('Verified records for',changes,'perturbations,',negative,'negative tests and',compared,'distributions')
    return tests,both

def evaluation(counts,fits,tests,both):
    path=P/'evaluation.json'
    locked=read(path)
    stamp=datetime.fromisoformat(locked['utc'])
    spec=locked['spec']
    verify_hashes(spec['configs'])
    check(spec['size']==counts and spec['mode']==256 and spec['group']==0 and
          spec['seeds']==SEEDS and spec['schema']=='WF1.0','Wrong evaluation seal')
    check(all(datetime.fromisoformat(r['ended'])<=stamp for r in fits.values()),'Fit after lock')
    for (k,s,a,u),r in both.items():
        tag=(k,s,a)
        entry=spec['model'][f'{k}_{s}_{a}_{u}']
        check(entry['sha256']==r['model'] and entry['size']==int(fits[tag]['export_bytes']),tag)
        for key,file in [('reader','wf'),('fast','codec.so'),('scalar','scalar.so')]:
            check(tests[tag][key]==spec['executable'][file],(tag,key))
    print('Cross-checked',len(spec['configs']),'frozen inputs,',len(both),'model IDs and the reported executable hashes')
    return spec,sha(path)

def archive_receipts(spec,signature):
    read_count=timed=0
    raw=DATA/'primary'
    stamp=sha(raw/'device.json')
    for panel,n in spec['size'].items():
        roster=keyed(COH/(panel+'.csv'))
        tokens={k:keyed(COH/(panel+'-'+k+'.csv')) for k in LEVELS}
        key=lambda q:(q['codec'],q['id'],int(q['seed']),q['train'],q['route'])
        f=lookup(rows(raw/panel/'files.csv'),key)
        v=lookup(rows(raw/panel/'levels.csv'),key)
        tasks={(k,i,s,a,u) for k,i,s,a in itertools.product(LEVELS,roster,SEEDS,ARMS)
               for u in (ARMS if panel=='external' else [a])}
        check(set(f)==set(v)==tasks,(panel,'File or depth coverage'))
        sides={}
        for idx,q in f.items():
            k,i,s,a,u=idx
            r=tokens[k][i]
            weights=spec['model'][f'{k}_{s}_{a}_{u}']
            check(q['evaluation']==signature and q['model']==weights['sha256'] and
                  int(q['model_bytes'])==weights['size'] and q['cohort']==v[idx]['cohort']==panel and
                  q['fixed']==r['container']==q['decoded'] and q['individual']=='1' and
                  q['fixed_bytes']==r['fixed_bytes'] and q['pcm']==r['clip'] and
                  q['frames']==r['rows'] and q['seconds']=='180' and q['levels']==r['levels'] and
                  q['mode']=='256' and q['group']=='0' and
                  sides.setdefault((i,k),q['framing'])==q['framing'] and
                  int(q['bytes'])==int(q['payload'])+int(q['framing']) and int(q['payload'])>0 and
                  re.fullmatch('[0-9a-f]{64}',q['archive']),idx)
            depth=[float(v[idx][f'l{j+1:02d}']) for j in range(LEVELS[k])]
            check(float(q['first_bits'])==depth[0] and min(depth)>0 and
                  abs(sum(depth)-float(q['ideal_bits']))<1e-6 and
                  q['first_bits']==f[k,i,s,a,a]['first_bits'],idx)
        read_count+=len(f)
        if panel=='historical':continue
        keys=sorted(roster,key=lambda t:hashlib.sha256(('wf1/cpu/'+t).encode()).hexdigest())
        times=lookup(rows(raw/panel/'timing.csv'),lambda q:(
                q['codec'],q['id'],int(q['seed']),q['arm'],int(q['repeat'])))
        check(len(times)==(n+24)*len(SEEDS)*len(LEVELS)*2,panel)
        for k,s,a,t in itertools.product(LEVELS,SEEDS,ARMS,range(3)):
            for rank,i in enumerate(keys if t==0 else keys[:12]):
                q=times[k,i,s,a,t]
                check(q['device']==stamp and q['evaluation']==signature and q['cohort']==panel and
                      q['archive']==f[k,i,s,a,a]['archive'] and q['source']==tokens[k][i]['container'] and
                      int(q['rank'])==rank and int(q['order'])==(rank+SEEDS.index(s)+t+int(a=='lag'))%2 and
                      min(int(q['wall_ns']),int(q['cpu_ns']))>0,(k,i,s,a,t))
        timed+=len(times)
    print('Verified receipts for',read_count,'individual restores and',timed,'timed reads')
    print('This checks recorded identities and coverage. Original music files are not read by this audit.')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--protocol',action='store_true')
    p.add_argument('--models',action='store_true')
    a=p.parse_args()
    setup()
    ref,inputs=fitting_sets()
    counts=samples(ref,not a.protocol)
    if a.protocol:return
    fits=models(inputs,sha(P/'training-lock.json'),DATA/'training.csv',DATA/'history.csv')
    tests,both=software(fits)
    if a.models:return
    spec,signature=evaluation(counts,fits,tests,both)
    archive_receipts(spec,signature)

if __name__=='__main__':main()
