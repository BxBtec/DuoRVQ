"""Compare a local reproduction to the supplied evidence, without measuring a score."""
from common_wf import *
import argparse

SAMPLES=('historical','external','replica','transfer')
CASES=('fit',)+SAMPLES

def unique(records):
    out={(r['codec'],int(r['seed']),r['arm']):r for r in records}
    assertf(len(records)==len(out)==48 and set(out)==set(schedule()),'Missing or duplicated fit')
    return out

def panels(second,names):
    confirmed={}
    for name in names:
        if name=='fit':continue
        label=Path('cohorts')/(name+'.csv')
        ref=readcsv(RESULT/label)
        assertf(ref==readcsv(second/label),('Different input roster',name))
        confirmed[name]=dict(artists=len(ref),roster=sha(second/label))
        print(name,len(ref),'identical roster records')
    return confirmed

def representations(second,out,names):
    report=[]
    for panel in names:
        for k in KINDS:
            label=Path('cohorts')/(panel+'-'+k+'.csv')
            planned=readcsv(RESULT/label)
            observed=readcsv(second/label)
            assertf(planned==observed,('Different extraction record',label))
            container_hashes={}
            for row in observed:
                rel=row['split']+'/'+row['id']+'.'+SUFF[k]
                p=out/'tokens'/rel
                assertf(p.resolve().is_relative_to(out.resolve()) and row['codec']==k,rel)
                assertf(p.stat().st_size==int(row['fixed_bytes']) and sha(p)==row['container'],rel)
                container_hashes[rel]=row['container']
            assertf(len(container_hashes)==len(observed)>0,('Incomplete roster',label))
            print(panel,k,len(observed),'byte-identical fixed containers')
            report.append(dict(panel=panel,codec=k,files=len(observed),sha256=digest(container_hashes)))
    return report

def fitting(second,out):
    ref=unique(readcsv(RESULT/'training.csv'))
    fitted=unique(readcsv(second/'training.csv'))
    records=[]
    same=('name','checkpoints','init','inputs','lock','mlx','offsets','params','probe','recipe',
          'steps','export_bytes')
    for k,s,a in schedule():
        x,y=ref[k,s,a],fitted[k,s,a]
        run=name(k,s,a)
        diff=[key for key in same if x[key]!=y[key]]
        assertf(not diff,('Training condition mismatch',run,diff))
        path=out/'within/models'/(run+'.rvq')
        assertf(sha(path)==y['export'] and path.stat().st_size==int(y['export_bytes']),path)
        absolute=abs(float(x['valid'])-float(y['valid']))
        records.append(dict(codec=k,seed=s,arm=a,trace=y['checkpoints'],terminal=y['terminal'],
                  deployed=y['export'],tensor_match=x['terminal']==y['terminal'],
                  export_match=x['export']==y['export'],absolute_monitor_delta=absolute))
    for field in ('tensor_match','export_match'):
        print(field,sum(r[field] for r in records),'of',len(records))
    print('Max |difference| in the final monitor (bits)',max(r['absolute_monitor_delta'] for r in records))
    return records

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,default=X/'rerun',help='Root of a separate reproduction')
    p.add_argument('--work',type=Path,default=WORK,help='Output root with regenerated tokens and predictors')
    p.add_argument('--cases',nargs='+',choices=CASES,default=CASES)
    p.add_argument('--panels-only',action='store_true')
    p.add_argument('--fits',action='store_true')
    p.add_argument('--report',type=Path,default=X/'comparison.json')
    a=p.parse_args()
    second=a.run.resolve()/'publicacion/resultados'
    assertf(second.resolve()!=RESULT.resolve() and second.is_dir(),'Use a separate reproduction')
    assertf(len(a.cases)==len(set(a.cases)),'Duplicate panel')
    info=dict(rosters=panels(second,a.cases))
    if not a.panels_only:
        info['fixed']=representations(second,a.work,a.cases)
        if a.fits:info['fits']=fitting(second,a.work)
    else:assertf(not a.fits and info['rosters'],'Choose roster comparisons')
    assertf(a.report.resolve().is_relative_to(X.resolve()) and a.report.suffix=='.json',
        'Keep the comparison in the local output directory')
    save(a.report,info)
    print('Verified report',a.report,sha(a.report))

if __name__=='__main__':main()
