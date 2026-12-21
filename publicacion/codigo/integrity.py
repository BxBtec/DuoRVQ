"""Audit a review tree or compare regenerated tables. Standard library only."""
from common_wf import *
import argparse,math,re
from urllib.parse import urlsplit,unquote

def check_documents(manifest):
    # Check only new study documents. Historical plans intentionally retain
    # references to old local artifacts outside the current package.
    files=[ROOT/'README.md', ROOT/'REPRODUCE.md', ROOT/'NOTICE.md',F/'paper.md',F/'supplement.md',F/'EC6X.md',F/'data-rights.md']
    files+=list(PROTO.glob('*.md'))+[ROOT/'pareto/results/REPORT.md',ROOT/'pareto/protocol.md',
        ROOT/'pareto/mp3/protocol.md',ROOT/'pareto/mp3/REPORT.md',ROOT/'08_formatos/README.md']
    n=0
    for p in files:
        body=p.read_text(encoding='utf-8')
        for match in re.finditer(r'\]\(([^\s()]+)\)',body):
            url=urlsplit(match[1])
            if url.scheme in ('https','http'):continue
            relative=unquote(url.path)
            if not relative:continue
            link=(p.parent/relative).resolve()
            assertf(not Path(relative).is_absolute() and link.is_relative_to(ROOT),(p,relative))
            key=link.relative_to(ROOT).as_posix()
            assertf(key=='SHA256SUMS' or key in manifest or (link.is_dir() and any(q.startswith(key+'/') for q in manifest)),
                ('Unpackaged link',p,relative))
            n+=1
        if p.name in ('paper.md','supplement.md'):
            assertf(all(s not in body for s in ('Awaiting locked','∅','〈','{{','Layout proof')),
                  ('Incomplete manuscript',p))
            cols=None
            tables=0
            for line in body.splitlines():
                if not line.startswith('|'):
                    cols=None
                    continue
                if cols is None:
                    tables+=1
                    cols=line.count('|')
                assertf(cols==line.count('|') and line.endswith('|'),('Malformed table',p,tables))
            assertf(tables==(16 if p.name=='paper.md' else 21),('Table coverage',p,tables))
    print('Verified',n,'local references and 37 Markdown tables')
def verify():
    lines=(ROOT/'SHA256SUMS').read_text().splitlines()
    seen=set()
    for line in lines:
        h,p=line.split('  ',1)
        assertf(p not in seen and not Path(p).is_absolute() and '..' not in Path(p).parts,p)
        assertf(sha(ROOT/p)==h,('Checksum mismatch',p))
        seen.add(p)
    print('Verified',len(seen),'packaged files')
    if 'README.md' in seen:check_documents(seen)
def compare():
    target=RESULT/'tables'
    got=X/'recomputed'
    assertf({p.name for p in target.glob('*.csv')}=={p.name for p in got.glob('*.csv')},'Set of tables')
    assertf(read(target/'decision.json')==read(got/'decision.json'),'Decision')
    same=0
    cells=0
    for p in sorted(target.glob('*.csv')):
        r=got/p.name
        a,b=readcsv(p),readcsv(r)
        if sha(p)==sha(r):same+=1
        assertf(len(a)==len(b),p.name)
        for i,(left,right) in enumerate(zip(a,b)):
            assertf(left.keys()==right.keys(),p)
            for j,v in left.items():
                cells+=1
                if v==right[j]:continue
                assertf(math.isclose(float(v),float(right[j]),abs_tol=1e-8,rel_tol=1e-10),
                        (p.name,i,j,v,right[j]))
    print('Verified decision and',cells,'table cells. Byte-identical tables',same,'of',len(list(target.glob('*.csv'))))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=('verify','tables'))
    args=p.parse_args()
    verify() if args.phase=='verify' else compare()
