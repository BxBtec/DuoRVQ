"""Read-only progress check. A lock file can survive after the OS releases the lock."""
from common_wf import *
from collections import Counter

def active(folder=X,label=''):
    jobs={}
    for p in sorted((folder/'locks').glob('*.lock')):
        with p.open() as f:
            try:fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError:jobs.setdefault(f.readline().strip(),[]).append(p.stem)
            else:fcntl.flock(f,fcntl.LOCK_UN)
    for task,labels in jobs.items():print('ACTIVE'+label,task,'locks',','.join(labels))
def count(root,glob):return sum(1 for _ in root.glob(glob))
def latest(k):
    files=list((X/'logs').glob(k+'*.log'))
    if not files:return
    p=max(files,key=lambda t:t.stat().st_mtime)
    with p.open('rb') as f:
        f.seek(max(p.stat().st_size-4096,0))
        lines=f.read().decode(errors='replace').strip().splitlines()
    if lines:print(p.name,lines[-1][:132])
def main():
    print(at(),WORK)
    active()
    for w in sorted((X/'validation').glob('*/within-frame/salidas/pareto')):
        label=w.parents[2].name
        active(w/'within',' '+label)
        if (w/'tokens/train').is_dir():
            print(label,'recreated fit / 557',*[sum(count(w/'tokens'/g,'*.'+s+'.json')
                  for g in ('train','dev')) for s in SUFF.values()],
                  'completed fits',count(w/'within/fit','*/done.json'))
    print('Completed fits',count(X/'fit','*/done.json'),'/ 48')
    if (X/'training-progress.csv').exists():print('Verified pairs',len(readcsv(X/'training-progress.csv'))//2,'/ 24')
    src=[read(p) for p in sorted((X/'source').glob('*/primary.json'))]
    alt=[read(p) for p in sorted((X/'source').glob('*/second.json'))]
    print('External sources',len(src),'/ 65',dict(Counter(q['reason'] or 'provisional' for q in src)))
    print('Second editions',dict(Counter(q['status'] for q in alt)))
    extra=[read(p) for p in (X/'extra/source').glob('*/primary.json')]
    print('Additional label',len(extra),'/ 52',dict(Counter(q['reason'] or 'provisional' for q in extra)))
    repl=ROOT/'06_pareto/resultados/replica/muestra.csv'
    if repl.is_file():print('Replication files',sum((WORK/'mtg'/r['path']).is_file() for r in readcsv(repl)),'/ 128')
    for c in ('replica','external','historical','transfer'):
        cohort=RESULT/'cohorts'/(c+'.csv')
        n=len(readcsv(cohort)) if cohort.exists() else '?'
        src=TOKENS/('test' if c=='historical' else c)
        print(c,n,'tokens',*[count(src,'*.'+s+'.json') for s in SUFF.values()],
              'individual files',count(X/'study/scores'/c,'*/*/*.json'),
              'CPU pairs',count(X/'study/timing'/c,'*/*/*.json'))
    for q in ('entrenar','fuentes','dobles','replfetch','indices-replica','indices-external','medir','cpu',
              'panel-external','clean','pipeline-full','lectores','referencia','relectura',
              'secondary-download','secondary-panel','indices-transfer','stage3corpus','stage3-indices',
              'stage4','replay','validar','auditar','cerrar','grafos','restaurar','verificar',
              'tablas','estadistica','paquete','publicacion-final','resultado'):
        latest(q)
    for p in [PROTO/'evaluation.json',RESULT/'tables/decision.json']:
        if p.is_file():print(p.relative_to(ROOT),sha(p))
if __name__=='__main__':main()
