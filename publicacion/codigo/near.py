"""Descriptive waveform audit after inspecting spectral matches, before any scoring."""
from common_wf import *
from cohort import source_rows,EARLY
from tokens import pcm
from scipy.signal import correlate
import numpy as np
import argparse

def pearson_peak(x,y,margin=24000):
    """Maximum absolute Pearson correlation over ±0.5 s in one-sample steps."""
    n=len(x)
    assertf(len(y)==n and n>2*margin,'Insufficient overlap')
    ref=x[margin:n-margin].astype('f8')
    ref-=ref.mean()
    denom=ref@ref
    buf=y.astype('f8')
    v=correlate(buf,ref,mode='valid',method='fft')
    length=n-2*margin
    def windows(t):
        cs=np.empty(len(t)+1,'f8')
        cs[0]=0.
        np.cumsum(t,dtype='f8',out=cs[1:])
        return cs[length:]-cs[:-length]
    energy=windows(buf*buf)-windows(buf)**2/length
    valid=(energy>1.e-7)&(denom>1.e-7)
    vals=v/np.sqrt(np.maximum(denom*energy,1.e-30))
    vals[~valid]=0.
    m=int(np.argmax(abs(vals)))
    return float(vals[margin]),float(vals[m]),int(m-margin)

def test():
    a=np.random.default_rng(452).standard_normal(5000)
    for lag in [-247,0,101]:
        b=-np.roll(a,lag)*3.75+185.
        c,y,t=pearson_peak(a,b,252)
        assertf(t==lag and abs(y+1)<1.e-9,'Delay error')
        assertf(abs(c-np.corrcoef(a[252:-252],b[252:-252])[0,1])<1.e-8,'Correlation error')

def run(panels):
    cases={r['id']:r for p in EARLY for r in readcsv(p)}
    cases.update({r['id']:r for r in source_rows('external')})
    matches=[('known duplicate',dict(a='track_0114924',b='track_0121123',offset_s=0,spectral=.99869))]
    for panel in panels:
        if panel=='transfer':
            from transfer import transfer_inputs
            cases.update({r['id']:r for r in transfer_inputs()})
        file=(RESULT/'cohorts/replica-matches.csv') if panel=='replica' else RESULT/panel/'matches.csv'
        for r in readcsv(file):
            if float(r['spectral'])>=.65 and float(r['overlap'])>=20:matches.append((panel,r))
    result=[]
    seen=set()
    for panel,r in matches:
        tag=(r['a'],r['b'],r['offset_s'])
        if tag in seen:continue
        seen.add(tag)
        x,y=[pcm(cases[k]) for k in tag[:2]]
        delta=round(float(tag[2])*48000)
        x,y=x[max(0,delta):],y[max(0,-delta):]
        n=min(len(x),len(y))
        row=dict(panel=panel,a=r['a'],b=r['b'],offset_s=r['offset_s'],
                 spectral=r['spectral'],overlap_seconds=n/48000,window_seconds=n/48000-1)
        for c,l in enumerate(('left','right')):
            z,m,extra=pearson_peak(x[:n,c],y[:n,c])
            row[l+'_zero']=z
            row[l+'_peak']=m
            row[l+'_adjustment_samples']=extra
        print(panel,r['a'],r['b'],row['left_peak'],row['right_peak'],flush=True)
        if panel=='known duplicate':assertf(min(row['left_peak'],row['right_peak'])>.99,'Positive control')
        result.append(row)
    print('Alignment check',writerows(RESULT/'cohorts/near.csv',result))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--transfer',action='store_true')
    args=p.parse_args()
    test()
    run(['external','replica']+(['transfer'] if args.transfer else []))
