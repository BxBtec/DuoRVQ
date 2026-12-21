"""Offline integrity and pairing checks independent of the numerical analysis."""
from ec6x_data import *
from collections import Counter
import argparse,math,re
from datetime import datetime

def sig(h):
    return bool(re.fullmatch('[0-9a-f]{64}',h))

def canonical(data):
    return hashb(json.dumps(data,indent=2,sort_keys=True).encode())

def lineage():
    check_plan()
    doc=read(OUT/'provenance.json')
    assertf(datetime.fromisoformat(doc['selection_utc'])<datetime.fromisoformat(read(PLAN)['utc'])
            and (doc['primary'],doc['mode'],doc['group'])==('final_ec256c_4519_00',4519,0),'Model selection')
    for name,h in doc['code'].items():assertf(sha(ROOT/name)==h,name)
    path=RESULT/'cohorts/fit-ec.csv'
    assertf(sha(path)==doc['training_inputs'],path)
    train=readcsv(path)
    assertf(Counter(q['split'] for q in train)=={'train':525,'dev':32},'Training set')
    assertf(not set(q['container'] for q in train)&set(q['reference'] for q in roster()),'Data leakage')
    expected=canonical({q['split']+'/'+q['id']+'.ecdc':q['container'] for q in train})
    fits=doc['models']
    assertf(set(fits)=={'final_ec320','final_ec320c','final_c128','final_joint','final_pair320'},'Lineage')
    for name,m in fits.items():
        assertf(canonical(m['config'])==m['files']['config.json'],name)
        if name=='final_pair320':
            assertf(m['config']['scheme']==2 and m['config']['experts']==['final_ec320c','final_joint']
                    and len(m['config']['sha'])==2 and all(map(sig,m['config']['sha'])),name)
        else:
            assertf(m['config']['name']==name and m['files']['files.json']==expected,name)
    assertf(fits['final_joint']['config']['initial_sha']==fits['final_c128']['files']['best.npz']
           and fits['final_ec320c']['config']['resume']=='final_ec320','Predecessor')
    return doc

def check_history():
    hist=readcsv(OUT/'history.csv')
    prev={r['id']:r for r in readcsv(RESULT/'previo/measurements.csv') if r['profile']=='LM'}
    old=[r for r in roster() if r['panel']=='historical']
    assertf(len(prev)==len(hist)==len(old)==128,'Old reference count')
    out={}
    for r,q in zip(sorted(old,key=lambda x:x['artist']),hist,strict=True):
        b=prev[r['id']]
        assertf((q['id'],q['artist'],q['reference'],q['lm_hash'],q['lm_bytes'],q['f32'])==
            (r['id'],r['artist'],r['reference'],b['archive'],b['bytes'],b['decoded_f32'])
            and q['lm_hash']!=q['ec6x_hash'] and sig(q['ec6x_hash']) and
            int(q['ec6x_bytes'])>0 and b['model']==BASELINE and int(b['predictor_bytes'])==LM_SIZE,r['id'])
        s=q['ec6x_historical_cpu_s']
        assertf(bool(s)==bool(b['playback_cpu']) and (not s or 0<float(s)<math.inf),'Playback check')
        out[q['id']]=q
    assertf(sum(bool(q['ec6x_historical_cpu_s']) for q in hist)==12,'Warm playback subset')
    assertf(tuple(sum(int(q[k+'_bytes']) for q in hist) for k in ('lm','ec6x'))==BENCH,'Historical totals')
    return out

def check_pairs(rows,history):
    expected=sorted(roster(),key=lambda q:(list(PANELS).index(q['panel']),q['artist']))
    assertf(len(rows)==len(expected)==366,'Incomplete coverage')
    for row,plan in zip(rows,expected,strict=True):
        i=plan['id']
        assertf(all(str(value)==row[key] for key,value in plan.items()),('Wrong roster row',i))
        label='new' if row['panel'] in VALIDATION else ('rechecked' if i==CONTROL else 'archived')
        assertf(row['lm_check']==label and row['lm_restored']==('' if label=='archived' else plan['reference'])
                and row['ec6x_restored']==plan['reference'],('Restored ECDC',i))
        assertf(row['fixed_f32']==row['lm_f32'] and sig(row['lm_f32']),('Decoded waveform',i))
        assertf(sig(row['lm_hash']) and sig(row['ec6x_hash']) and row['lm_hash']!=row['ec6x_hash'],i)
        for k in ('lm','ec6x'):
            q=row[k+'_bytes']
            assertf(str(int(q))==q and int(q)>0,('File size',i))
        if row['panel']=='historical':
            assertf(all(row[k]==history[i][k] for k in ('ec6x_bytes','lm_bytes','ec6x_hash','lm_hash'))
                    and row['fixed_f32']==history[i]['f32'],('Historical tie-out',i))
    assertf(len({q[k+'_hash'] for q in rows for k in ('lm','ec6x')})==2*len(rows),'Repeated archive')
    return rows

def audit():
    lineage()
    history=check_history()
    engine=read(OUT/'engines.json')
    assertf(engine['seal']==SEAL and engine['weights']==dict(encodec=SYNTH,lm=BASELINE,ec6x=BUNDLE)
            and engine['sizes']==dict(lm=LM_SIZE,ec6x=X_SIZE) and engine['control']==CONTROL,'Engine record')
    for kind,module in [('meta','ec6x_meta'),('ec6x','ec6x_run')]:
        r=engine[kind]
        assertf(r['shared']==sha(CODE/'ec6x_data.py') and r['driver']==sha(CODE/(module+'.py'))
                and r['seal']==SEAL,module)
    for path,h in engine['ec6x']['sources'].items():assertf(sha(CODE/'native'/path)==h,path)
    assertf(engine['meta']['packages']['encodec']=='0.1.1' and sig(engine['meta']['code']['compress.py'])
            and sig(engine['ec6x']['reader']),'Program identities')
    rows=check_pairs(readcsv(OUT/'pairs.csv'),history)
    print('EC6X paired records verified. 238 validation pairs, 128 historical pairs, 1 LM control.')
    return rows

def negatives():
    rows=audit()
    history=check_history()
    bad=[rows[:-1],[rows[1],*rows[1:]]]
    for k,v in dict(ec6x_restored='',lm_restored='',fixed_f32='0'*64,lm_hash=rows[0]['ec6x_hash'],
            ec6x_hash=rows[1]['ec6x_hash'],ec6x_bytes='-1',lm_bytes='0',lm_check='archived',artist='x').items():
        bad.append([dict(rows[0],**{k:v}),*rows[1:]])
    bad.append([*rows[:-1],dict(rows[-1],ec6x_bytes='1')])
    for probe in bad:
        try:check_pairs(probe,history)
        except ValueError:continue
        raise AssertionError('Accepted corrupted receipt')
    print('Rejected',len(bad),'incomplete, duplicated or corrupted test inputs.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--negative-tests',action='store_true')
    parser.add_argument('--history',action='store_true')
    a=parser.parse_args()
    if a.history:
        lineage()
        print('Historical records checked:',len(check_history()))
    elif a.negative_tests:negatives()
    else:audit()
