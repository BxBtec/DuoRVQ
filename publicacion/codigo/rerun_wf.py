"""Prepare an isolated evaluation tree from the checked private review copy."""
from pathlib import Path
from common_wf import ROOT, RESULT, PROTO, X, lock, put, sha, save, assertf, read

def inputs():
    paths={}
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        digest,label=line.split('  ',1)
        p=ROOT/label
        assertf(not Path(label).is_absolute() and '..' not in Path(label).parts
                and p.resolve().is_relative_to(ROOT) and sha(p)==digest,label)
        # Review observations, fitted records and machine information never
        # seed a rerun. Frozen selections and codec container manifests do.
        if p==PROTO/'evaluation.json':continue
        if p.is_relative_to(RESULT) and p.relative_to(RESULT).parts[0] not in (
                'cohorts','external','transfer'):continue
        if p==ROOT/'Makefile' or p==ROOT/'publicacion/publicacion.mk' or label.startswith((
           '06_pareto/','publicacion/protocolo/','laboratorio/pareto/',
           'publicacion/codigo/','publicacion/resultados/')):
            paths[label]=digest
    return paths

def prepare():
    target=X/'rerun'
    assertf(ROOT!=target.resolve() and not target.is_symlink(),target)
    paths=inputs()
    mark=target/'.wf-copy.json'
    origin=dict(sums=sha(ROOT/'SHA256SUMS'),frozen_inputs=paths)
    if mark.exists():
        assertf(read(mark)==origin,'Work folder belongs to another package. Set PARETO_OUT to a fresh directory.')
    for label,digest in paths.items():
        dest=target/label
        assertf(dest.resolve().is_relative_to(target),label)
        if not dest.exists():put(dest,(ROOT/label).read_bytes())
        assertf(sha(dest)==digest,('Different rerun input',label))
    if not mark.exists():save(mark,origin)
    print('Verified',len(paths),'inputs for separate reproduction in',target)

if __name__=='__main__':
    with lock('rerun-preparation'):prepare()
