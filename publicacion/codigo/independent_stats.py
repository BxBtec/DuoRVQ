"""Second calculation of the main estimates using explicit resampled rectangles.

Run with Python 3.12 and NumPy. No import from the implementation used to
measure the archives, compute the reported estimates or load the protocol.
"""
import argparse,csv,hashlib,json,math,os
from pathlib import Path
for name in ('VECLIB_MAXIMUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np

STUDY=Path(__file__).resolve().parents[1]
DATA=STUDY/'resultados'
EXPECTED_SECONDS=180
LEVELS={'ec':4,'ss':12,'mn':16}
SEEDS=range(202701,202709)
PANELS=('external','replica','historical','transfer')

def require(ok,label):
    if not ok:raise ValueError(str(label))
def read(path):
    with path.open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def close(x,y):
    require(math.isclose(float(x),float(y),abs_tol=1.e-8,rel_tol=1.e-10),(x,y))
def compare(measured,fields):
    for k,v in fields.items():
        try:close(measured[k],v)
        except (ValueError,KeyError) as err:raise ValueError((k,measured.get(k),v)) from err

def resamples(n,number=50000):
    rng=np.random.Generator(np.random.PCG64(20261220))
    return (rng.integers(n,size=(number,n),dtype='int32'),
            rng.integers(8,size=(number,8),dtype='int32'))

def percentile(values,q):
    # Order statistics with the (B-1)q convention, independent of np.quantile.
    loc=q*(len(values)-1)
    idx=int(loc)
    return values[idx]+(loc-idx)*(values[idx+1]-values[idx])
def total(x,y):
    a,b=int(x.sum()),int(y.sum())
    return 100.*(a-b)/a
def estimates(x,y,sample):
    artists,seeds=sample
    require(x.shape==y.shape==(artists.shape[1],8),'Incomplete matrix')
    m=len(artists)
    ratios=np.empty((2,m),dtype=np.float64)
    delta=x-y
    X=x.sum(axis=1)
    D=delta.sum(axis=1)
    for i in range(0,m,384):
        take=slice(i,min(i+384,m))
        r=artists[take]
        c=seeds[take]
        ratios[0,take]=100.*D[r].sum(1)/X[r].sum(1)
        crossed=(r[:,:,None],c[:,None,:])
        ratios[1,take]=100.*delta[crossed].sum((1,2))/x[crossed].sum((1,2))
    ratios.sort(axis=1)
    a,b=ratios
    return dict(saving_pct=total(x,y),artist95_lo=percentile(a,.025),artist95_hi=percentile(a,.975),
           cross95_lo=percentile(b,.025),cross95_hi=percentile(b,.975),
           adjusted_lo=percentile(b,1/120),adjusted_hi=percentile(b,119/120))
def selftest():
    a=np.arange(80,dtype='i8').reshape(10,8)+200
    random=resamples(10,1117)
    for scale in (100,105,95):
        check=estimates(a*100,a*scale,random)
        for v in check.values():close(v,100-scale)
    b=a*2-137
    z=estimates(a,b,random)
    effects=[]
    for idx,jdx in zip(*random):
        x=np.array([[a[i,j] for j in jdx] for i in idx])
        y=np.array([[b[i,j] for j in jdx] for i in idx])
        effects.append(100*(1.-y.sum()/x.sum()))
    close(z['adjusted_lo'],np.quantile(effects,1/120))
    close(z['adjusted_hi'],np.quantile(effects,119/120))
    print('Independent summation and resampling checks passed')

def subsets(panel,roster):
    ids=[r['id'] for r in roster]
    def pick(fn):
        return [r['id'] for r in roster if fn(r)]
    if panel=='historical':
        yield 'remove known alias and dual mono',sorted(set(ids)-{'track_0121123','track_0167505'})
    if panel=='replica':
        yield 'remove acoustic flags and dual mono',pick(lambda r:r['dual_mono']==r['acoustic_flag']=='0')
    if panel=='external':
        yield 'verified two-edition PCM',pick(lambda r:r['second_edition']=='identical')
        yield 'no other credited IDs',pick(lambda r:r['other_ids']=='')
    if panel=='transfer':
        for label,key,value in [('mastering credit','master_credit','1'),('hip-hop tag','hiphop','1'),
               ('without hip-hop tag','hiphop','0')]:
            yield label,pick(lambda r:r[key]==value)
    if panel in ('external','transfer'):
        yield 'high band above -65 dB',pick(lambda r:float(r['hf_db'])>-65.)
        groups={r['performer_group']:r['id'] for r in reversed(roster)}
        yield 'one act per linked performer group',list(groups.values())

def run(path,export):
    target=path/'main.csv'
    main={(r['cohort'],r['codec']):r for r in read(target)}
    require(len(main)==12 and len(read(target))==12,'Four panels expected')
    cpus={(r['cohort'],r['codec'],int(r['reps'])):r for r in read(path/'cpu.csv')}
    swaps={(r['codec'],r['trained']):r for r in read(path/'swaps.csv')}
    depth={(r['cohort'],r['codec'],int(r['level'])):r for r in read(path/'depth.csv')}
    by_seed={(r['cohort'],r['codec'],int(r['seed'])):r for r in read(path/'seeds.csv')}
    by_artist={(r['cohort'],r['codec'],r['id']):r for r in read(path/'artists.csv')}
    subgroups={(r['cohort'],r['codec'],r['restriction']):r for r in read(path/'sensitivity.csv')}
    by_cpu={(r['cohort'],r['codec'],int(r['seed'])):r for r in read(path/'cpu_seeds.csv')}
    for label,table,count in [('cpu',cpus,18),('swaps',swaps,6),('depth',depth,128),
              ('artists',by_artist,3*sum(len(read(DATA/'cohorts'/(p+'.csv'))) for p in PANELS)),
              ('seeds',by_seed,96),('cpu_seeds',by_cpu,72),('sensitivity',subgroups,33)]:
        require(len(read(path/(label+'.csv')))==len(table)==count,('coverage',label))
    fits={(r['codec'],r['arm'],int(r['seed'])):r for r in read(DATA/'training.csv')}
    require(len(fits)==len(read(DATA/'training.csv'))==48,'Fit coverage')
    for k in LEVELS:
        for s in SEEDS:
            l,r=fits[k,'now',s],fits[k,'lag',s]
            for field in ('steps','export_bytes','init','inputs','params','mlx','offsets','checkpoints','probe'):
                require(l[field]==r[field],field)
    digest=hashlib.sha256((STUDY/'protocolo/evaluation.json').read_bytes()).hexdigest()
    reviewed=0
    details=[]
    for panel in PANELS:
        roster=read(DATA/'cohorts'/(panel+'.csv'))
        ids=[r['id'] for r in roster]
        n=len(ids)
        require(len(set(ids))==len({r['artist'] for r in roster})==n,panel)
        sample=resamples(n)
        base=DATA/'primary'/panel
        times={}
        if panel!='historical':
            trows=read(base/'timing.csv')
            times={(r['codec'],r['arm'],r['id'],int(r['seed']),int(r['repeat'])):r for r in trows}
            require(len(trows)==len(times)==(n+2*min(n,12))*48,'Timing counts')
        def key(r):return r['codec'],r['train'],r['route'],r['id'],int(r['seed'])
        entries=read(base/'files.csv')
        charges=read(base/'levels.csv')
        files={key(r):r for r in entries}
        bills={key(r):r for r in charges}
        require(len(entries)==len(files)==len(charges)==len(bills)==n*(96 if panel=='external' else 48),panel)
        require(set(files)==set(bills),'Level keys')
        for t,r in files.items():
            k,a,b,i,s=t
            require(r['evaluation']==digest and r['cohort']==panel and r['individual']=='1'
                    and r['decoded']==r['fixed'] and r['mode']=='256' and r['group']=='0' and
                    int(r['payload'])+int(r['framing'])==int(r['bytes']) and r['seconds']==str(EXPECTED_SECONDS),t)
            if a==b:
                h=fits[k,a,s]
                require(h['export']==r['model'] and h['export_bytes']==r['model_bytes'],t)
            else:
                require(panel=='external' and r['first_bits']==files[k,a,a,i,s]['first_bits'],t)
            cost=sum(float(bills[t][f'l{j:02d}']) for j in range(1,LEVELS[k]+1))
            close(cost,r['ideal_bits'])
        reviewed+=len(entries)
        for k,L in LEVELS.items():
            summary=main[panel,k]
            def mat(fn,subset=ids,dtype='i8'):
                return np.array([[fn(i,s) for s in SEEDS] for i in subset],dtype=dtype)
            def amount(arm,route):
                return mat(lambda i,s:files[k,arm,route,i,s]['bytes'])
            x=amount('lag','lag')
            y=amount('now','now')
            E=estimates(x,y,sample)
            compare(summary,E)
            diff=(x-y).sum(axis=1)
            allseeds=[]
            model=int(fits[k,'now',SEEDS[0]]['export_bytes'])
            for j,s in enumerate(SEEDS):
                a,b=x[:,j],y[:,j]
                gain=total(a,b)
                allseeds.append(gain)
                compare(by_seed[panel,k,s],dict(lag_sum=a.sum(),now_sum=b.sum(),saving_pct=gain,
                     wins=np.count_nonzero(a>b),losses=np.count_nonzero(b>a),
                     lag_including_predictor=a.sum()+model,now_including_predictor=b.sum()+model))
            for idx,i in enumerate(ids):
                require(by_artist[panel,k,i]['artist']==roster[idx]['artist'],i)
                per_seed=100.*(x[idx]-y[idx])/x[idx]
                compare(by_artist[panel,k,i],dict(lag_bytes=x[idx].mean(),now_bytes=y[idx].mean(),
                        wins=(x[idx]>y[idx]).sum(),min_saving=per_seed.min(),max_saving=per_seed.max(),
                        saving_pct=total(x[idx],y[idx]),loss_seeds=np.count_nonzero(x[idx]<y[idx])))
            for label,subset in subsets(panel,roster):
                entry=subgroups[panel,k,label]
                require(int(entry['artists'])==len(subset),label)
                if subset:
                    ix=[ids.index(i) for i in subset]
                    gain=total(x[ix],y[ix])
                    compare(entry,dict(saving_pct=gain,change_pp=gain-E['saving_pct']))
                else:require(entry['saving_pct']==entry['change_pp']=='',label)
            per_artist=100.*diff/x.sum(1)
            loo_a=[total(np.delete(x,i,0),np.delete(y,i,0)) for i in range(n)]
            loo_s=[total(np.delete(x,i,1),np.delete(y,i,1)) for i in range(8)]
            ideal=mat(lambda i,s:float(files[k,'lag','lag',i,s]['ideal_bits'])-
                      float(files[k,'now','now',i,s]['ideal_bits']),dtype='f8')
            compare(summary,dict(artists=n,seeds=8,lag_mean=x.mean(),now_mean=y.mean(),lag_total=x.sum(),
                now_total=y.sum(),lag_bps=x.sum()/(EXPECTED_SECONDS*n),now_bps=y.sum()/(EXPECTED_SECONDS*n),
                model_bytes=model,params=fits[k,'now',SEEDS[0]]['params'],difference=diff.sum()/x.size,
                lag_plus_install=x.sum()/8+model,now_plus_install=y.sum()/8+model,
                seed_mean=np.mean(allseeds),positive_seeds=sum(v>0 for v in allseeds),
                median_artist=np.median(per_artist),artist_min=per_artist.min(),artist_max=per_artist.max(),
                loo_artist_min=min(loo_a),loo_artist_max=max(loo_a),loo_seed_min=min(loo_s),loo_seed_max=max(loo_s),
                cell_wins=(x>y).sum(),cell_ties=(x==y).sum(),ideal_gain_bits_file=ideal.mean(),
                physical_gain_bits_file=8*diff.sum()/x.size,coding_residual_bits_file=8*diff.sum()/x.size-ideal.mean(),
                installed_saving_pct=100*(x.sum()-y.sum())/(x.sum()+8*model),seed_sd=np.std(allseeds,ddof=1),
                seed_min=min(allseeds),seed_max=max(allseeds),wins=(diff>0).sum(),ties=(diff==0).sum(),
                losses=(diff<0).sum(),cell_losses=(x<y).sum()))
            def layer(a,j):
                return mat(lambda i,s:float(bills[k,a,a,i,s][f'l{j:02d}'])/int(files[k,a,a,i,s]['frames']),dtype='f8')
            for j in range(1,L+1):
                a,b=layer('lag',j),layer('now',j)
                compare(depth[panel,k,j],dict(lag_bits_index=a.mean(),now_bits_index=b.mean(),
                        delta_bits_index=(a-b).mean()))
            if panel=='external':
                for a,b in [('lag','now'),('now','lag')]:
                    shift=estimates(amount(a,a),amount(a,b),sample)
                    compare(swaps[k,a],dict(penalty_pct=-shift['saving_pct'],
                       penalty95_lo=-shift['cross95_hi'],penalty95_hi=-shift['cross95_lo']))
            if times:
                sub=sorted(ids,key=lambda i:hashlib.sha256(('wf1/cpu/'+i).encode()).hexdigest())[:12]
                for r in (1,3):
                    people=ids if r==1 else sub
                    def clock(arm,field):
                        def tick(i,s):
                            trial=[times[k,arm,i,s,j] for j in range(r)]
                            require(all(t['archive']==files[k,arm,arm,i,s]['archive'] and
                                 t['evaluation']==digest and t['source']==files[k,arm,arm,i,s]['fixed'] for t in trial),i)
                            return sorted(int(t[field]) for t in trial)[r//2]
                        return mat(tick,people)
                    u,v=[clock(a,'cpu_ns') for a in ('lag','now')]
                    wa,wb=[clock(a,'wall_ns') for a in ('lag','now')]
                    stats=estimates(u,v,sample if r==1 else resamples(len(sub)))
                    bytrial=v.sum(0)/u.sum(0)
                    if r==1:
                        for j,s in enumerate(SEEDS):
                            compare(by_cpu[panel,k,s],dict(ratio=bytrial[j],lag=np.median(u[:,j])/1e9,
                                      now=np.median(v[:,j])/1e9))
                    compare(cpus[panel,k,r],dict(cpu_ratio=v.sum()/u.sum(),wall_ratio=wb.sum()/wa.sum(),
                       lag_cpu_s=np.median(u)/1e9,now_cpu_s=np.median(v)/1e9,
                       lag_wall_s=np.median(wa)/1e9,now_wall_s=np.median(wb)/1e9,artists=len(people),seeds=8,
                       lag_cpu_per_s=np.median(u)/(1e9*EXPECTED_SECONDS),now_cpu_per_s=np.median(v)/(1e9*EXPECTED_SECONDS),
                       ratio_seed_sd=np.std(bytrial,ddof=1),cpu_now_faster=(u>v).sum(),cells=u.size,
                       ratio_cross95_lo=1-stats['cross95_hi']/100,ratio_cross95_hi=1-stats['cross95_lo']/100,
                       ratio_artist95_lo=1-stats['artist95_hi']/100,ratio_artist95_hi=1-stats['artist95_lo']/100))
            details.append(dict(cohort=panel,codec=k,artists=n,
                   **{key:float(value) for key,value in E.items()}))
        print(panel,len(entries),'archives',len(times),'timings verified',flush=True)
    primary=[q for q in details if q['cohort']=='external']
    result=json.loads((path/'decision.json').read_text())
    for limit,label in [(0,'directional_all_three'),(1,'above_one_point_all_three')]:
        require(result[label]==all(q['artists']>=24 and q['adjusted_lo']>limit for q in primary),'Decision')
    audit=dict(exact_files=reviewed,main_estimates=details,bootstrap=50000,
          checker=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),evaluation=digest)
    encoded=(json.dumps(audit,sort_keys=True,indent=2)+'\n').encode()
    if export:
        export.parent.mkdir(exist_ok=True,parents=True)
        export.write_bytes(encoded)
    print('Direct indexing verified all panels. Checked',reviewed,'file records.')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tables',type=Path,default=DATA/'tables')
    p.add_argument('--report',type=Path)
    p.add_argument('--test-only',action='store_true')
    args=p.parse_args()
    selftest()
    if not args.test_only:run(args.tables,args.report)
