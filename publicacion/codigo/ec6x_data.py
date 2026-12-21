"""Shared invariants for the EC6X extension. The earlier WF1 seal is read-only."""
from common_wf import (F, WORK, ROOT, CODE, X, PROTO, RESULT, TOKENS, sha, read,
                       readcsv, assertf, hashb, freeze, put, encode, save)
import struct, json
from pathlib import Path

HOME=X/'ec6x'
OUT=RESULT/'ec6x'
PLAN=PROTO/'ec6x.json'
SEAL='8fd90d0abf7f33b54886535dcd6cb335a01fe3fd6280454a993b2990e60d4453'
PANELS={'replica':127,'external':62,'transfer':49,'historical':128}
VALIDATION=tuple(PANELS)[:3]
CONTROL='track_1302638'
BASELINE='7add9fc31576e8ead38fe21256617c257bb356b12b589bcc7dc2e3ed022e6225'
SYNTH='7e698e3eb4399126705ace95fd10d59cfdfdfc92e741787b0d6af0da81bc0961'
BUNDLE='129998de5e5d5029247ee244925a371b75bea01773366f726038d5122d65372f'
PROFILE='final_pair320_4519_00'
LM_SIZE=35981157
X_SIZE=20568304
MUSIC=WORK/'models/final_pair320.rvq'
CHECKPOINT=WORK/'torch/hub/checkpoints'
LM=CHECKPOINT/'encodec_lm_48khz-7add9fc3.th'
EC=CHECKPOINT/'encodec_48khz-7e698e3e.th'
READER=X/'build/wf'
HIST=ROOT/'06_pareto/resultados/exacto/ec'
BENCH=(12038414,10297737)

def check_plan():
    assertf(sha(PLAN)==SEAL,'Changed EC6X protocol seal')
    for key,h in read(PLAN)['inputs'].items():
        assertf(sha(ROOT/key)==h,key)

def check_inputs():
    check_plan()
    for path,sig,n in [(LM,BASELINE,LM_SIZE),(EC,SYNTH,None),(MUSIC,BUNDLE,X_SIZE)]:
        assertf(sha(path)==sig and (n is None or path.stat().st_size==n),path)

def roster():
    check_plan()
    out=[]
    for panel,n in PANELS.items():
        a=readcsv(RESULT/'cohorts'/(panel+'.csv'))
        b=readcsv(RESULT/'cohorts'/(panel+'-ec.csv'))
        assertf(len(a)==len(b)==len({r['artist'] for r in a})==n,panel)
        for r,t in zip(a,b,strict=True):
            split=panel if panel!='historical' else 'test'
            assertf(r['cohort']==panel and (r['id'],r['sha256'],r['pcm'],r['seconds'])==
                    (t['id'],t['source'],t['clip'],'180'),r['id'])
            assertf((t['split'],t['levels'],t['rows'],t['codec'],t['fixed_bytes'])==
                    (split,'4','27272','ec','137156'),r['id'])
            out.append(dict(panel=panel,id=r['id'],artist=r['artist'],group=r['performer_group'],
                      source=t['source'],pcm=t['clip'],reference=t['container'],
                      flagged=int(bool(int(r['acoustic_flag']) or int(r['dual_mono'])))))
    for name in ('id','source','pcm','reference'):
        assertf(len(set(q[name] for q in out))==len(out),name)
    return out

def fixed(r):
    return TOKENS/('test' if r['panel']=='historical' else r['panel'])/(r['id']+'.ecdc')

def check_fixed(r):
    p=fixed(r)
    side=read(p.with_suffix('.ecdc.json'))
    assertf(p.stat().st_size==137156 and sha(p)==r['reference'] and side==dict(
            id=r['id'],bytes=137156,codec='ec',pcm_hash=r['pcm'],encoded_hash=r['reference'],
            frames=8640000),p)
    return p

def filenames(r,arm):
    folder=HOME/arm/r['panel']
    return folder/(r['id']+'.bin'),folder/(r['id']+'.json')

def header(data,arm):
    if arm=='lm':
        n=struct.unpack_from('!I',data,5)[0]
        assertf(data[:5]==b'ECDC\0' and 0<n<4096 and json.loads(data[9:9+n])==
            dict(m='encodec_48khz',lm=True,nc=4,al=8640000),'LM header')
    else:
        assertf(data[:20]==b'RVQ1'+bytes.fromhex(BUNDLE[:24])+struct.pack('<HH',0,4519),'EC6X header')

def receipt(r,arm):
    binary,path=filenames(r,arm)
    q=read(path)
    assertf(q['id']==r['id'] and q['panel']==r['panel'] and q['arm']==arm and q['seal']==SEAL
        and q['pcm']==r['pcm'] and q['reference']==q['restored']==r['reference']
        and q['weights']==(BASELINE if arm=='lm' else BUNDLE),path)
    b=binary.read_bytes()
    header(b,arm)
    assertf(q['archive']==hashb(b) and q['bytes']==len(b),binary)
    if arm=='lm':
        assertf(q['synthesis']==SYNTH and q['fixed_f32']==q['lm_f32'] and len(q['lm_f32'])==64,path)
    return q

def commit(r,arm,b,**extra):
    binary,path=filenames(r,arm)
    header(b,arm)
    if binary.exists():assertf(binary.read_bytes()==b,binary)
    else:put(binary,b)
    row=dict(panel=r['panel'],id=r['id'],seal=SEAL,arm=arm,pcm=r['pcm'],reference=r['reference'],
        weights=BASELINE if arm=='lm' else BUNDLE,archive=hashb(b),bytes=len(b),**extra)
    freeze(path,row)
    return receipt(r,arm)

def status():
    data=roster()
    for arm in ('lm','ec6x'):
        for p,n in PANELS.items():
            rows=[r for r in data if r['panel']==p and (arm!='lm' or p!='historical' or r['id']==CONTROL)]
            count=sum(filenames(r,arm)[1].is_file() for r in rows)
            print(arm,p,count,'/',len(rows))
    for path in sorted((HOME/'locks').glob('*.lock')):
        print(path.name,path.read_text().strip().splitlines()[-1])

if __name__=='__main__':status()
