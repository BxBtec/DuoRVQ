"""Verify private bytes, then export only the paired measurements and model lineage."""
from ec6x_data import *
from ec6x_run import baseline,historical,check_x
from common_wf import writerows
import argparse,io,csv,statistics

FITS=('final_ec320','final_ec320c','final_c128','final_joint')
TRAIN_CODE=('train','correct','teacher','joint','pooling','export')

def publish(path,buf,record):
    if path.is_file():assertf(path.read_bytes()==buf,('Existing evidence differs',path))
    else:
        assertf(record,('No record',path))
        put(path,buf)
    return sha(path)

def build_provenance():
    plan=read(ROOT/'06_pareto/seleccion.json')
    assertf(sha(ROOT/'06_pareto/seleccion.json')==read(PLAN)['historical_sources']['06_pareto/seleccion.json'],'Selection')
    assertf(plan['config']['exact']['ec']['primary']=='final_ec256c_4519_00','Historical primary')
    assertf(any(m['model']=='final_pair320' and 4519 in m['modes'] for m in
                plan['config']['exact']['ec']['models']),'Missing historical profile')
    training={s['split']+'/'+s['id']+'.ecdc':s['container'] for s in readcsv(RESULT/'cohorts/fit-ec.csv')}
    assertf(len(training)==557 and len({r['reference'] for r in roster()}&set(training.values()))==0,'Fitting input overlap')
    data=dict(training_inputs=sha(RESULT/'cohorts/fit-ec.csv'),selection_utc=plan['utc'],
        models={},code={},primary=plan['config']['exact']['ec']['primary'],mode=4519,group=0)
    for prog in TRAIN_CODE:
        key='laboratorio/pareto/'+prog+'.py'
        h=sha(ROOT/key)
        assertf(plan['files'][key]==h,key)
        data['code'][key]=h
    for key in (*FITS,'final_pair320'):
        rec=plan['models'][key]
        path=WORK/'fit'/key
        for fname,h in rec['files'].items():assertf(sha(path/fname)==h,(key,fname))
        cfg=read(path/'config.json')
        if key in FITS:
            assertf(read(path/'files.json')==training and cfg['ntrain']==525 and cfg['nvalid']==32,key)
        data['models'][key]=dict(config=cfg,files=rec['files'])
    pair=data['models']['final_pair320']['config']
    assertf(pair['scheme']==2 and pair['experts']==['final_ec320c','final_joint'],pair)
    # Re-export from the historical checkpoints. No optimization or refitting.
    from export import build
    from pooling import weights
    for name,h in zip(pair['experts'],pair['sha'],strict=True):
        check=build(name)
        assertf(hashb(check)==h==sha(WORK/'models'/(name+'.rvq'))==plan['models'][name]['predictor_sha256'],name)
    assertf(hashb(weights(pair['experts'],pair['scheme']))==BUNDLE==plan['models']['final_pair320']['predictor_sha256'],BUNDLE)
    return data

def history_rows(rows,expected):
    past={r['id']:r for r in readcsv(RESULT/'previo/measurements.csv') if r['profile']=='LM'}
    early={(int(r['artist']),r['profile']):r for r in readcsv(F/'estudio/measurements.csv')}
    out={}
    for r in rows:
        if r['panel']!='historical':continue
        i=r['id']
        old=past[i]
        q=early[int(old['ordinal']),'EC6X']
        b=baseline(r)
        assertf(old['reference']==r['reference'] and old['artist']==r['artist'] and
                old['archive']==b['archive'] and int(old['bytes'])==b['bytes']
                and old['decoded_f32']==b['lm_f32'] and old['model']==BASELINE and
                q['verified']=='single' and int(q['model_bytes'])==X_SIZE and
                (WORK/'scores/test/ec'/i/(PROFILE+'.bin')).stat().st_size==int(q['bytes']),i)
        cpu=q['cpu_s']
        assertf(bool(cpu)==bool(old['playback_cpu']),i)
        if cpu:
            z=read(WORK/'bench/ec_test'/i/(PROFILE+'.json'))
            assertf((z['id'],z['artist'],z['scope'],z['name'])==(i,r['artist'],'play',PROFILE)
               and z['audio_hash']==b['lm_f32'] and z['file_hash']==expected[i] and z['base_sha']==r['reference']
               and z['cpu_s']==float(cpu) and z['seconds']==180 and z['bytes']==int(q['bytes']),i)
        out[i]=dict(id=i,artist=r['artist'],reference=r['reference'],lm_bytes=b['bytes'],
            lm_hash=b['archive'],f32=b['lm_f32'],ec6x_bytes=int(q['bytes']),ec6x_hash=expected[i],
            ec6x_historical_cpu_s=cpu)
    assertf(len(out)==128 and sum(bool(r['ec6x_historical_cpu_s']) for r in out.values())==12,'Playback')
    return out

