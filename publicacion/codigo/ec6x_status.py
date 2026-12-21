"""Inspect per-arm receipts and OS locks. Never estimate the effect from partial runs."""
from ec6x_data import *
import fcntl
from datetime import datetime,timezone

def check_lock(name):
    path=HOME/'locks'/(name+'.lock')
    if not path.exists():return 'not started'
    with path.open() as f:
        try:
            fcntl.flock(f,fcntl.LOCK_NB|fcntl.LOCK_SH)
        except BlockingIOError:
            return 'ACTIVE '+f.readline().rstrip()
        return 'idle'

def status():
    plan=roster()
    done={}
    for family,key in [('lm','meta'),('ec6x','ec6x')]:
        print(family,check_lock(key))
        done[family]=set()
        rec=[]
        totals=[]
        for panel in PANELS:
            wanted=[r for r in plan if r['panel']==panel and
                    (family!='lm' or panel!='historical' or r['id']==CONTROL)]
            n=0
            for r in wanted:
                path=filenames(r,family)[1]
                if path.is_file():
                    check_fixed(r)
                    receipt(r,family)
                    rec.append(path.stat().st_mtime)
                    n+=1
                    done[family].add(r['id'])
            totals.append(f"{panel} {n}/{len(wanted)}")
        print('  '+'  '.join(totals))
        if rec:print('  Latest verified receipt',datetime.fromtimestamp(max(rec),timezone.utc).isoformat(timespec='seconds'))
    paired=done['lm'] & done['ec6x']
    n=sum(r['id'] in paired for r in plan if r['panel'] in VALIDATION)
    print('Verified validation pairs',n,'/ 238. Original LM positive control:',int(CONTROL in paired),'/ 1 (production run).')
    if (OUT/'decision.json').exists():print('Exported decision',sha(OUT/'decision.json'))

if __name__=='__main__':status()
