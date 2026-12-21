"""Isolated integration test for real archiving, resumption, timing and statistics.

Six small predictors from the CPU Quickstart are reused across mock seed
positions. All indices are generated here. No study data or fitted study
parameters are opened. Everything is written below a temporary directory.
"""
import argparse,os,struct,tempfile
from contextlib import ExitStack
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from common_wf import *
from engine import swapped
from streams import rebuild,inspect,ec_header
import design,evaluate,timing,analysis,independent_stats
import numpy as np

def synth(k,seconds,g):
    if k=='ec':
        h=ec_header(48000*seconds)
        head=h+struct.pack('>f',.33)*len(inspect(h).sizes)
    else:
        head=struct.pack('<4sIH',b'SS10' if k=='ss' else b'MS10',
                         48000*seconds//(1920 if k=='ss' else 3840),K[k])
    s=inspect(head)
    tokens=g.integers(0,1024,size=(s.rows,K[k]),dtype=np.uint16)
    return rebuild(head,tokens)

def expected_error(call,label):
    try:call()
    except (ValueError,KeyError):return
    raise RuntimeError('Missed error in '+label)

def exercise(tmp,trial,seconds,jobs):
    rng=np.random.default_rng(717)
    n=2
    data=tmp/'tokens'
    mockstudy=tmp/'fake'
    dataroot=mockstudy/'resultados'
    results=dataroot/'primary'
    fixtures=dataroot/'cohorts'
    for panel in design.COHORTS:
        roster=[dict(cohort=panel,id=f'mock_{panel}_{i}',artist=f'artist_{i}',hf_db=-85+30*i,
                dual_mono=0,acoustic_flag=i,second_edition='identical' if i else 'different',
                other_ids='',performer_group=i,master_credit=i,hiphop=i) for i in range(n)]
        writerows(fixtures/(panel+'.csv'),roster)
        for k in KINDS:
            records=[]
            for j,r in enumerate(roster):
                a=synth(k,seconds,rng)
                put(data/panel/(r['id']+'.'+SUFF[k]),a)
                records.append(dict(codec=k,id=r['id'],split=panel,rows=inspect(a).rows,
                     fixed_bytes=len(a),container=hashb(a),clip=digest([panel,j])))
            writerows(fixtures/(panel+'-'+k+'.csv'),records)
    fit={}
    models={}
    records=[]
    for q in readcsv(trial/'short/summary.csv'):
        k,a=q['codec'],q['arm']
        path=trial/'short/models'/(name(k,3100,a)+'.rvq')
        assertf(sha(path)==q['model'],path)
        paired=swapped(path,tmp/'switched'/path.name,k,a)
        for s in SEEDS:
            fit[k,s,a]=dict(params=q['params'],export=sha(path))
            records.append(dict(codec=k,seed=s,arm=a,**fit[k,s,a],export_bytes=q['bytes'],
                    steps=q['steps'],init=q['init'],offsets=q['offsets'],inputs='fixture',
                    mlx='fixture',checkpoints='fixture',probe='fixture'))
            for u in ARMS:
                src=path if a==u else paired
                dest=tmp/('models' if a==u else 'swap')/(name(k,s,a)+'.rvq')
                dest.parent.mkdir(exist_ok=True,parents=True)
                os.link(src,dest)
                models[f'{k}_{s}_{a}_{u}']=dict(size=src.stat().st_size,sha256=sha(src))
    assertf(len(models)==96,'The trial must include all three codecs')
    writerows(dataroot/'training.csv',records)
    sig=freeze(mockstudy/'protocolo/evaluation.json',dict(test_only=True,seconds=seconds))
    with ExitStack() as context:
        for module in (design,evaluate,timing,analysis):
            context.enter_context(patch.multiple(module,X=tmp,TOKENS=data,SCORES=tmp/'files',
                EXCERPT=seconds,INPUTS=fixtures,TIMES=tmp/'timing'))
        context.enter_context(patch.dict(os.environ,WF_RESULTS=str(results)))
        assertf(design.score_root()==results,'Temporary root required')
        spec=dict(size={p:n for p in design.COHORTS},model=models)
        total=0
        def job(t,action='measure'):return evaluate.collect(t,models,sig,action)
        for panel in design.COHORTS:
            tasks=list(design.cells(panel))
            expected_error(lambda:job(tasks[0],'audit'),'unfinished job')
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                rows=list(pool.map(job,tasks))
            total+=len(rows)
            assertf(rows==[job(t,'audit') for t in tasks],'Receipt mismatch')
            assertf(job(tasks[0])==job(tasks[0],'reread'),'Resumption or separate read')
            expected_error(lambda:evaluate.collect(tasks[0],models,'wrong','audit'),'foreign receipt')
            evaluate.table(panel,rows)
        assertf(total==480,'Mock coverage')
        f=results/'external/files.csv'
        rows=readcsv(f)
        validate=lambda:analysis.check_rows('external',results,fit,spec,sig)
        for title,invalid in [('duplicate',rows+[rows[0]]),('missing',rows[1:]),
            ('changed score',[dict(rows[0],bytes=2),*rows[1:]]),
            ('damaged restoration',[dict(rows[0],decoded='wrong'),*rows[1:]])]:
            writerows(f,invalid)
            expected_error(validate,title)
        writerows(f,rows)
        validate()
        device=freeze(results/'device.json',dict(for_testing_only=True))
        for panel in design.BENCH:
            elapsed=[]
            for k in KINDS:
                for s in SEEDS:
                    with ExitStack() as stack:
                        paths={a:design.model_path(k,s,a,a) for a in ARMS}
                        rr=timing.warm(stack,paths,synth(k,seconds,rng))
                        t=timing.block(panel,k,s,rr,sig,device,'measure')
                        assertf(t==timing.block(panel,k,s,{},sig,device,'audit'),'Timing resumption')
                        elapsed.extend(t)
            writerows(results/panel/'timing.csv',elapsed)
        out={label:[] for label in ('main','seeds','artists','depth','swaps','sensitivity','cpu','cpu_seeds')}
        for panel in design.COHORTS:analysis.compute(panel,results,fit,spec,sig,out)
        assertf([len(x) for x in out.values()]==[12,96,24,128,6,33,18,72],'Table coverage')
        for r in out['main']:
            if r['cohort']=='external':assertf(r['status']=='insufficient cohort','Tiny cohorts')
            assertf(r['seed_sd']<1.e-12,'Identical mock seed slots')
        tables=dataroot/'tables'
        for label,items in out.items():writerows(tables/(label+'.csv'),items)
        save(tables/'decision.json',dict(directional_all_three=False,above_one_point_all_three=False))
        with patch.multiple(independent_stats,STUDY=mockstudy,DATA=dataroot,EXPECTED_SECONDS=seconds):
            independent_stats.run(tables,None)
            altered=[dict(r,adjusted_lo=-9999) for r in out['main']]
            writerows(tables/'main.csv',altered)
            expected_error(lambda:independent_stats.run(tables,None),'modified interval')
            writerows(tables/'main.csv',out['main'])
        t=results/'replica/timing.csv'
        rows=readcsv(t)
        rows[0]['order']=1-int(rows[0]['order'])
        writerows(t,rows)
        expected_error(lambda:analysis.compute('replica',results,fit,spec,sig,out),'wrong order')
        print('Passed',total,'mock archives, 864 timed reads, 8 tables, a second calculation and 14 intentional failures.')
        print('All inputs are synthetic. The shared mock seed slots have no scientific interpretation.')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--trial',type=Path,required=True,help='Run directory from make own or quickstart')
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--seconds',type=int,choices=(2,180),default=2)
    args=p.parse_args()
    assertf((args.trial/'check.csv').is_file(),'Provide a completed trial directory')
    with tempfile.TemporaryDirectory(dir=X,prefix='selftest-') as tmp:
        exercise(Path(tmp),args.trial,args.seconds,args.jobs)