def csv_blob(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()

def provenance(record):
    check_inputs()
    rows=roster()
    old=historical(rows)
    ref=history_rows(rows,old)
    proof=build_provenance()
    publish(OUT/'history.csv',csv_blob(sorted(ref.values(),key=lambda v:v['artist'])),record)
    publish(OUT/'provenance.json',encode(proof),record)
    print('Verified 4 original fit partitions, 557 inputs, 2 checkpoint exports, 1 bundle, 128 historical pairs and 12 playback records.')
    return rows,old,ref

def check_engines(record):
    meta=read(HOME/'lm-engine.json')
    native=read(HOME/'ec6x-engine.json')
    for h,code in [(meta,'ec6x_meta'),(native,'ec6x_run')]:
        assertf(h['shared']==sha(CODE/'ec6x_data.py') and h['driver']==sha(CODE/(code+'.py')) and h['seal']==SEAL,code)
    assertf(sha(READER)==native['reader'] and all(sha(CODE/'native'/k)==v for k,v in native['sources'].items()),'Native code')
    engines=dict(meta=meta,ec6x=native,weights=dict(encodec=SYNTH,lm=BASELINE,ec6x=BUNDLE),
           sizes=dict(lm=LM_SIZE,ec6x=X_SIZE),seal=SEAL,control=CONTROL)
    publish(OUT/'engines.json',encode(engines),record)
    return native

def verify(record=False):
    rows,expected,ref=provenance(record)
    native=check_engines(record)
    data=[]
    for arm in ('lm','ec6x'):
        for ext in ('.json','.bin'):
            planned={filenames(r,arm)[int(ext=='.json')] for r in rows
                if arm=='ec6x' or r['panel']!='historical' or r['id']==CONTROL}
            assertf(set((HOME/arm).glob('*/*'+ext))==planned,('Unexpected archive roster',arm,ext))
    for r in sorted(rows,key=lambda q:(list(PANELS).index(q['panel']),q['artist'])):
        check_fixed(r)
        x=check_x(r,expected)
        assertf(x['reader']==native['reader'],r['id'])
        fresh=r['panel']!='historical' or r['id']==CONTROL
        if fresh:
            m=receipt(r,'lm')
        else:
            m=baseline(r)
        if r['panel']=='historical':
            orig=ref[r['id']]
            assertf((orig['lm_hash'],orig['lm_bytes'],orig['f32'],orig['ec6x_hash'],orig['ec6x_bytes'])==
                    (m['archive'],m['bytes'],m['lm_f32'],x['archive'],x['bytes']),r['id'])
        data.append(dict(**r,lm_bytes=m['bytes'],ec6x_bytes=x['bytes'],lm_hash=m['archive'],
            ec6x_hash=x['archive'],ec6x_restored=x['restored'],lm_restored=m.get('restored',''),
            lm_check='new' if r['panel']!='historical' else ('rechecked' if fresh else 'archived'),
            fixed_f32=m.get('fixed_f32',m['lm_f32']),lm_f32=m['lm_f32']))
    print('Compared all archives to source records. Paired rows',len(data),
          publish(OUT/'pairs.csv',csv_blob(data),record))
    from ec6x_audit import audit
    audit()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--record',action='store_true')
    flag=p.parse_args().record
    provenance(flag)
    check_engines(flag)
