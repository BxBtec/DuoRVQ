"""Independent P2 recalculation from the two event tables, including a second bootstrap."""
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import json
from math import isclose
from pathlib import Path
from statistics import median
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
SS = HERE.parent/'08_formatos/resultados'
VERSIONS = ('original','mp3')
ARMS = ('lm','ec6x')


def read(path):
    with path.open(newline='',encoding='utf-8') as f:
        return list(csv.DictReader(f))


def match(a,b):
    if not isclose(float(a),float(b),rel_tol=1.e-12,abs_tol=1.e-8):
        raise ValueError(('Independent recalculation differs',a,b))


def gain(base,test):
    return 100-100*Fraction(test,base)


def independent_bounds(rows,unit):
    # Multiplicities times grouped sums. Linear quantiles by hand after sorting.
    units=sorted({r[unit] for r in rows})
    m=len(units)
    matrix=np.asarray([[sum(r[k] for r in rows if r[unit]==u)
                         for k in ('original_lm','original_ec6x','mp3_lm','mp3_ec6x')]
                        for u in units],dtype='int64')
    random=np.random.Generator(np.random.PCG64(20261221))
    blocks=[]
    for _ in range(100):
        draw=random.integers(low=0,high=m,size=(500,m))
        bins=(draw+np.arange(500)[:,None]*m).ravel()
        counts=np.bincount(bins,minlength=500*m).reshape(500,m)
        a,b,c,d=(counts@matrix).T
        orig=100.-100.*b/a
        mp3=100.-100.*d/c
        blocks.append(np.column_stack([orig,mp3,mp3-orig]))
    samples=np.sort(np.concatenate(blocks),axis=0)
    def linear(prob):
        t=(len(samples)-1)*prob
        j=int(t)
        return samples[j]+(samples[j+1]-samples[j])*(t-j)
    return np.stack([linear(.025),linear(.975)]).T


def verify_pilot():
    totals=defaultdict(int)
    for r in read(SS/'archivos.csv'):
        if r['fit']=='WF1' and r['test'] in ('wav','mp3'):
            totals[r['id'],r['test'],r['arm']]+=int(r['bytes'])
    tracks=[r for r in read(SS/'por_tema.csv') if r['fit']=='WF1']
    match(len(tracks),20)
    for track in tracks:
        pair=[]
        for v in ('wav','mp3'):
            a,b=[totals[track['id'],v,side] for side in ('lag','now')]
            pair.append(gain(a,b))
            match(pair[-1],track[v+'_pct'])
        match(pair[1]-pair[0],track['shift_pp'])
    for row in read(SS/'resumen.csv'):
        v=row['test']
        if row['panel']=='pueblo20' and v in ('wav','mp3'):
            a,b=[sum(totals[r['id'],v,side] for r in tracks) for side in ('lag','now')]
            match(gain(a,b),row['saving_pct'])


def validate(folder):
    sources=read(SS/'fuentes.csv')
    rows=read(folder/'tracks.csv')
    files=read(folder/'files.csv')
    clocks=read(folder/'clocks.csv')
    estimates=json.loads((folder/'estimates.json').read_text())
    match(len(files),40)
    match(len(rows),20)
    match(len(clocks),80)
    sizes={(r['id'],r['version'],name):int(r[name+'_bytes']) for r in files for name in ARMS}
    match(len(sizes),80)
    clocked={(r['id'],r['version'],int(r['repeat'])):r for r in clocks}
    match(len(clocked),80)
    for v in VERSIONS:
        for rep in ('0','1'):
            if Counter(r['first'] for r in clocks if r['version']==v and r['repeat']==rep)!=dict(lm=10,ec6x=10):
                raise ValueError('Unbalanced order')
    for r,s in zip(rows,sources,strict=True):
        i=r['id']
        if any(r[k]!=s[k] for k in ('id','artist','primary','group')):
            raise ValueError('Different panel')
        for v in VERSIONS:
            for name in ARMS:
                field=v+'_'+name
                match(r[field],sizes[i,v,name])
                r[field]=sizes[i,v,name]
                for timer in ('cpu','wall'):
                    r0,r1=(int(clocked[i,v,j][name+'_'+timer+'_ns']) for j in range(2))
                    match(r[field+'_'+timer],Fraction(r0+r1,2_000_000_000))
            z=gain(r[v+'_lm'],r[v+'_ec6x'])
            match(z,r[v+'_pct'])
            r[v+'_pct']=z
        delta=r['mp3_pct']-r['original_pct']
        match(r['shift_pp'],delta)
        r['shift_pp']=delta
    for unit in ('group','id'):
        for col,key in enumerate(('original_pct','mp3_pct','shift_pp')):
            if col==0:
                alt=independent_bounds(rows,unit)
            for x,y in zip(alt[col],estimates['intervals'][unit][key],strict=True):
                match(x,y)
    def pooled(panel,v):
        return gain(*(sum(r[v+'_'+name] for r in panel) for name in ARMS))
    for group in {r['group'] for r in rows}:
        kept=[r for r in rows if r['group']!=group]
        match(pooled(kept,'mp3')-pooled(kept,'original'),estimates['omit_group_pp'][group])
    panels=dict(all=rows,wav4=[r for r in rows if r['primary']=='wav'],
                matched16=[r for r in rows if r['primary']=='flac'])
    for key,part in panels.items():
        target=estimates['subsets'][key]
        match(pooled(part,'mp3')-pooled(part,'original'),target['shift_pp'])
        match(median(q['shift_pp'] for q in part),target['median_pp'])
        for v in VERSIONS:
            match(pooled(part,v),target[v+'_pct'])
            match(sum(r[v+'_pct']>0 for r in part),target[v+'_wins'])
        for name in ARMS:
            match(gain(*(sum(r[v+'_'+name] for r in part) for v in VERSIONS)),target[name+'_shrink_pct'])
        for k,sign in (('up',1),('down',-1),('same',0)):
            match(sum((r['shift_pp']>0)-(r['shift_pp']<0)==sign for r in part),target[k])
    times=read(folder/'timing.csv')
    match(len(times),36)
    for t in times:
        selected={r['id'] for r in panels[t['subset']]}
        pass_ids=dict(average={'0','1'},first={'0'},second={'1'})[t['passes']]
        measures={name:defaultdict(int) for name in ARMS}
        for r in clocks:
            if r['version']==t['version'] and r['id'] in selected and r['repeat'] in pass_ids:
                for name in ARMS:
                    measures[name][r['id']]+=int(r[name+'_'+t['clock']+'_ns'])
        sums=[sum(measures[name].values()) for name in ARMS]
        match(gain(*sums),t['saving_pct'])
        match(sum(measures['ec6x'][i]<measures['lm'][i] for i in selected),t['faster'])
        for value,name in zip(sums,ARMS):
            match(Fraction(value,len(selected)*len(pass_ids)*1_000_000_000),t[name+'_mean_s'])
    verify_pilot()
    print('Independent P2 check passed. 20 tracks, 18 groups, 12 bootstrap limits, 36 timing cells and SS pilot.')


if __name__=='__main__':
    validate(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'mp3')
