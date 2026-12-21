"""Explicit scope, exact artifacts and prospective evaluation lock for WF1."""
from common_wf import *
from engine import BUILD,READER,swapped,route,inspect
from itertools import product
COHORTS=('external','replica','historical','transfer')
BENCH=('external','replica','transfer')
INPUTS=RESULT/'cohorts'
MATERIAL=X/'study'
SCORES=MATERIAL/'scores'
TIMES=MATERIAL/'timing'
LOCAL_LOCK=MATERIAL/'evaluation.json'
PUBLIC_LOCK=PROTO/'evaluation.json'
EXCERPT=180
MODE=256
FITTED=RESULT/'training.csv'
QC=RESULT/'conformance.csv'
def score_root():
    return Path(os.getenv('WF_RESULTS',RESULT/'primary')).resolve()
def group_file(panel):
    assertf(panel in COHORTS,panel)
    return INPUTS/(panel+'.csv')
def groups(panel):
    return readcsv(group_file(panel))
def timing_groups(panel):
    assertf(panel in BENCH,panel)
    return sorted(groups(panel),key=lambda r:hashb(('wf1/cpu/'+r['id']).encode()))
def matrices(panel,k):
    return {q['id']:q for q in readcsv(INPUTS/(panel+'-'+k+'.csv'))}
def token_path(q):
    return TOKENS/q['split']/(q['id']+'.'+SUFF[q['codec']])
def model_path(k,s,arm,routed):
    return X/('models' if arm==routed else 'swap')/(name(k,s,arm)+'.rvq')
def job_id(panel,k,ident,s,arm,used):
    return f'{panel}/{k}/{ident}/{s}_{arm}_{used}'
def cells(panel,include_swap=True):
    for k in KINDS:
        fixed=matrices(panel,k)
        for i,row in enumerate(groups(panel)):
            ident=row['id']
            for j,seed in enumerate(SEEDS):
                for arm in ARMS[::-1 if (i+j)%2 else 1]:
                    for used in (ARMS if panel=='external' and include_swap else (arm,)):
                        yield panel,k,ident,seed,arm,used,fixed[ident]
def primaries():
    plans=readcsv(FITTED)
    assertf(len(plans)==48,'Fit count')
    by={(r['codec'],int(r['seed']),r['arm']):r for r in plans}
    assertf(set(by)==set(schedule()),'Fit panel')
    for k,s in product(KINDS,SEEDS):
        first,second=[by[k,s,a] for a in ARMS]
        for field in ['params','steps','probe','inputs','init','offsets','mlx','export_bytes','checkpoints']:
            assertf(first[field]==second[field],(k,s,field,'Unmatched fits'))
        assertf(first['terminal']!=second['terminal'],(k,s,'Inactive shortcut'))
    return by
def digests():
    fit=primaries()
    graphs=readcsv(RESULT/'graph.csv')
    assertf(len(graphs)==len(fit) and {(r['codec'],int(r['seed']),r['arm']) for r in graphs}==set(fit),
            'Graph coverage')
    for r in graphs:
        k=r['codec']
        m=fit[k,int(r['seed']),r['arm']]
        assertf(r['parameters']==m['terminal'] and r['parameters_in_tensors']==m['params'] and
                int(r['active_heads'])==K[k] and float(r['max_abs'])<1.e-3 and
                int(r['min_nonzero_branch_gradient'])>0 and float(r['min_projection_change'])>0 and
                r['clip']==sha(sorted((TOKENS/'dev').glob('*.'+SUFF[k]))[0]),(m['name'],'Graph'))
    checks=readcsv(QC)
    assertf(len(checks)==48 and {(r['codec'],int(r['seed']),r['arm']) for r in checks}==set(fit),'Reader coverage')
    for r in checks:
        k=r['codec']
        assertf(r['byte_exact']=='1' and int(r['perturbations'])==3*K[k] and r['negative_tests']=='3'
               and r['model']==fit[k,int(r['seed']),r['arm']]['export']
               and r['reader']==sha(READER) and r['fast']==sha(BUILD/'codec.so') and r['scalar']==sha(BUILD/'scalar.so'),
               (r['model'],'Conformance'))
    out={}
    for k,s,a in schedule():
        path=model_path(k,s,a,a)
        reg=fit[k,s,a]
        assertf(sha(path)==reg['export'] and reg['lock']==sha(PROTO/'training-lock.json') and
                path.stat().st_size==int(reg['export_bytes']),'Weight hash')
        b=ARMS[1-ARMS.index(a)]
        other=swapped(path,model_path(k,s,a,b),k,a)
        for u,p in ((a,path),(b,other)):
            out[f'{k}_{s}_{a}_{u}']=dict(sha256=sha(p),size=p.stat().st_size)
    cross=readcsv(RESULT/'independent.csv')
    tested=set()
    for r in cross:
        tag='_'.join(r[q] for q in ('codec','seed','train','route'))
        assertf(r['model']==out[tag]['sha256'] and r['source']==r['decoded'] and
                int(r['frames'])==250 and int(r['symbols'])==250*K[r['codec']] and
                r['cdfs_cpp']==r['cdfs_numpy'] and r['reference']==sha(CODE/'reference_wf.py'),tag)
        tested.add(tag)
    assertf(tested==set(out) and len(cross)==len(tested),'Independent reader coverage')
    return out
