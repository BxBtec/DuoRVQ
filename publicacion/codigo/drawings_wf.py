"""Export the paper figures as tightly cropped, accessible SVGs."""
from paper_data import F, TEXT, Study
from paper_figures import FIGURES
import argparse, os, re, subprocess, shutil, xml.etree.ElementTree as ET
from pathlib import Path
from html import escape

def make(study,key,dest):
    figure=FIGURES[key](study)
    folder=dest/key
    folder.mkdir(exist_ok=True,parents=True)
    base=(TEXT/'layout.tex').read_text()
    pre=base[:base.index(r'\hypersetup')]
    doc=pre+r"""
\usepackage[active,tightpage]{preview}
\setlength{\PreviewBorder}{1bp}
\PreviewEnvironment{tikzpicture}
\begin{document}
"""+figure.graph+"\n"+r"\end{document}"+"\n"
    (folder/'figure.tex').write_text(doc)
    env=dict(os.environ,SOURCE_DATE_EPOCH='1797724800',FORCE_SOURCE_DATE='1',TZ='UTC')
    with (folder/'compile.log').open('w') as log:
        subprocess.run(['pdflatex','-halt-on-error','-no-shell-escape','-interaction=nonstopmode','figure.tex'],
                       stdout=log,stderr=subprocess.STDOUT,cwd=folder,check=True,env=env)
    check=(folder/'figure.log').read_text(errors='replace')
    if 'Missing character' in check or not re.search(r'written on figure.pdf \(1 page,',check):
        raise ValueError('Invalid one-page figure '+key)
    subprocess.run(['pdftocairo','-svg','figure.pdf','vector.svg'],check=True,cwd=folder,env=env)
    # Preserve the path and glyph references written by Cairo. Supply a
    # non-visual description even when a viewer cannot extract those glyphs.
    svg=(folder/'vector.svg').read_text()
    alt=re.sub(r'\[([^\]]+)\]\([^)]+\)',r'\1',figure.alternate)
    heading=escape(figure.title)
    details=escape(alt+' '+figure.note)
    svg=svg.replace('<svg ','<svg role="img" aria-labelledby="title description" ',1)
    i=svg.index('>',svg.index('<svg '))+1
    svg=svg[:i]+f'\n<title id="title">{heading}</title>\n<desc id="description">{details}</desc>'+svg[i:]
    tree=ET.fromstring(svg)
    identifiers=[item.attrib['id'] for item in tree.iter() if 'id' in item.attrib]
    if len(identifiers)!=len(set(identifiers)):raise ValueError('Duplicate identifier')
    for item in tree.iter():
        if item.tag.rsplit('}',1)[-1].lower() in ('image','script','foreignobject'):
            raise ValueError('Unexpected external or raster content')
        for name,value in item.attrib.items():
            if name.endswith('href') and (not value.startswith('#') or value[1:] not in identifiers):
                raise ValueError('Broken reference '+value)
    output=dest/(key+'.svg')
    output.write_text(svg)
    print(key,tree.get('viewBox'),output.stat().st_size,'bytes')
    return output

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--proof',action='store_true')
    p.add_argument('--record',action='store_true')
    p.add_argument('--check',action='store_true')
    p.add_argument('--dest',type=Path,default=F/'tmp/pdfs')
    a=p.parse_args()
    if a.proof and (a.record or a.check):raise ValueError('No recording from a proof')
    s=Study(proof=a.proof)
    root=a.dest/('drawing-proof' if a.proof else 'figures')
    for key in FIGURES:
        path=make(s,key,root)
        official=F/'output/figures'/path.name
        if a.record:
            official.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,official)
        if a.check:print('SVG binary identity on this toolchain:',path.read_bytes()==official.read_bytes())

if __name__=='__main__':main()
