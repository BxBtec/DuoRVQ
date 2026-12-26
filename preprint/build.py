"""Typeset preprint.md and supplement.md as PDF. Markdown is the only source of the text.

Needs Python 3.12 and pdfLaTeX. Figures are redrawn separately by figures.py.
"""
import argparse, os, re, shutil, subprocess, tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
REPO=re.search(r'^repository-code: "?([^"\n]+)',(ROOT/'CITATION.cff').read_text(),re.M)[1]
CHARS={'&':r'\&','%':r'\%','#':r'\#','_':r'\_','{':r'\{','}':r'\}','$':r'\$','~':r'\textasciitilde{}',
  '^':r'\textasciicircum{}','\\':r'\textbackslash{}','−':r'\ensuremath{-}','×':r'\ensuremath{\times}',
  '⅓':r'\kern.04em\ensuremath{{}^{1}\!/\!_{3}}','’':"'",'‘':'`','“':'``','”':"''",'–':'--','—':'---',
  '≥':r'\ensuremath{\ge}','≤':r'\ensuremath{\le}','→':r'\ensuremath{\rightarrow}','Δ':r'\ensuremath{\Delta}',
  '·':r'\textperiodcentered{}','\u00a0':'~'}
TOKEN=re.compile(r'(\$[^$]+\$|`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\[\]]+\]\([^()\s]+\))')


def esc(s):
    return ''.join(CHARS.get(c,c) for c in s)


def target(url):
    if url.startswith(('https://','http://')):
        return url
    path,_,mark=url.partition('#')
    path=(HERE/path).resolve().relative_to(ROOT).as_posix()
    if not (ROOT/path).exists():
        raise ValueError(('Broken link',url))
    return f'{REPO}/blob/main/{path}'+('#'+mark if mark else '')


def inline(text):
    out=[]
    for t in TOKEN.split(text):
        if not t:
            continue
        if t[0]=='$' and len(t)>1:
            out.append(t)
        elif t[0]=='`' and len(t)>1:
            code=esc(t[1:-1]).replace('/',r'/\allowbreak{}').replace(r'\_',r'\_\allowbreak{}')
            out.append(r'{\ttfamily\fontsize{9.2}{12}\selectfont '+code+'}')
        elif t.startswith('**') and len(t)>4:
            out.append(r'\textbf{'+inline(t[2:-2])+'}')
        elif t[0]=='*' and t[-1]=='*' and len(t)>2:
            out.append(r'\textit{'+inline(t[1:-1])+'}')
        elif m:=re.fullmatch(r'\[([^\[\]]+)\]\(([^()\s]+)\)',t):
            url=target(m[2]).replace('%',r'\%').replace('#',r'\#')
            out.append(r'\href{'+url+'}{'+inline(m[1])+'}')
        else:
            out.append(esc(t))
    return ''.join(out)


def heading(line,kind):
    m=re.fullmatch(r'\*\*('+kind+r' S?\d+)\. (.+?)\*\*',line)
    return r'\FigureTitle{'+m[1]+'}{'+inline(m[2])+'}' if m else None


def table(block):
    rows=[[c.strip() for c in line.strip().strip('|').split('|')] for line in block.splitlines()]
    if len({len(r) for r in rows})!=1:
        raise ValueError(('Uneven table',block[:90]))
    cols=''.join('r' if c.endswith(':') else 'l' for c in rows[1])
    size=9.3 if len(cols)<8 else 8.7
    body=[' & '.join(inline(c) for c in r)+r'\\' for r in rows[2:]]
    head=' & '.join(r'\textbf{'+inline(c)+'}' for c in rows[0])
    return '\n'.join([r'\begin{wfarray}{'+cols+'}{'+str(size)+'}',head+r'\\\midrule[.45pt]',*body,r'\end{wfarray}'])


