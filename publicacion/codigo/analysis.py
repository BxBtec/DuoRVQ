"""Rebuild WF1 tables from complete observations. Requires only NumPy and the standard library."""
from design import *
from collections import Counter
import argparse,math
import numpy as np
NBOOT=50000
BOOTSEED=20261220
Q=(.025,.975,1/120,119/120)
TOL=1.e-7

class Draws:
    """Independent multinomial weights, crossed within the rectangular paired design."""
    def __init__(self,n,s=len(SEEDS),b=NBOOT):
        assertf(n>=1 and s>=2 and b>0,'Invalid resampling dimensions')
        rng=np.random.Generator(np.random.PCG64(BOOTSEED))
        def counts(m):
            idx=rng.integers(0,m,size=(b,m),dtype=np.int32)
            idx+=np.arange(b,dtype=np.int32)[:,None]*m
            return np.bincount(idx.ravel(),minlength=b*m).reshape(b,m).astype('f8')
        self.a=counts(n)
        self.s=counts(s)

    def sums(self,x):
        assertf(x.shape==(self.a.shape[1],self.s.shape[1]),'Incomplete panel')
        z=self.a@x
        artists=z.sum(1)
        crossed=np.einsum('ij,ij->i',z,self.s)
        return artists,crossed

def saving(control,treat):
    return 100.*(1.-treat/control)

def estimates(x,y,draws):
    x=np.asarray(x,dtype='f8')
    y=np.asarray(y,dtype='f8')
    assertf(x.ndim==2 and x.shape==y.shape and min(x.shape)>1 and
           np.all(np.isfinite(x)) and np.all(np.isfinite(y)) and np.min(x)>0 and np.min(y)>0,
           'Expected two complete positive arrays')
    a,b=draws.sums(x)
    c,d=draws.sums(y)
    ci=np.quantile(saving(a,c),Q[:2],method='linear')
    paired=np.quantile(saving(b,d),Q,method='linear')
    xa,ya=x.sum(1),y.sum(1)
    xs,ys=x.sum(0),y.sum(0)
    byseed=saving(xs,ys)
    byartist=saving(xa,ya)
    loa=saving(x.sum()-xa,y.sum()-ya)
    los=saving(x.sum()-xs,y.sum()-ys)
    return dict(artists=x.shape[0],seeds=x.shape[1],lag_mean=x.mean(),now_mean=y.mean(),
        lag_total=x.sum(),now_total=y.sum(),difference=x.mean()-y.mean(),saving_pct=saving(x.sum(),y.sum()),
        artist95_lo=ci[0],artist95_hi=ci[1],cross95_lo=paired[0],cross95_hi=paired[1],
        adjusted_lo=paired[2],adjusted_hi=paired[3],seed_mean=byseed.mean(),seed_sd=byseed.std(ddof=1),
        seed_min=byseed.min(),seed_max=byseed.max(),positive_seeds=int((byseed>0).sum()),
        median_artist= np.median(byartist),artist_min=byartist.min(),artist_max=byartist.max(),
        wins=int((xa>ya).sum()),ties=int((xa==ya).sum()),losses=int((xa<ya).sum()),
        loo_artist_min=loa.min(),loo_artist_max=loa.max(),loo_seed_min=los.min(),loo_seed_max=los.max(),
        cell_wins=int((x>y).sum()),cell_ties=int((x==y).sum()),cell_losses=int((x<y).sum()))

def verdict(row):
    if row['artists']<24:return 'insufficient cohort'
    if row['adjusted_lo']>1:return 'above 1%'
    if row['adjusted_lo']>0:return 'above zero'
    if row['adjusted_hi']<0:return 'reversal'
    return 'inconclusive'

def keyed(rows,fields):
    out={tuple(r[t] for t in fields):r for r in rows}
    assertf(len(out)==len(rows),('Duplicate observations',fields))
    return out

def matrix(ids,fn):
    a=np.asarray([[fn(t,s) for s in SEEDS] for t in ids],dtype='f8')
    assertf(a.shape[:2]==(len(ids),len(SEEDS)) and np.all(np.isfinite(a)),'Invalid measurements')
    return a

