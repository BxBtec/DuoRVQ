"""Read immutable point measurements without PyTorch, NumPy, audio or a network."""
import argparse, math, statistics, sys
from collections import Counter
from pathlib import Path
import benchmark as b
from common_wf import read, readcsv, sha, assertf

DATA=b.HERE/'results'
SEAL='9239673de8aaba75c6afab5c39e18a59fee604d601baaeb7d351442e683f37a8'
ORDER=('historical','replica','external','transfer')
VALUES=('bytes','cpu','wall')
NAMES={'historical':'Original Jamendo','replica':'Reserved Jamendo',
       'external':'Pueblo Nuevo','transfer':'blocSonic','validation':'Three validation sets'}


def gain(a,x):
    return (a-x)*100/a


def check_models(d):
    meta=read(b.OUT/'engines.json')
    synth=read(b.ROOT/'publicacion/protocolo/frozen-codecs.json')['ec']
    assertf((d['shared_bytes'],d['lm_bytes'],d['ec6x_bytes'])==
            (synth['bytes'][b.EC.name],meta['sizes']['lm'],meta['sizes']['ec6x']),'Model sizes')
    assertf((d['lm_heads'],d['used_heads'])==(16,4),'LM level counts')
    tensors=d['lm_tensors']
    assertf(len(tensors)==len(set(t['key'] for t in tensors))==110,'Missing LM tensor')
    groups=Counter()
    for t in tensors:
        kind=t['key'].split('.')
        assertf(t['numel']==math.prod(t['shape']) and t['numel']>0 and t['dtype']=='float32', 'Tensor size')
        if kind[0]=='transformer': used=True
        else:
            assertf(kind[0] in ('emb','linears') and 0<=int(kind[1])<16,'Unexpected tensor')
            used=int(kind[1])<4
        assertf(t['active']==used,'Active head mask')
        groups[kind[0],used]+=t['numel']
    assertf(groups['emb',True]==4*1025*200 and groups['linears',True]==4*1024*201,'Head sizes')
    assertf(groups['emb',False]==3*groups['emb',True] and
            groups['linears',False]==3*groups['linears',True],'Unused heads')
    active=sum(v for (k,use),v in groups.items() if use)
    assertf(sum(groups.values())==d['lm_parameters'] and active==d['lm_four_parameters'] and
            4*active==d['lm_four_fp32_bytes'] and 4*d['lm_parameters']<=d['lm_bytes'],'FP32 budget')
    fitted=read(b.OUT/'provenance.json')['models']
    pair=fitted['final_pair320']['config']
    ex=d['ec6x_experts']
    assertf([p['key'] for p in ex]==pair['experts'] and [p['sha256'] for p in ex]==pair['sha'],'Expert identity')
    for p in ex:
        assertf(p['numel']==fitted[p['key']]['config']['params'] and p['bytes']>0,'Expert count')
    assertf(d['ec6x_header_bytes']==22 and sum(p['bytes'] for p in ex)+22==d['ec6x_bytes'] and
            sum(p['numel'] for p in ex)==d['ec6x_parameters'],'Two-expert size')
    return {k:v for k,v in d.items() if k!='lm_tensors'}


def inputs(src=DATA):
    rows=b.audit()
    assertf(b.verified_plan(rows)==SEAL,'Changed playback plan')
    models=check_models(read(src/'models.json'))
    machine=read(src/'device.json')
    assertf(machine['plan']==SEAL and machine['device']=='cpu' and
            machine['threads']==dict.fromkeys(b.THREADS,'1') and
            machine['intra_op']==machine['inter_op']==1 and
            machine['packages']['encodec']=='0.1.1','Machine record')
    warm=read(src/'warmup.json')
    assertf(warm['reference']==read(b.PLAN)['spec']['warmup']['container'] and
            all(len(h)==64 for h in warm.values()),'Development warm-up')
    return rows,models,machine


def point(rows,metric):
    """All percentages have the reference sum in their denominator."""
    a=[r['lm_'+metric] for r in rows]
    x=[r['ec6x_'+metric] for r in rows]
    n=len(a)
    assertf(n>0 and min(a+x)>0, 'Missing or nonpositive costs')
    wins=sum(v<w for v,w in zip(x,a))
    ties=sum(v==w for v,w in zip(x,a))
    paired=[gain(u,v) for u,v in zip(a,x)]
    return dict(n=n,lm_sum=sum(a),ec6x_sum=sum(x),lm_median=statistics.median(a),
                ec6x_median=statistics.median(x),gain=gain(sum(a),sum(x)),
                wins=wins,ties=ties,losses=n-wins-ties,
                min=min(paired),median=statistics.median(paired),max=max(paired))


