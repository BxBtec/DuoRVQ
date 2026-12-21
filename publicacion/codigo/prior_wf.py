"""Separate, exploratory 128-artist evidence and the EC6P system comparison."""
from common_wf import *
import argparse
import numpy as np

DIR=RESULT/'previo'
E=F/'estudio'
PROFILES={'ec':('time128','ec128'),'ss':('sst128','ss128'),'mn':('mnt96','mn96')}
SYSTEM={'official':'LM','final_ec256c_4519_00':'EC6P','meta8_256_00':'meta8'}

def record():
    # Only needed to transcribe from the private historical workspace.
    source=readcsv(E/'measurements.csv')
    index={(int(r['artist']),r['profile']):r for r in source}
    assertf(len(source)==len(index)==1280,'Exploratory files')
    artists=sorted(r['artist'] for r in readcsv(RESULT/'cohorts/historical.csv'))
    out=[]
    for k,pair in PROFILES.items():
        methods={'final_'+q+'_256_00':q for q in pair}
        if k=='ec':methods.update(SYSTEM)
        for r in readcsv(ROOT/'06_pareto/resultados/exacto'/k/'files.csv'):
            m=r['method']
            if m not in methods:continue
            profile=methods[m]
            i=artists.index(r['artist'])+1
            q=index[i,profile]
            ident=r['id']
            legacy=WORK/'scores/test'/k/ident/m
            binary=legacy.with_suffix('.bin')
            weights=WORK/'models'/(r['model']+'.rvq') if r['model'] else WORK/'torch/hub/checkpoints/encodec_lm_48khz-7add9fc3.th'
            assertf(sha(binary)==r['file_sha'] and binary.stat().st_size==int(q['bytes'])==int(r['bytes'])
                    and sha(weights)==r['model_sha'] and str(weights.stat().st_size)==r['model_bytes']==q['model_bytes'],
                    (ident,m))
            if profile=='LM':
                lm=read(TOKENS/'test'/(ident+'.lm.json'))
                assertf(lm['decoded_f32_sha']==r['audio_sha'] and lm['lm_sha']==r['file_sha']
                    and lm['file_sha']==r['base_sha'] and lm['lm_bytes']==int(r['bytes']),ident)
            if q['cpu_s']:
                b=read(WORK/'bench/ec_test'/ident/(m+'.json'))
                assertf(b['file_hash']==r['file_sha'] and b['cpu_s']==float(q['cpu_s'])
                    and b['audio_hash']==read(TOKENS/'test'/(ident+'.lm.json'))['decoded_f32_sha'],ident)
            out.append(dict(artist=r['artist'],id=ident,ordinal=i,codec=k,profile=profile,method=m,
                model=r['model_sha'],predictor_bytes=r['model_bytes'],reference=r['base_sha'],
                archive=r['file_sha'],bytes=r['bytes'],verification=r['verified'],pcm=r['pcm_sha'],
                decoded_f32=r['audio_sha'],playback_cpu=q['cpu_s'],mode=r['mode']))
    path=DIR/'measurements.csv'
    print('Transcribed',len(out),'files',writerows(path,sorted(out,key=lambda r:(r['ordinal'],r['profile']))))

def main(dest):
    rows=readcsv(DIR/'measurements.csv')
    readings=readcsv(DIR/'lecturas.csv')
    individuals={(r['artist'],r['profile']):r for r in readings}
    labels=sorted(readcsv(RESULT/'cohorts/historical.csv'),key=lambda q:q['artist'])
    fixed={k:{r['id']:r['container'] for r in readcsv(RESULT/'cohorts'/('historical-'+k+'.csv'))} for k in KINDS}
    assertf(len(individuals)==len(readings)==768 and len(rows)==1152 and len(labels)==128,'Missing evidence')
    table={}
    for r in rows:
        i=int(r['ordinal'])
        src=labels[i-1]
        t=r['profile']
        assertf((t,i) not in table and r['artist']==src['artist'] and r['id']==src['id']
               and r['pcm']==src['pcm'] and r['reference']==fixed[r['codec']][r['id']],t)
        if t not in SYSTEM.values():
            q=individuals[str(i),t]
            assertf(q['reference']==q['individual']==r['reference'] and q['archive']==r['archive']
                    and r['bytes']==q['bytes'] and r['model']==q['model'] and r['mode']=='256',t)
        if t=='LM':assertf(r['verification']=='same_f32_pcm' and len(r['decoded_f32'])==64,r)
        if t=='EC6P':assertf(r['verification']=='single' and r['mode']=='4519',r)
        table[t,i]=r
    draws=np.random.default_rng(20261219).integers(0,128,(20000,128))
    def vec(t):return np.array([int(table[t,i]['bytes']) for i in range(1,129)])
    def predictor(t):
        sz,={int(table[t,i]['predictor_bytes']) for i in range(1,129)}
        assertf(len({table[t,i]['model'] for i in range(1,129)})==1,t)
        return sz
    summary=[]
    for k,(a,b) in [*PROFILES.items(),('ec',('LM','EC6P'))]:
        system=a=='LM'
        if not system:
            cfg,target=[read(E/'configs'/(q+'.json')) for q in (a,b)]
            assertf({f for f in set(cfg)|set(target) if cfg.get(f)!=target.get(f)}=={'name','cross','params'}
                and not cfg['cross'] and target['cross'] and cfg['seed']==8128,(a,b))
        x,y=vec(a),vec(b)
        lo,hi=np.quantile(100*(x-y)[draws].sum(1)/x[draws].sum(1),[.025,.975])
        summary.append(dict(codec=k,comparison='whole system' if system else 'unmatched capacity',
            control=a,treatment=b,control_sum=int(x.sum()),treatment_sum=int(y.sum()),
            control_mean=x.mean(),treatment_mean=y.mean(),saving_pct=100*(x-y).sum()/x.sum(),
            artist95_lo=lo,artist95_hi=hi,positive=int((x>y).sum()),artists=len(x),
            control_predictor=predictor(a),treatment_predictor=predictor(b),
            extra_parameters='' if system else target['params']-cfg['params'],
            extra_bytes=predictor(b)-predictor(a),library_saving=(x-y).sum()+predictor(a)-predictor(b)))
    timed=[]
    for t in ('LM','meta8','EC6P'):
        subset={i:float(table[t,i]['playback_cpu']) for i in range(1,129) if table[t,i]['playback_cpu']}
        if t=='LM':ids=set(subset)
        assertf(set(subset)==ids and len(subset)==12,'Playback roster')
        timed.append(dict(profile=t,artists=12,playback_median_s=np.median(list(subset.values())),
                          predictor_bytes=predictor(t),mean_bytes=vec(t).mean()))
    for name,items in [('contrasts',summary),('playback',timed)]:
        path=dest/(name+'.csv')
        writerows(path,items)
        assertf(sha(path)==sha(DIR/path.name),('Previous table',path))
        print(name,len(items),sha(path))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--record',action='store_true')
    a=p.parse_args()
    if a.record:record()
    main(DIR if a.record else X/'prior-check')
