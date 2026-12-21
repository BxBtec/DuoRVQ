"""Paths are anchored at the experiment, never in the user's downloads."""
import hashlib
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPORT = ROOT / '06_pareto'
WORK = Path(os.getenv('PARETO_OUT', ROOT / 'salidas/pareto')).resolve()
OLD = WORK / 'Audio-Pareto'
DATA = WORK / 'mtg'
TOKENS = WORK / 'tokens'
# Before any test measurement, the independent content audit found a second
# master of one held-out recording under a different published artist ID.
# Keep it available for the audit only. Never fit it, even in a control.
QUARANTINE = frozenset({'track_0114924'})


def admissible(p):
    return p.parent.name!='test' and p.stem not in QUARANTINE


os.environ['TORCH_HOME'] = str(WORK / 'torch')
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS', 'TF_NUM_INTRAOP_THREADS', 'TF_NUM_INTEROP_THREADS'):
    os.environ[key] = '1'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'


def sha(path):
    with open(path, 'rb') as fh:
        return hashlib.file_digest(fh, 'sha256').hexdigest()


def put(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(path.suffix + f'.{os.getpid()}.part')
    tmp.write_bytes(data)
    tmp.replace(path)
