"""Common local paths, atomic file writes and process-safe run locks."""
import csv,fcntl,hashlib,io,json,os,sys,time
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime,timezone
CODE=Path(__file__).resolve().parent
F=CODE.parent
ROOT=F.parent
BASE=ROOT/'laboratorio'/'pareto'
sys.path.insert(0,str(BASE))
from paths_lab import WORK,TOKENS,put,sha
X=WORK/'within'
PROTO=F/'protocolo'
RESULT=F/'resultados'
KINDS=('ec','ss','mn')
SUFF=dict(ec='ecdc',ss='ss',mn='mn')
K=dict(ec=4,ss=12,mn=16)
ARMS=('now','lag')
SEEDS=tuple(range(202701,202709))
def at():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')
def assertf(ok,msg):
    if not ok:raise ValueError(str(msg))
def encode(o):
    return (json.dumps(o,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
def save(p,o):
    put(p,encode(o))
def freeze(p,o):
    if p.is_file():assertf(p.read_bytes()==encode(o),f'Existing seal differs at {p}')
    else:save(p,o)
    return sha(p)
def read(p):
    return json.loads(p.read_text())
def hashb(data):
    return hashlib.sha256(data).hexdigest()
def digest(x):
    return hashb(encode(x))
def readcsv(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def writerows(p,rows,keys=None):
    rows=list(rows)
    buf=io.StringIO()
    out=csv.DictWriter(buf,fieldnames=keys or list(rows[0]),lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    put(p,buf.getvalue().encode())
    return sha(p)
def hashes(files,relative_to=ROOT):
    return {str(p.relative_to(relative_to)):sha(p) for p in sorted(files)}
def name(kind,seed,arm):
    assertf(kind in KINDS and arm in ARMS,'Unknown arm or codec')
    return f'wf_{kind}_{seed}_{arm}'
def schedule():
    for i,s in enumerate(SEEDS):
        for j,k in enumerate(KINDS[i%3:]+KINDS[:i%3]):
            for a in ARMS[::(-1 if (i+KINDS.index(k))%2 else 1)]:
                yield k,s,a
@contextmanager
def lock(label,root=X):
    path=root/'locks'/(label+'.lock')
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('a+') as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError(f'Already running. See {path}')
        f.seek(0)
        f.truncate()
        print(os.getpid(),at(),*sys.argv,file=f,flush=True)
        try:yield
        finally:
            print('released',at(),file=f,flush=True)
            fcntl.flock(f,fcntl.LOCK_UN)
