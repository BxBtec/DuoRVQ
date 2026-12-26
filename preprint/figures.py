"""Redraw the figures of the preprint from the tabulated results. Needs pdfLaTeX and Poppler."""
import csv, os, shutil, subprocess, tempfile
import xml.etree.ElementTree as ET
from html import escape
from math import ceil, floor, log10
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PANEL=dict(historical='Jamendo original',replica='Jamendo reserved',external='Pueblo Nuevo',transfer='blocSonic')
AREA=ROOT/'publicacion/resultados/ec6x'


def rows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))



def node(x,y,label,color='ink',size=9.0,align='center',bold=False):
    weight=r'\bfseries' if bold else ''
    return (rf'\node[inner sep=0pt,outer sep=0pt,anchor={align},text={color},'
       rf'font={{\sffamily{weight}\fontsize{{{size}}}{{{size+1.6}}}\selectfont}}] at ({x:.5f},{y:.5f})'
       '{'+label+'};')

def line(x1,y1,x2,y2,color='edge',w=.5,opt=''):
    return rf'\draw[{color},line width={w}pt{opt}] ({x1:.5f},{y1:.5f})--({x2:.5f},{y2:.5f});'

def rect(x,y,width,height,color,stroke='none',roundcorner=0.):
    return (rf'\path[fill={color},draw={stroke},line width=.65pt,rounded corners={roundcorner}pt]'
            rf' ({x:.4f},{y:.4f}) rectangle ++({width:.4f},{height:.4f});')

def dot(x,y,color,rad=2.2,outline='white'):
    return rf'\path[draw={outline},line width=.42pt,fill={color}] ({x:.5f},{y:.5f}) circle ({rad}pt);'

def frame(parts,h,w=16.35):
    return '\n'.join([r'\begin{tikzpicture}[x=1cm,y=1cm,line cap=round]',
        rf'\path[use as bounding box] (0,0) rectangle ({w:.2f},{h:.4f});',*parts,r'\end{tikzpicture}'])

def scale(values,n=5):
    lo=min(0.,min(values))
    hi=max(0.,max(values))
    approx=max(.0001,(hi-lo)/n)
    base=10.**floor(log10(approx))
    inc=next(a*base for a in (1.,1.5,2.,2.5,3.,4.,5.,6.,8.,10.) if a*base>=approx)
    first,last=floor(lo/inc),ceil(hi/inc)
    if first==last:last+=1
    return first*inc,last*inc,[j*inc for j in range(first,last+1)]

def label(q):
    return format(q,'.5g').replace('-',r'\ensuremath{-}')


def export(name,graph,title,text):
    """TikZ to a cropped PDF for the preprint and an SVG with a text description for Markdown."""
    base=(HERE/'layout.tex').read_text()
    doc=base[:base.index(r'\hypersetup')]+r"""
\usepackage[active,tightpage]{preview}
\setlength{\PreviewBorder}{1bp}
\PreviewEnvironment{tikzpicture}
\begin{document}
"""+graph+'\n'+r'\end{document}'+'\n'
    env=dict(os.environ,SOURCE_DATE_EPOCH='1797724800',FORCE_SOURCE_DATE='1',TZ='UTC')
    out=HERE/'figures'
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        (d/'f.tex').write_text(doc)
        subprocess.run(['pdflatex','-halt-on-error','-no-shell-escape','-interaction=nonstopmode','f.tex'],
                       cwd=d,env=env,check=True,stdout=subprocess.DEVNULL)
        if 'Missing character' in (d/'f.log').read_text(errors='replace'):
            raise ValueError(name)
        subprocess.run(['pdftocairo','-svg','f.pdf','f.svg'],cwd=d,env=env,check=True)
        shutil.copyfile(d/'f.pdf',out/(name+'.pdf'))
        svg=(d/'f.svg').read_text().replace('<svg ','<svg role="img" aria-labelledby="t d" ',1)
    i=svg.index('>',svg.index('<svg '))+1
    # A white plate keeps the figure legible on GitHub's dark theme.
    plate='<rect width="100%" height="100%" fill="#fff"/>'
    svg=svg[:i]+f'\n<title id="t">{escape(title)}</title>\n<desc id="d">{escape(text)}</desc>\n{plate}'+svg[i:]
    ET.fromstring(svg)
    (out/(name+'.svg')).write_text(svg)
    print(name,len(svg),'bytes')


def tracks():
    pairs=rows(AREA/'pairs.csv')
    summary={r['panel']:r for r in rows(AREA/'summary.csv')}
    curves={p:sorted(100*(1-int(r['ec6x_bytes'])/int(r['lm_bytes'])) for r in pairs if r['panel']==p) for p in PANEL}
    lo,hi,ticks=scale([v for c in curves.values() for v in c],5)
    def y(v):return .41+2.81*(v-lo)/(hi-lo)
    parts=[node(.98,y(t),label(t)+r'\%','slate',8.35,'east') for t in ticks]
    for n,p in enumerate(PANEL):
        x,w=1.16+n*3.83,3.57
        color='slate' if p=='historical' else 'ocean'
        parts.extend([rect(x,.37,w,2.89,'mist',roundcorner=1.6),node(x+w/2,3.67,PANEL[p],color,9.8,'center',True)])
        for v in ticks:
            parts.append(line(x,y(v),x+w,y(v),'edge' if v==0 else 'fine',.75 if v==0 else .42))
        total=y(float(summary[p]['saving_pct']))
        parts.append(line(x,total,x+w,total,'copper',.85,',dash pattern=on 2pt off 2pt'))
        for j,v in enumerate(curves[p]):
            parts.append(dot(x+.06+(w-.12)*j/(len(curves[p])-1),y(v),color if v>0 else 'copper',
                             .86 if len(curves[p])>100 else 1.07,outline='none'))
    text=' '.join(f"{PANEL[p]}, {float(summary[p]['saving_pct']):.2f}% in total, {summary[p]['wins']} of {summary[p]['n']} files smaller."
                  for p in PANEL)
    export('tracks',frame(parts,4),'Bytes saved by DuoRVQ on every track',text)


if __name__=='__main__':
    tracks()