def convert(md,short):
    blocks=[b.strip('\n') for b in re.split(r'\n[ \t]*\n',md.strip())]
    title=blocks[0].removeprefix('# ')
    tex=[(HERE/'layout.tex').read_text().replace('@@TITLE@@',esc(title)).replace('@@SHORT@@',esc(short)),
         r'\TitleText{'+esc(title)+'}',
         r'{\sffamily\fontsize{10.3}{13.4}\selectfont\color{slate}'+inline(blocks[1])+r'\par}\vspace{1pt}']
    i=2
    references=False
    def float_block(parts):
        # Title, body and note always share a page.
        tex.append(r'\par\addvspace{8pt}\noindent\begin{minipage}{\linewidth}\setlength{\parskip}{4pt}')
        tex.extend(parts)
        tex.append(r'\end{minipage}\par\addvspace{8pt}')
    while i<len(blocks):
        b=blocks[i]
        i+=1
        if b.startswith('$$'):
            tex.append(r'\['+b[2:-2]+r'\]')
        elif b.startswith('### '):
            tex.append(r'\Sub{'+inline(b[4:])+'}')
        elif b.startswith('## '):
            references=b=='## References'
            tex.append(r'\Heading{'+inline(b[3:])+r'}\pdfbookmark[1]{'+esc(b[3:])+'}{h'+str(i)+'}')
        elif t:=heading(b,'Table'):
            parts=[t,table(blocks[i])]
            i+=1
            if i<len(blocks) and re.fullmatch(r'\*[^*].*[^*]\*',blocks[i],re.S):
                parts.append(r'\Note{'+inline(blocks[i][1:-1])+'}')
                i+=1
            float_block(parts)
        elif m:=re.fullmatch(r'!\[([^\]]*)\]\(figures/(\w+)\.svg\)',b):
            caption=re.fullmatch(r'\*\*(Figure \d+)\. (.+?)\*\* (.+)',blocks[i],re.S)
            i+=1
            float_block([r'\FigureTitle{'+caption[1]+'}{'+inline(caption[2])+'}',
                r'\noindent\makebox[\linewidth][c]{\includegraphics{figures/'+m[2]+'.pdf}}',
                r'\Note{'+inline(caption[3])+'}'])
        elif b.startswith('```'):
            lines=b.splitlines()[1:-1]
            tex.append(r'{\ttfamily\fontsize{9.2}{12.4}\selectfont\raggedright '+r'\\'.join(esc(x) for x in lines)+r'\par}')
        elif references and re.match(r'\d+\. ',b):
            tex.append(r'\begingroup\raggedright\fontsize{9.8}{12.2}\selectfont\setlength{\parskip}{2pt}')
            for line in b.splitlines():
                n,rest=line.split('. ',1)
                tex.append(r'\TheRef{'+n+'}{'+inline(rest)+'}{}')
            tex.append(r'\endgroup')
        elif b.startswith('* '):
            tex.append(r'\begin{itemize}[leftmargin=13pt,itemsep=1.5pt,topsep=1pt,parsep=1pt]')
            tex.extend(r'\item '+inline(x) for x in re.split(r'\n\* ',b[2:]))
            tex.append(r'\end{itemize}')
        elif b.startswith(('|','#','@')):
            raise ValueError(('Unexpected block',b[:80]))
        else:
            tex.append(inline(b.replace('\n',' '))+r'\par')
    return '\n'.join(tex)+'\n'+r'\end{document}'+'\n'


def build(stem,out):
    short={'preprint':'','supplement':'Supplement · '}[stem]
    title=(HERE/'preprint.md').read_text().split('\n',1)[0].removeprefix('# ')
    tex=convert((HERE/(stem+'.md')).read_text(),short+title)
    env=dict(os.environ,SOURCE_DATE_EPOCH='1797724800',FORCE_SOURCE_DATE='1',TZ='UTC')
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        (d/(stem+'.tex')).write_text(tex)
        shutil.copytree(HERE/'figures',d/'figures')
        for _ in range(3):
            r=subprocess.run(['pdflatex','-halt-on-error','-no-shell-escape','-interaction=nonstopmode',stem+'.tex'],
                             cwd=d,env=env,capture_output=True)
            if r.returncode:
                raise SystemExit(r.stdout.decode(errors='replace')[-2500:])
        log=(d/(stem+'.log')).read_text(errors='replace')
        flags=[x for x in log.splitlines() if any(k in x for k in
               ('Overfull','undefined','Missing character','Token not allowed'))]
        pages=re.search(r'\((\d+) pages?',log)[1]
        out.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(d/(stem+'.pdf'),out/(stem+'.pdf'))
    print(out/(stem+'.pdf'),pages,'pages')
    for x in flags:
        print('  ',x)
    return not flags


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=HERE)
    a=p.parse_args()
    if not all([build(s,a.out) for s in ('preprint','supplement')]):
        raise SystemExit('Inspect the typesetting warnings above')
