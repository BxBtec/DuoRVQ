"""Review kit replay. Install no private model in the public package.

Use unmodified WF1 inputs and the original EnCodec binaries or re-create them
under the same output root. One can check the LM without the EC6X weights.
"""
from ec6x_data import *
from ec6x_audit import audit,lineage
from common_wf import lock,at
from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor
from multiprocessing import get_context
import argparse,os,subprocess,sys,importlib,importlib.metadata

NAMES=('final_ec320','final_ec320c','final_c128','final_joint')
PROGRAMS=('train','train','correct','joint')
BUILD=HOME/'refit'

def get_weights():
    from fetch import weights,META,META_URL
    assertf(META=={LM.name:BASELINE,EC.name:SYNTH},'EnCodec identity')
    weights(CHECKPOINT,META_URL,META)

def copy_equal(src,dst,h):
    assertf(sha(src)==h,src)
    if not dst.exists():put(dst,src.read_bytes())
    assertf(sha(dst)==h,dst)

def recipe(key,doc):
    cfg=doc['models'][key]['config'].copy()
    for k in ('params','ntrain','nvalid','frames'):cfg.pop(k)
    if key=='final_c128':cfg.pop('kind')
    if key=='final_joint':
        for k in ('cross','depth','dropout','geometry','initial_sha','joint','kind','width'):cfg.pop(k)
    return cfg

def stage(key):
    # This target is restricted to the explicitly separate work area.
    assertf(WORK.name=='refit' and WORK.parent.name=='ec6x' and (WORK/'source.json').is_file(),WORK)
    doc=lineage()
    mod=importlib.import_module(PROGRAMS[NAMES.index(key)])
    mod.main(recipe(key,doc))

def fit():
    doc=lineage()
    if MUSIC.exists():
        assertf(sha(MUSIC)==BUNDLE,MUSIC)
        print('Verified the existing frozen EC6X bundle. Skipping fitting.')
        return
    sources=readcsv(RESULT/'cohorts/fit-ec.csv')
    for r in sources:
        rel=Path('tokens')/r['split']/(r['id']+'.ecdc')
        copy_equal(WORK/rel,BUILD/rel,r['container'])
    books=read(PROTO/'frozen-codecs.json')['ec']['book']
    for src,digest in ((EC,SYNTH),(LM,BASELINE),(WORK/'ec-books.npy',books)):
        copy_equal(src,BUILD/src.relative_to(WORK),digest)
    assertf(len(list((BUILD/'tokens').glob('*/*.ecdc')))==557,'Unexpected fit inputs')
    freeze(BUILD/'source.json',dict(input_hash=doc['training_inputs'],fit=sha(OUT/'provenance.json'),seal=SEAL))
    def run(*args):
        subprocess.run([sys.executable,'-u',*args],check=True,env={**os.environ,'PARETO_OUT':str(BUILD)})
    base=ROOT/'laboratorio/pareto'
    for key in NAMES:
        if key=='final_c128':run(base/'teacher.py','train','dev')
        path=BUILD/'fit'/key
        marker=BUILD/(key+'.json')
        if not marker.exists():run(Path(__file__).resolve(),'stage','--name',key)
        spec=doc['models'][key]
        assertf(sha(path/'files.json')==spec['files']['files.json'],key)
        cfg=read(path/'config.json')
        # A different numerical stack may produce a new checkpoint. Keep it
        # isolated. Never silently substitute its stream for the measured one.
        assertf(cfg==spec['config'],('Different fit configuration or initialization',key))
        files=['best.npz','config.json','files.json','history.jsonl']
        if key=='final_joint':files.append('teacher.npz')
        freeze(marker,{p:sha(path/p) for p in files})
    pair=doc['models']['final_pair320']['config']
    run(base/'export.py',*pair['experts'])
    run(base/'pooling.py','final_pair320',*pair['experts'],'--scheme','2')
    copy_equal(BUILD/'models/final_pair320.rvq',MUSIC,BUNDLE)
    print('Frozen EC6X bundle matched.')

def prepare(arm,rows):
    items=[]
    if arm=='lm':
        from extract_wf import input_jobs
        assertf(sha(EC)==SYNTH and sha(LM)==BASELINE and importlib.metadata.version('encodec')=='0.1.1',
                'Expected official encodec 0.1.1 and the two pinned checkpoints')
        folder=Path(importlib.util.find_spec('encodec').origin).parent
        for p,h in read(OUT/'engines.json')['meta']['code'].items():
            assertf(sha(folder/p)==h,folder/p)
        lookup={q['id']:q for key in VALIDATION for q,h in input_jobs(key)}
    else:
        assertf(sha(MUSIC)==BUNDLE,'EC6X bundle')
        lookup={}
    for r in rows:
        if arm=='lm' and r['panel']=='historical':continue
        check_fixed(r)
        if arm=='lm':assertf(lookup[r['id']]['sha256']==r['source'],r['id'])
        items.append((r,lookup.get(r['id'])))
    return items

def compare(arm,observed,records):
    hits=0
    for r in observed:
        test=receipt(r,arm)
        row=records[r['id']]
        assertf(str(test['bytes'])==row[arm+'_bytes'] and test['archive']==row[arm+'_hash']
                and test['restored']==row['reference'],r['id'])
        if arm=='lm':assertf(test['lm_f32']==row['lm_f32'],r['id'])
        hits+=1
    assertf(hits==(238 if arm=='lm' else 366),arm)
    print(at(),arm,hits,'independent comparisons with the exported records passed')

def replay(arm,jobs,check):
    records={r['id']:r for r in audit()}
    items=prepare(arm,roster())
    if not check:
        todo=[(r,q) for r,q in items if not filenames(r,arm)[1].exists()]
        print(at(),arm,len(todo),'remaining',flush=True)
        if arm=='lm':
            import ec6x_meta
            with ProcessPoolExecutor(max_workers=jobs,mp_context=get_context('spawn'),initializer=ec6x_meta.init) as pool:
                for _ in pool.map(ec6x_meta.run_one,todo,chunksize=1):pass
        else:
            import ec6x_run
            old={i:r['ec6x_hash'] for i,r in records.items() if r['panel']=='historical'}
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                for _ in pool.map(lambda item:ec6x_run.one(item[0],old),todo):pass
    compare(arm,[r for r,_ in items],records)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('task',choices=['weights','fit','stage','ec6x','lm','recipes'])
    p.add_argument('--name',choices=NAMES)
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    if a.task=='recipes':
        doc=lineage()
        for n in NAMES:print(n,recipe(n,doc))
    elif a.task=='stage':stage(a.name)
    elif a.task=='weights':get_weights()
    elif a.task=='fit':
        with lock('fit',HOME):fit()
    else:
        with lock('ec6x' if a.task=='ec6x' else 'meta',HOME):replay(a.task,a.jobs,a.check)