def archive_rows(rows):
    return [dict(id=r['id'],artist=r['artist'],group=r['group'],panel=r['panel'],
        lm_bytes=int(r['lm_bytes']),ec6x_bytes=int(r['ec6x_bytes'])) for r in rows]


def select(rows,panel):
    return [r for r in rows if (r['panel'] in b.VALIDATION if panel=='validation' else r['panel']==panel)]


def original(rows):
    prev={r['id']:r for r in readcsv(b.RESULT/'previo/measurements.csv')
          if r['profile']=='LM' and r['playback_cpu']}
    hist={r['id']:r for r in readcsv(b.OUT/'history.csv') if r['ec6x_historical_cpu_s']}
    assertf(set(prev)==set(hist) and len(prev)==12,'Historical timing selection')
    subset=[]
    for r in archive_rows(rows):
        k=r['id']
        if k in hist:
            assertf(prev[k]['archive']==hist[k]['lm_hash'] and prev[k]['decoded_f32']==hist[k]['f32'],
                    'Mismatched historical item')
            subset.append(dict(r,lm_cpu=float(prev[k]['playback_cpu']),ec6x_cpu=float(hist[k]['ec6x_historical_cpu_s'])))
    cpu=point(subset,'cpu')
    old=read(b.OUT/'decision.json')
    tab=readcsv(b.RESULT/'previo/playback.csv')
    ref=next(t for t in tab if t['profile']=='LM')
    assertf(cpu['lm_median']==float(ref['playback_median_s']) and
        cpu['ec6x_median']==old['original_playback_median_s'],'Historical median')
    return subset


def old_summary(rows):
    pts=archive_rows(rows)
    q=readcsv(b.OUT/'summary.csv')
    assertf([r['panel'] for r in q]==list(ORDER),'Collections changed')
    out={}
    for r in q:
        panel=r['panel']
        part=select(pts,panel)
        p=point(part,'bytes')
        assertf((p['n'],p['lm_sum'],p['ec6x_sum'],p['wins'],p['ties'],p['losses'])==
            tuple(int(r[k]) for k in ('n','lm_bytes','ec6x_bytes','wins','ties','losses')) and
            math.isclose(p['gain'],float(r['saving_pct']),abs_tol=1e-12),panel)
        p['ci']=[float(r[k]) for k in ('artist95_lo','artist95_hi')]
        if panel!='historical':p['adjusted']=[float(r[k]) for k in ('adjusted_lo','adjusted_hi')]
        out[panel]=p
    p=point(select(pts,'validation'),'bytes')
    lib=read(b.OUT/'decision.json')['validation_library']
    assertf((p['lm_sum'],p['ec6x_sum'],p['wins'])==(lib['lm_bytes'],lib['ec6x_bytes'],lib['wins']),'Library')
    out['validation']=p
    return out


def legacy_payload():
    rows,models,machine=inputs()
    history=original(rows)
    cpu={x['id']:x for x in history}
    pts=[cpu.get(r['id'],r) for r in archive_rows(rows)]
    samples={key:dict(bytes=t) for key,t in old_summary(rows).items()}
    earlier=dict(cpu=point(history,'cpu'),bytes=point(history,'bytes'))
    samples['historical']['cpu']=earlier['cpu']
    return dict(version=1,models=models,chip=machine['cpu'],records=pts,summary=samples,
                historical=earlier,control=readcsv(b.RESULT/'previo/playback.csv'))


def main():
    d=legacy_payload()
    s=d['summary']['validation']['bytes']
    t=d['historical']['cpu']
    m=d['models']
    print('File savings on %d validation tracks %.6f%%' % (s['n'],s['gain']))
    print('Historical playback medians on %d, LM %.6f s and EC6X %.6f s' %
          (t['n'],t['lm_median'],t['ec6x_median']))
    print('Installed predictor bytes LM %d EC6X %d, savings %.6f%%' %
          (m['lm_bytes'],m['ec6x_bytes'],gain(m['lm_bytes'],m['ec6x_bytes'])))
    print('Parameters LM %d EC6X %d. Four-head LM FP32 payload %d B.' %
          (m['lm_parameters'],m['ec6x_parameters'],m['lm_four_fp32_bytes']))


if __name__=='__main__':
    main()
