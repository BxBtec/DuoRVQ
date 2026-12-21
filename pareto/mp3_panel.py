"""P2 design, immutable inputs and measurements. This module uses the standard library."""
from pathlib import Path
import sys
from collections import Counter
import benchmark as b
from common_wf import (ROOT, RESULT, CODE, X, sha, hashb, hashes, read, readcsv,
                       assertf, freeze, put, at, writerows, digest)
from ec6x_data import header, BASELINE, SYNTH, BUNDLE, MUSIC, READER

DIR = b.HERE/'mp3'
PLAN = DIR/'plan.json'
PILOT = ROOT/'08_formatos'
SOURCES = PILOT/'resultados/fuentes.csv'
RUN = X/'mp3-duo'
ARMS = ('lm','ec6x')
VERSIONS = ('original','mp3')
LEVELS = 4
ROWS = 27272
sys.path.insert(0, str(PILOT))


def roster():
    prior = {r['id']:r for r in readcsv(b.OUT/'pairs.csv') if r['panel']=='external'}
    sources = readcsv(RESULT/'external/sources.csv')
    chosen = [r for r in sources if r['edition']=='wav' or r['second_edition']=='identical']
    rows = readcsv(SOURCES)
    assertf(len(rows)==len(chosen)==20 and len(set(r['id'] for r in rows))==20, 'P2 roster')
    assertf(Counter(r['primary'] for r in rows)=={'wav':4, 'flac':16}
            and len(set(r['group'] for r in rows))==18, 'Subsets')
    for r,s in zip(rows,chosen,strict=True):
        old=prior[r['id']]
        assertf(r['id']==s['id'] and r['primary']==s['edition'] and r['rate']==s['rate']
                and r['artist']==s['artist']==old['artist'] and r['group']==old['group']
                and r['wav_pcm']==r['flac_pcm']==s['pcm_sha']==old['pcm']!=r['mp3_pcm']
                and r['delay']=='0/0/0' and float(r['min_corr'])>.95 and int(r['frames'])==8640000
                and r['script']==sha(PILOT/'preparar.py'), r['id'])
        r.update(source=s, old=old)
    return rows


def jobs(rows):
    order=sorted(rows,key=lambda r:hashb(('duorvq/p2/'+r['id']).encode()))
    tasks=[]
    for rep in range(2):
        for i in range(20):
            rank=(i+11*rep)%20
            for j in range(2):
                v=(rank+j+rep)%2
                first=ARMS[(rank//2+v+rep)%2]
                tasks.append(dict(seq=len(tasks)+1,id=order[rank]['id'],version=VERSIONS[v],
                                  repeat=rep,first=first))
    return tasks


def spec(rows):
    keys=[DIR/'protocol.md', b.HERE/'mp3_panel.py', b.HERE/'mp3_measure.py', b.HERE/'benchmark.py',
          PILOT/'preparar.py', PILOT/'base.py', PILOT/'plan.md', SOURCES, b.PLAN, b.OUT/'pairs.csv',
          RESULT/'external/sources.csv', CODE/'ec6x_meta.py', CODE/'ec6x_data.py', CODE/'common_wf.py',
          b.BASE/'streams.py', b.BASE/'recode.py']
    return dict(study='DuoRVQ-P2',n=20, seconds=180, bitrate_kbps=320, mode=4519, group=0,
                models=dict(lm=BASELINE,ec6x=BUNDLE,shared=SYNTH),inputs=hashes(keys),
                schedule=digest(jobs(rows)), bootstrap=dict(seed=20261221,draws=50000))


def plan(rows):
    assertf(read(PLAN)['spec']==spec(rows),'P2 specification or inputs changed')
    return sha(PLAN)


def path(i,version):
    return RUN/'data'/i/version


def check_record(t, r, version, seal):
    old=r['old']
    assertf(t['id']==r['id'] and t['version']==version and t['seal']==seal and
            t['pcm']==r['wav_pcm' if version=='original' else 'mp3_pcm'] and
            t['reference']==t['lm_restored']==t['ec6x_restored'] and
            t['f32']==t['lm_f32']==t['ec6x_f32'] and int(t['fixed_bytes'])==137156,
            ('Source or reconstruction',r['id'],version))
    for key in ('reference','f32','lm_hash','ec6x_hash'):
        assertf(len(t[key])==64 and bytes.fromhex(t[key]).hex()==t[key],key)
    for a in ARMS:
        assertf(int(t[a+'_bytes'])>0,a)
    if version=='original':
        assertf(all(str(t[k])==old[k] for k in ('reference','lm_hash','ec6x_hash','lm_bytes','ec6x_bytes'))
                and t['f32']==old['fixed_f32']==old['lm_f32'],('Different Table 13 files',r['id']))


def receipt(r,v,seal):
    d=path(r['id'],v)
    q=read(d/'receipt.json')
    check_record(q,r,v,seal)
    raw=(d/'fixed.ecdc').read_bytes()
    assertf(len(raw)==q['fixed_bytes'] and hashb(raw)==q['reference'],r['id'])
    for a in ARMS:
        data=(d/(a+'.bin')).read_bytes()
        header(data,a)
        assertf(len(data)==q[a+'_bytes'] and hashb(data)==q[a+'_hash'],(r['id'],v,a))
    return q
