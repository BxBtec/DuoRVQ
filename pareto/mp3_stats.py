"""P2 paired file-size and descriptive timing analysis, with linked-performer bootstrap."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, timedelta
import io
import math
from pathlib import Path
import statistics
import mp3_panel as p
import mp3_clock as clock
import mp3_pilot as pilot
import mp3_sources
import evidence
from common_wf import assertf, read, put, sha, encode

SEAL='7698dac170a882f5fd7b8776d752c9fa6c3904c2e880480627174a916863525c'
DRAWS=50000
SEED=20261221
SUBSETS=('all','wav4','matched16')
CLASSES=('original','mp3')
QUANTITIES=('original_pct','mp3_pct','shift_pp')
TIMERS=tuple(f'{a}_{name}_ns' for a in p.ARMS for name in ('cpu','wall'))
CHANGES=[f'changed_l{k}' for k in range(1,5)]
FIELDS=['id','version','seal','pcm','reference','f32','fixed_bytes','lm_restored','ec6x_restored',
        'lm_hash','ec6x_hash','lm_bytes','ec6x_bytes','lm_f32','ec6x_f32',*CHANGES]
CLOCK_FIELDS=['seq','repeat','id','version','first','started','ended','plan','device',
              'lm_hash','ec6x_hash','lm_f32','ec6x_f32',*TIMERS]


def percentage(base,ours):
    return 100*(base-ours)/base


def strict_csv(path,keys,n,ints):
    with path.open(newline='',encoding='utf-8') as f:
        reader=csv.DictReader(f,strict=True)
        assertf(sorted(reader.fieldnames)==sorted(keys),('Columns',path.name))
        rows=list(reader)
    assertf(len(rows)==n,('Coverage',path.name))
    for r in rows:
        assertf(set(r)==set(keys) and all(r.values()),'Missing or extra field')
        for k in ints:
            v=r[k]
            assertf(v.isascii() and v.isdecimal() and str(int(v))==v,('Invalid integer',k))
            r[k]=int(v)
    return rows


def raw_files(folder):
    panel=p.roster()
    assertf(p.plan(panel)==SEAL,'Plan seal')
    env=read(folder/'environment.json')
    assertf(env['plan']==SEAL and env['device']=='cpu' and env['intra_op']==env['inter_op']==1
            and env['threads']==dict.fromkeys(p.b.THREADS,'1') and env['packages']['encodec']=='0.1.1',
            'Device budget')
    raw=strict_csv(folder/'files.csv',FIELDS,40,['lm_bytes','ec6x_bytes','fixed_bytes',*CHANGES])
    pairs={}
    for i,r in enumerate(panel):
        pair=raw[2*i:2*i+2]
        for entry,v in zip(pair,CLASSES,strict=True):
            p.check_record(entry,r,v,SEAL)
            pairs[r['id'],v]=entry
        a,x=pair
        assertf(all(a[k]==x[k] and 0<=x[k]<=p.ROWS for k in CHANGES)
                and sum(x[k] for k in CHANGES)>0 and a['reference']!=x['reference'],
                ('Index change',r['id']))
    return panel,pairs,env


def raw_times(folder,panel,pairs):
    code=read(folder/'clock.json')
    assertf(code['environment']==sha(folder/'environment.json') and code['seal']==SEAL
            and code['driver']==sha(Path(clock.__file__)) and
            code['warmup']==read(p.b.HERE/'results/warmup.json'),'P2 clock identity')
    clocks=strict_csv(folder/'clocks.csv',CLOCK_FIELDS,80,['seq','repeat',*TIMERS])
    device=sha(folder/'clock.json')
    last=datetime.fromisoformat(read(p.PLAN)['utc'])
    by=defaultdict(list)
    for r,t in zip(clocks,p.jobs(panel),strict=True):
        key=t['id'],t['version']
        clock.check(r,t,pairs[key],SEAL,device)
        a,z=[datetime.fromisoformat(r[k]) for k in ('started','ended')]
        assertf(a.utcoffset()==z.utcoffset()==timedelta(0) and last<=a<=z and
                (z-a).total_seconds()+1 >= (r['lm_wall_ns']+r['ec6x_wall_ns'])/1e9,'P2 clock alignment')
        last=z
        by[key].append(r)
    assertf(len(by)==40 and all([r['repeat'] for r in reads]==[0,1] and
            set(q['first'] for q in reads)==set(p.ARMS) for reads in by.values()),'Pass order')
    return by


def select(rows,subset):
    if subset=='all':
        return rows
    primary={'wav4':'wav','matched16':'flac'}[subset]
    return [r for r in rows if r['primary']==primary]


def individual(panel,pairs,times=None):
    records=[]
    for r in panel:
        i=r['id']
        x={key:r[key] for key in ('id','artist','group','primary')}
        x.update({k:pairs[i,'mp3'][k] for k in CHANGES})
        x['changed']=sum(x[k] for k in CHANGES)
        for v in CLASSES:
            source=pairs[i,v]
            for arm in p.ARMS:
                x[v+'_'+arm]=source[arm+'_bytes']
            x[v+'_pct']=percentage(source['lm_bytes'],source['ec6x_bytes'])
        x['shift_pp']=x['mp3_pct']-x['original_pct']
        if times is not None:
            for v in CLASSES:
                for k in TIMERS:
                    x[v+'_'+k[:-3]]=sum(y[k] for y in times[i,v])/2e9
        records.append(x)
    return records


def aggregate(records):
    stats=dict(n=len(records),groups=len(set(r['group'] for r in records)))
    for v in CLASSES:
        for a in p.ARMS:
            stats[v+'_'+a]=sum(r[v+'_'+a] for r in records)
        stats[v+'_pct']=percentage(stats[v+'_lm'],stats[v+'_ec6x'])
        stats[v+'_wins']=sum(r[v+'_ec6x']<r[v+'_lm'] for r in records)
        stats[v+'_ties']=sum(r[v+'_ec6x']==r[v+'_lm'] for r in records)
    stats['shift_pp']=stats['mp3_pct']-stats['original_pct']
    # Exact cross-products avoid treating a rounded equality as a win.
    gains=[r['original_ec6x']*r['mp3_lm']-r['mp3_ec6x']*r['original_lm'] for r in records]
    stats.update(up=sum(g>0 for g in gains),same=gains.count(0),down=sum(g<0 for g in gains),
                 median_pp=statistics.median(r['shift_pp'] for r in records))
    for a in p.ARMS:
        stats[a+'_shrink_pct']=percentage(stats['original_'+a],stats['mp3_'+a])
    stats.update(changed=sum(r['changed'] for r in records),indices=p.ROWS*p.LEVELS*len(records))
    return stats


def intervals(records,by):
    import numpy as np
    groups=defaultdict(lambda:[0]*4)
    cols=[v+'_'+a for v in CLASSES for a in p.ARMS]
    for r in records:
        for j,k in enumerate(cols):
            groups[r[by]][j]+=r[k]
    m=np.array([groups[g] for g in sorted(groups)],dtype=np.int64)
    n=len(m)
    rng=np.random.default_rng(SEED)
    a,b,c,d=m[rng.integers(n,size=(DRAWS,n))].sum(axis=1).T
    x=100*(a-b)/a
    y=100*(c-d)/c
    limits=np.quantile(np.stack([x,y,y-x]),[.025,.975],axis=1,method='linear')
    return {k:[round(float(t),10) for t in bounds] for k,bounds in zip(QUANTITIES,limits.T,strict=True)}


def time_summary(panel,times):
    out=[]
    for subset in SUBSETS:
        selected=select(panel,subset)
        for v in CLASSES:
            for metric in ('cpu','wall'):
                for tag,parts in [('average',(0,1)),('first',(0,)),('second',(1,))]:
                    def sums(arm):
                        return [sum(times[r['id'],v][z][arm+'_'+metric+'_ns'] for z in parts)
                                for r in selected]
                    lm,x=[sums(arm) for arm in p.ARMS]
                    n=len(selected)
                    out.append(dict(subset=subset,version=v,clock=metric,passes=tag,n=n,
                               lm_mean_s=sum(lm)/(n*len(parts)*1e9),ec6x_mean_s=sum(x)/(n*len(parts)*1e9),
                               saving_pct=percentage(sum(lm),sum(x)),faster=sum(b<a for a,b in zip(lm,x)),
                               ties=sum(a==b for a,b in zip(lm,x))))
    return out


def analyze(folder,recompute=False,storage_only=False):
    panel,pairs,env=raw_files(folder)
    times=None if storage_only else raw_times(folder,panel,pairs)
    records=individual(panel,pairs,times)
    primary={g:aggregate(select(records,g)) for g in SUBSETS}
    groups=sorted({r['group'] for r in records})
    influence={g:aggregate([r for r in records if r['group']!=g])['shift_pp'] for g in groups}
    if recompute:
        limits={k:intervals(records,k) for k in ('group','id')}
    else:
        limits=read(folder/'estimates.json')['intervals']
        assertf(set(limits)=={'group','id'},'Bootstrap units')
        for part in limits.values():
            assertf(set(part)==set(QUANTITIES) and
                    all(len(band)==2 and all(math.isfinite(x) for x in band) and band[0]<=band[1]
                        for band in part.values()),'Interval dimensions')
    evidence=dict(plan=SEAL,files=sha(folder/'files.csv'),environment=sha(folder/'environment.json'),
                  subsets=primary,intervals=limits,omit_group_pp=influence,
                  bootstrap=dict(seed=SEED,draws=DRAWS),recordings=len(records))
    timing=[]
    if times is not None:
        timing=time_summary(panel,times)
        evidence.update(clocks=sha(folder/'clocks.csv'),clock=sha(folder/'clock.json'),timed_outputs=160)
    history=pilot.verified()
    models=model_inventory()
    return dict(estimates=evidence,tracks=records,timing=timing,ss=history,cpu=env['cpu'],
                formats=mp3_sources.verified(),models=models)


def model_inventory():
    return evidence.check_models(read(evidence.DATA/'models.json'))


def csv_bytes(rows):
    out=io.StringIO()
    wr=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    wr.writeheader()
    for row in rows:
        wr.writerow({k:f'{v:.10f}' if isinstance(v,float) else v for k,v in row.items()})
    return out.getvalue().encode()


def documents(d,folder=p.DIR):
    from mp3_report import markdown, local_links
    body=markdown(d)
    if folder.resolve()==(p.RUN/'export').resolve():
        body=local_links(body,p.DIR,folder)
    return {'estimates.json':encode(d['estimates']),'tracks.csv':csv_bytes(d['tracks']),
            'timing.csv':csv_bytes(d['timing']),'REPORT.md':body.encode()}


def verified(folder=p.DIR,recompute=False):
    d=analyze(folder,recompute)
    for name,data in documents(d,folder).items():
        assertf(data==(folder/name).read_bytes(),('P2 analysis differs',name))
    return d


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['audit','stats','analyze','sizes'])
    args=parser.parse_args()
    folder=p.RUN/'export'
    if args.action in ('analyze','sizes'):
        assertf(folder.resolve()!=p.DIR.resolve(),'Do not replace shipped evidence')
        d=analyze(folder,True,storage_only=args.action=='sizes')
        if args.action=='analyze':
            for name,data in documents(d,folder).items():
                put(folder/name,data)
            verified(folder)
    else:
        d=verified(recompute=args.action=='stats')
    s=d['estimates']['subsets']['all']
    print('P2 saving over official LM. Original %.6f%%, MP3 %.6f%%. Change %+.6f pp.'%
          (s['original_pct'],s['mp3_pct'],s['shift_pp']))
    print('Improved / tied / declined',s['up'],s['same'],s['down'])
    print('Performer-group interval',d['estimates']['intervals']['group']['shift_pp'])
    if d['timing']:
        print('80 timed pairs verified, 160 waveform checks.')


if __name__=='__main__':
    main()