def sensitivity(panel,roster):
    if panel=='historical':
        yield 'remove known alias and dual mono',[r['id'] not in ('track_0121123','track_0167505') for r in roster]
    if panel=='replica':
        yield 'remove acoustic flags and dual mono',[not (int(r['dual_mono']) or int(r['acoustic_flag'])) for r in roster]
    if panel=='external':
        yield 'verified two-edition PCM',[r['second_edition']=='identical' for r in roster]
        yield 'no other credited IDs',[not r['other_ids'] for r in roster]
    if panel=='transfer':
        yield 'mastering credit',[bool(int(r['master_credit'])) for r in roster]
        yield 'hip-hop tag',[bool(int(r['hiphop'])) for r in roster]
        yield 'without hip-hop tag',[not int(r['hiphop']) for r in roster]
    if panel in ('external','transfer'):
        yield 'high band above -65 dB',[float(r['hf_db'])>-65 for r in roster]
        seen=set()
        keep=[]
        for r in roster:
            keep.append(r['performer_group'] not in seen)
            seen.add(r['performer_group'])
        yield 'one act per linked performer group',keep

def check_rows(panel,source,fit,spec,signature):
    rows=readcsv(source/panel/'files.csv')
    levels=readcsv(source/panel/'levels.csv')
    names=['codec','id','seed','train','route']
    filemap=keyed(rows,names)
    bits=keyed(levels,names)
    assertf(filemap.keys()==bits.keys(),'Missing per-level observations')
    side={}
    for task in cells(panel):
        _,k,ident,s,a,u,fixed=task
        key=(k,ident,str(s),a,u)
        q=filemap[key]
        model=spec['model'][f'{k}_{s}_{a}_{u}']
        assertf(q['evaluation']==signature and q['cohort']==bits[key]['cohort']==panel and
              q['mode']==str(MODE) and q['group']=='0' and q['individual']=='1' and q['seconds']==str(EXCERPT) and
              q['decoded']==q['fixed']==fixed['container'] and q['pcm']==fixed['clip'] and
              q['frames']==fixed['rows'] and q['fixed_bytes']==fixed['fixed_bytes'] and
              q['model']==model['sha256'] and int(q['model_bytes'])==model['size'] and
              int(q['bytes'])==int(q['payload'])+int(q['framing']) and int(q['payload'])>0 and
              len(q['archive'])==64 and q['levels']==str(K[k]),key)
        assertf(side.setdefault((ident,k),q['framing'])==q['framing'],'Side information differs')
        if a==u:assertf(q['model']==fit[k,s,a]['export'],key)
        else:assertf(filemap[k,ident,str(s),a,a]['first_bits']==q['first_bits'],key)
        v=[float(bits[key][f'l{j+1:02d}']) for j in range(K[k])]
        assertf(min(v)>0 and v[0]==float(q['first_bits']) and abs(sum(v)-float(q['ideal_bits']))<TOL,key)
    assertf(len(rows)==sum(1 for _ in cells(panel)),'Extra observations')
    return filemap,bits

