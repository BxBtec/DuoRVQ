"""Audit the packaged files and the local links of the documents. Standard library only."""
from common_wf import *
import argparse,re
from urllib.parse import urlsplit,unquote

def check_documents(manifest):
    # Sealed plans keep references to old local files, so only current documents are checked.
    files=[ROOT/p for p in sorted(manifest) if p.endswith('.md') and not p.startswith('06_pareto/')
           and not p.startswith('publicacion/protocolo/') and p not in
           ('08_formatos/plan.md','pareto/protocol.md','pareto/mp3/protocol.md')]
    n=0
    for p in files:
        for match in re.finditer(r'(?:\]\(|src=")([^\s()"]+)[)"]',p.read_text(encoding='utf-8')):
            url=urlsplit(match[1])
            if url.scheme in ('https','http') or not url.path:continue
            link=(p.parent/unquote(url.path)).resolve()
            assertf(link.is_relative_to(ROOT),(p,match[1]))
            key=link.relative_to(ROOT).as_posix()
            assertf(key=='SHA256SUMS' or key in manifest or
                    (link.is_dir() and any(q.startswith(key+'/') for q in manifest)),('Missing link',p,match[1]))
            n+=1
    print('Verified',n,'local links in',len(files),'documents')

def record():
    """Rewrite the manifest from the files under version control."""
    import subprocess
    names=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT,text=True).split('\0')
    names=sorted(n for n in names if n and n!='SHA256SUMS')
    (ROOT/'SHA256SUMS').write_text(''.join(f'{sha(ROOT/n)}  {n}\n' for n in names))
    print('Recorded',len(names),'files')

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
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=('verify','record'))
    args=p.parse_args()
    dict(verify=verify,record=record)[args.phase]()