def sourcecheck():
    inventoried={}
    seen={field:set() for field in ('id','sha256','pcm')}
    before=readcsv(INPUTS/'fit-ec.csv')
    assertf(len(before)==557 and not any(r['id']=='track_0114924' for r in before),'Training roster')
    for field,original in [('id','id'),('sha256','source'),('pcm','clip')]:
        seen[field].update(r[original] for r in before)
    train_ids={r['id'] for r in before}
    for k in KINDS:
        fit=readcsv(INPUTS/f'fit-{k}.csv')
        table={r['split']+'/'+r['id']+'.'+SUFF[k]:r['container'] for r in fit}
        expected=read(PROTO/'ajuste'/({'ec':'ec128','ss':'ss128','mn':'mn96'}[k]+'-files.json'))
        assertf(len(fit)==557 and {r['id'] for r in fit}==train_ids and table==expected,k)
    for panel in COHORTS:
        cases=groups(panel)
        n=len(cases)
        assertf(n>0 and len(set(r['id'] for r in cases))==n==len(set(r['artist'] for r in cases)),panel)
        for field,prior in seen.items():
            fresh={r[field] for r in cases}
            assertf(len(fresh)==n and not (fresh&prior),(panel,field,'Duplicate'))
            prior.update(fresh)
        for k in KINDS:
            fixed=matrices(panel,k)
            assertf(len(fixed)==n,'Codec panels differ')
            for r in cases:
                q=fixed[r['id']]
                p=token_path(q)
                assertf(q['clip']==r['pcm'] and q['source']==r['sha256'] and k==q['codec'] and
                        int(q['levels'])==K[k] and int(q['fixed_bytes'])==p.stat().st_size and
                        sha(p)==q['container'] and int(r['seconds'])==EXCERPT,(panel,k,p))
                spec=inspect(p.read_bytes())
                assertf(spec.length==p.stat().st_size and spec.rows==int(q['rows'])
                      and spec.seconds==EXCERPT and spec.kind==k,p)
        inventoried[panel]=n
    assertf(inventoried['historical']==128,'Study 1 incomplete')
    return inventoried
def verify_attestation():
    for p in [PROTO/'plan.sha256',PROTO/'releases.sha256',ROOT/'06_pareto/replica.sha256',
              PROTO/'transfer-plan.sha256',PROTO/'transfer-releases.sha256']:
        for row in p.read_text().splitlines():
            h,f=row.split('  ',1)
            assertf(sha(ROOT/f)==h,f)
    for f,h in read(PROTO/'training-lock.json')['hashes'].items():
        assertf(sha(ROOT/f)==h,f)

def files():
    code=['common_wf.py','music.py','extract_wf.py','cohort.py','catalogue.py','roster.py','training.py',
          'engine.py','design.py','evaluate.py','timing.py','analysis.py','stats_test.py',
          'reference_wf.py','reference_check.py','toolchain.py','jamendo.py','portable_fit.py',
          'graph_check.py','traces_wf.py','editions.py','near.py','other_label.py','transfer.py',
          'transfer_list.py','vectors.py','pipeline_test.py','independent_stats.py']
    previous=['tokens.py','moss.py','books.py','recode.py','streams.py','paths_lab.py','audit.py','corpus.py',
              'replica_input.py','train.py','export.py','selection.py']
    return ([CODE/p for p in code]+[BASE/p for p in previous]+list((CODE/'native').glob('*.hpp'))+
          list((CODE/'native').glob('*.cpp'))+[FITTED,QC,PROTO/'training-lock.json',PROTO/'analysis.md',
          PROTO/'collection.md',PROTO/'releases.sha256',PROTO/'plan.sha256',PROTO/'release-notes.md']+
          list(INPUTS.glob('*.csv'))+list((RESULT/'external').glob('*.csv'))+list((RESULT/'transfer').glob('*.csv'))+
          [PROTO/'transfer.md',PROTO/'transfer-notes.md',PROTO/'transfer-plan.sha256',
           PROTO/'transfer-releases.sha256',PROTO/'transfer-credits.json',PROTO/'test-vectors.json']+
          [PROTO/'frozen-codecs.json',RESULT/'environment.json',RESULT/'independent.csv',
           RESULT/'graph.csv',RESULT/'history.csv',
           BASE/'locks/requirements-venv.txt',BASE/'locks/requirements-tf.txt'])
def specification():
    verify_attestation()
    return dict(schema='WF1.0',size=sourcecheck(),seeds=list(SEEDS),mode=MODE,group=0,
                configs=hashes(files()),model=digests(),executable=hashes([READER,BUILD/'codec.so',
                BUILD/'scalar.so'],BUILD))
def verify():
    seal=read(LOCAL_LOCK)
    assertf(seal['spec']==specification(),'Inputs, training or scoring files have changed')
    return seal['spec'],sha(LOCAL_LOCK)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('step',choices=['freeze','verify'])
    p.add_argument('--record',action='store_true',help='Record the original prospective seal')
    args=p.parse_args()
    with lock('wf-measurement'):
        if args.step=='freeze':
            if not LOCAL_LOCK.is_file():
                assertf(not SCORES.exists() and not TIMES.exists(),'Measurements already present')
                new=specification()
                freeze(LOCAL_LOCK,dict(utc=at(),spec=new))
            if args.record:
                freeze(PUBLIC_LOCK,read(LOCAL_LOCK))
        spec,check=verify()
        print(at(),check,spec['size'],len(spec['model']),'exports including swapped routes',flush=True)