def compute(panel,source,fit,spec,signature,out):
    roster=groups(panel)
    ids=[r['id'] for r in roster]
    assertf(len(ids)==spec['size'][panel]==len(set(r['artist'] for r in roster)),panel)
    b=Draws(len(ids))
    f,v=check_rows(panel,source,fit,spec,signature)
    for k in KINDS:
        def files(arm,what='bytes',route=None):
            return matrix(ids,lambda t,s:f[k,t,str(s),arm,route or arm][what])
        def levels(arm,route=None):
            return matrix(ids,lambda t,s:[v[k,t,str(s),arm,route or arm][f'l{j+1:02d}'] for j in range(K[k])])
        x,y=files('lag'),files('now')
        lengths=files('lag','frames')
        raw=files('lag','fixed_bytes')
        layerx,layery=levels('lag'),levels('now')
        iso=files('lag','model_bytes')
        framing=files('lag','framing')
        assertf(iso.max()==iso.min() and np.array_equal(iso,files('now','model_bytes')),'Unequal weights')
        fixed=iso[0,0]
        delta=layerx-layery
        estimate=estimates(x,y,b)
        common=dict(cohort=panel,codec=k)
        result=dict(common,**estimate,model_bytes=int(fixed),params=int(fit[k,SEEDS[0],'now']['params']),
             lag_bps=8*x.mean()/EXCERPT,now_bps=8*y.mean()/EXCERPT,framing=framing.mean(),
             fixed_bytes=raw.mean(),lag_plus_install=x.sum(0).mean()+fixed,now_plus_install=y.sum(0).mean()+fixed,
             installed_saving_pct=saving(x.sum(0).mean()+fixed,y.sum(0).mean()+fixed),
             ideal_gain_bits_file=delta.sum(-1).mean(),physical_gain_bits_file=(x-y).mean()*8,
             coding_residual_bits_file=(x-y).mean()*8-delta.sum(-1).mean(),
             first_delta_bits_index=delta[:,:,0].sum()/lengths.sum(),
             later_delta_bits_index=delta[:,:,1:].sum()/((K[k]-1)*lengths.sum()),
             status=verdict(estimate) if panel=='external' else 'historical' if panel=='historical' else 'secondary')
        out['main'].append(result)
        for j,s in enumerate(SEEDS):
            out['seeds'].append(dict(common,seed=s,lag_sum=int(x[:,j].sum()),now_sum=int(y[:,j].sum()),
                lag_including_predictor=int(x[:,j].sum()+fixed),now_including_predictor=int(y[:,j].sum()+fixed),
                saving_pct=saving(x[:,j].sum(),y[:,j].sum()),wins=int((x[:,j]>y[:,j]).sum()),
                losses=int((x[:,j]<y[:,j]).sum())))
        for i,t in enumerate(ids):
            out['artists'].append(dict(common,id=t,artist=roster[i]['artist'],lag_bytes=x[i].mean(),
                now_bytes=y[i].mean(),saving_pct=saving(x[i].sum(),y[i].sum()),wins=int((x[i]>y[i]).sum()),
                loss_seeds=int((x[i]<y[i]).sum()),min_saving=saving(x[i],y[i]).min(),
                max_saving=saving(x[i],y[i]).max()))
        for j in range(K[k]):
            lx,ly=layerx[:,:,j]/lengths,layery[:,:,j]/lengths
            a,c=b.sums(lx-ly)
            clo,chi=np.quantile(c/lx.size,[.025,.975])
            out['depth'].append(dict(common,level=j+1,lag_bits_index=lx.mean(),now_bits_index=ly.mean(),
                     delta_bits_index=(lx-ly).mean(),cross95_lo=clo,cross95_hi=chi,
                     delta_bits_file=delta[:,:,j].mean(),seed_sd=(lx-ly).mean(0).std(ddof=1)))
        for label,mask in sensitivity(panel,roster):
            n=sum(mask)
            value=saving(x[mask].sum(),y[mask].sum()) if n else ''
            out['sensitivity'].append(dict(common,restriction=label,artists=n,saving_pct=value,
                       change_pp=value-estimate['saving_pct'] if n else ''))
        if panel=='external':
            for a,u in [('now','lag'),('lag','now')]:
                m=files(a)
                altered=files(a,route=u)
                shift=levels(a,u)-levels(a)
                assertf(not np.any(shift[:,:,0]),'First-level switch effect')
                stats=estimates(m,altered,b)
                out['swaps'].append(dict(common,trained=a,changed_to=u,matched_bytes=m.mean(),
                    swapped_bytes=altered.mean(),penalty_pct=-stats['saving_pct'],
                    penalty95_lo=-stats['cross95_hi'],penalty95_hi=-stats['cross95_lo'],
                    penalty_seed_sd=stats['seed_sd'],first_bits_index=0.,
                    later_penalty_bits_index=shift.sum()/((K[k]-1)*lengths.sum()),
                    more_bytes_artists=stats['losses'],same_bytes_artists=stats['ties'],
                    fewer_bytes_artists=stats['wins']))
    if panel in BENCH:
        cpu(panel,source,f,ids,b,out,signature)
