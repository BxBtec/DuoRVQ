"""Reconstruct the earlier SpectroStream pilot without audio, private models or NumPy."""
import math
from collections import Counter
import mp3_panel as p
from common_wf import SEEDS, ARMS, assertf, readcsv
from base import SEEDS_MINI, FORMATS, roster, jamendo
from resumen import tables

DATA=p.PILOT/'resultados'


def check_table(name, rows):
    expected=readcsv(DATA/name)
    assertf(len(expected)==len(rows),name)
    for a,b in zip(expected,rows,strict=True):
        assertf(set(a)==set(b),name)
        for key,value in b.items():
            ok=(math.isclose(float(a[key]),value,abs_tol=1e-10,rel_tol=1e-12)
                if isinstance(value,float) else a[key]==str(value))
            assertf(ok,(name,key,a[key],value))


def verified():
    sources=p.roster()
    spec={r['id']:r for r in sources}
    refs=roster()
    assertf([r['id'] for r in refs]==list(spec),'Pilot roster')
    assertf(Counter(r['split'] for r in refs)==dict(train=10,dev=2,test=8),'Pilot partitions')
    for r in refs:
        x=spec[r['id']]
        assertf(x['split']==r['split'] and x['group']==r['group'] and r['ss']==x['wav_ss']==x['flac_ss']
                and x['mp3_ss']!=r['ss'] and 0<int(x['changed_indices'])<=54000,r['id'])
    extra={r['id']:r for r in jamendo()}
    prior={(r['id'],r['seed'],r['train']):r for panel in ('external','replica')
           for r in readcsv(p.RESULT/'primary'/panel/'files.csv')
           if r['codec']=='ss' and r['train']==r['route']}
    fitted=readcsv(DATA/'ajustes.csv')
    assertf(len(fitted)==12 and all(r['codec']=='ss' and int(r['params'])==5268480
            and int(r['steps'])==420 for r in fitted),'Fit grid')
    models={(q['source'],q['seed'],q['arm']):q['export'] for q in fitted}
    models.update({('WF1',q['seed'],q['arm']):q['export']
                   for q in readcsv(p.RESULT/'training.csv') if q['codec']=='ss'})
    assertf(len(models)==28,'Matched model pairs')
    records=readcsv(DATA/'archivos.csv')
    index={(r['id'],r['fit'],r['seed'],r['test'],r['arm']):r for r in records}
    assertf(len(records)==len(index)==1360,'Pilot coverage')
    expected=set()
    for i in [*spec,*extra]:
        versions=('jamendo',) if i in extra else FORMATS
        fits=('WF1',*FORMATS) if i in extra or spec[i]['split']=='test' else ('WF1',)
        for fit in fits:
            for seed in (SEEDS if fit=='WF1' else SEEDS_MINI):
                for arm in ARMS:
                    for test in versions:
                        key=(i,fit,str(seed),test,arm)
                        expected.add(key)
                        q=index[key]
                        fixed=extra[i]['container'] if i in extra else spec[i][test+'_ss']
                        assertf(q['ss']==q['decoded']==fixed and q['model']==models[fit,str(seed),arm]
                                and int(q['bytes'])>0,key)
                        if test=='flac':
                            wav=index[i,fit,str(seed),'wav',arm]
                            assertf(wav['archive']==q['archive'] and wav['bytes']==q['bytes'],key)
                        if fit=='WF1' and test!='mp3':
                            old=prior[i,str(seed),arm]
                            assertf(all(old[k]==q[k] for k in ('model','archive','bytes'))
                                    and old['fixed']==fixed,('WF1 anchor',key))
    assertf(set(index)==expected,'Unexpected condition')
    control=readcsv(DATA/'control.csv')
    assertf(len(control)==2 and {r['source'] for r in control}=={'wav','mp3'},'Rerun control')
    for r in control:
        raw=spec[r['id']]
        assertf(r['as_wav']==r['as_flac']==raw[r['source']+'_pcm']
                and r['reference']==r['fresh']==raw[r['source']+'_ss'],'Container control')
    comparisons,tracks=tables(records)
    check_table('resumen.csv',comparisons)
    check_table('por_tema.csv',tracks)
    changes=0
    for i in spec:
        for seed in SEEDS:
            def costs(version):
                return [int(index[i,'WF1',str(seed),version,a]['bytes']) for a in ('now','lag')]
            a,b=costs('wav')
            c,d=costs('mp3')
            changes+=c*b<a*d
    original=[t for t in tracks if t['fit']=='WF1']
    by={r['fit']+'/'+r['panel']+'/'+r['test']:r for r in comparisons}
    assertf(len(by)==49 and len(original)==20,'Pilot tables')
    return dict(summary=by,records={t['id']:t for t in original},better_cells=changes,
                improved=sum(t['shift_pp']>0 for t in original),
                flips=sum(t['wav_pct']<0<t['mp3_pct'] for t in original),
                index_changes=sum(int(r['changed_indices']) for r in sources),
                index_count=len(sources)*54000, total_files=len(records))


if __name__=='__main__':
    data=verified()
    print('SpectroStream pilot. Verified',data['total_files'],'files and',len(data['summary']),'contrasts.')
    print('Recordings improved',data['improved'],'sign reversals',data['flips'],
          'improved track and seed cells',data['better_cells'])