def cpu(panel,source,files,ids,b,out,signature):
    device=sha(source/'device.json')
    rows=readcsv(source/panel/'timing.csv')
    ref=keyed(rows,['codec','id','seed','arm','repeat'])
    order=[r['id'] for r in timing_groups(panel)]
    repeated=order[:12]
    expected=(len(ids)+2*len(repeated))*len(SEEDS)*len(KINDS)*2
    assertf(len(rows)==expected,'Timing observations')
    for k in KINDS:
        def seconds(u,rep=0,field='cpu_ns'):
            def one(t,s):
                r=ref[k,t,str(s),u,str(rep)]
                q=files[k,t,str(s),u,u]
                j=order.index(t)
                start=(j+SEEDS.index(s)+rep)%2
                assertf(r['device']==device and r['cohort']==panel and int(r['rank'])==j and
                 r['evaluation']==signature and r['source']==q['fixed'] and r['archive']==q['archive']
                 and int(r['order'])==(ARMS.index(u)-start)%2 and int(r[field])>0,r)
                return int(r[field])
            return matrix(ids if rep==0 else repeated,one)*1.e-9
        def report(condition,trials):
            dx=Draws(len(repeated)) if trials==3 else b
            def measure(arm,field):
                a=seconds(arm,0,field)
                if trials==1:return a
                return np.median(np.stack([a[[ids.index(t) for t in repeated]],
                                          seconds(arm,1,field),seconds(arm,2,field)]),axis=0)
            x,y=[measure(a,'cpu_ns') for a in ('lag','now')]
            wx,wy=[measure(a,'wall_ns') for a in ('lag','now')]
            z=estimates(x,y,dx)
            out['cpu'].append(dict(cohort=panel,codec=k,condition=condition,artists=len(x),
                  seeds=x.shape[1],reps=trials,lag_cpu_s=np.median(x),now_cpu_s=np.median(y),
                  lag_wall_s=np.median(wx),now_wall_s=np.median(wy),cpu_ratio=y.sum()/x.sum(),
                  ratio_artist95_lo=1-z['artist95_hi']/100,ratio_artist95_hi=1-z['artist95_lo']/100,
                  ratio_cross95_lo=1-z['cross95_hi']/100,ratio_cross95_hi=1-z['cross95_lo']/100,
                  ratio_seed_sd=z['seed_sd']/100,wall_ratio=wy.sum()/wx.sum(),
                  lag_cpu_per_s=np.median(x)/EXCERPT,now_cpu_per_s=np.median(y)/EXCERPT,
                  cpu_now_faster=int((x>y).sum()),cells=x.size))
            if trials==1:
                for j,s in enumerate(SEEDS):
                    out['cpu_seeds'].append(dict(cohort=panel,codec=k,seed=s,ratio=y[:,j].sum()/x[:,j].sum(),
                         lag=np.median(x[:,j]),now=np.median(y[:,j])))
        report('all, first pass',1)
        report('median of three',3)
def export(source,lockfile,outdir,panels):
    lock=read(lockfile)
    spec=lock['spec']
    assertf(spec['seeds']==list(SEEDS) and spec['schema']=='WF1.0' and spec['mode']==256 and spec['group']==0,
            'Scope')
    for path,expected in spec['configs'].items():
        assertf(sha(ROOT/path)==expected,('Input listed in evaluation lock changed',path))
    fit=primaries()
    out={label:[] for label in ('main','seeds','artists','depth','swaps','sensitivity','cpu','cpu_seeds')}
    for panel in panels:
        compute(panel,source,fit,spec,sha(lockfile),out)
        print(at(),panel,'analyzed',flush=True)
    for label,rows in out.items():
        if rows:
            formatted=[{k:format(v,'.12g') if isinstance(v,(float,np.floating)) else v for k,v in q.items()} for q in rows]
            writerows(outdir/(label+'.csv'),formatted)
    main=[q for q in out['main'] if q['cohort']=='external']
    if main:
        assertf(len(main)==3,'Missing codec')
        size=min(q['artists'] for q in main)
        ok=bool(size>=24 and min(q['adjusted_lo'] for q in main)>0)
        verdicts=dict(artists=int(size),scope='external only',directional_all_three=ok,
                      above_one_point_all_three=bool(ok and min(q['adjusted_lo'] for q in main)>1),
                      bootstrap=NBOOT,seed=BOOTSEED,per_codec_confidence=1-1/60,
                      statuses={q['codec']:q['status'] for q in main})
        save(outdir/'decision.json',verdicts)
        print(verdicts,flush=True)
    for r in out['main']:
        print(r['cohort'],r['codec'],round(r['saving_pct'],5),round(r['adjusted_lo'],5),
              round(r['adjusted_hi'],5),r['losses'],'artist reversals')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--input',type=Path,default=score_root())
    p.add_argument('--output',type=Path,default=RESULT/'tables')
    p.add_argument('--lock',type=Path,default=PUBLIC_LOCK)
    p.add_argument('--cohorts',nargs='+',default=COHORTS,choices=COHORTS)
    args=p.parse_args()
    export(args.input,args.lock,args.output,tuple(args.cohorts))
