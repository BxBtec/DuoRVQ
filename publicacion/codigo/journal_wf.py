"""A two-column editorial copy built from the exact manuscript, figures and data."""
from paper_data import F,TEXT,Study,K,NAME,SHORT,PANEL,CODES
from manuscript import Paper,esc,ref_parts,build
from supplement import Details,Appendix
from paper_figures import FIGURES,route
from pathlib import Path
import argparse, shutil, re

H_SMALL=dict(
  pilot=['Set','Input','Past','Current','Gain','Seeds (%)','Wins'],
  mini=['Train','Test','Past (B)','Current (B)','Gain','Low','High'],
  paired_bounds=['Unit','Original (%)','MP3 (%)','Change (pp)'],
  paired_times=['Input','Clock','Pass','LM','Duo','Gain','Faster'],
  models=['Model','d','A','D','Batch × T','Steps','Parameters','Bytes'],
  samples=['Source','Role','Format','n','Hours'],
  containers=['Model','File','Hz','K','Rows','Indices','Bytes'],
  mechanisms=['Model','First','Later','Ideal','Stored','Residual'],
  swaps=['Model','P to C','95%','C to P','95%'],
  installed=['Model','Weights','Past + M','Current + M','Files','Total'],
  coverage=['Panel','Acts','Pairs / codec','Matched','Switched','Timed'],
  playback=['System','Mean file (B)','Model (B)','Acts','CPU (s)'],
  earlier=['Codec','Extra params','Extra B','Time-only','Prefix','Wins','Net B'],
  savings=['Set','Codec','Past','Current','G (%)','Art. 95%','Cross 95%','98⅓%'],
  influence=['Set','Codec','Min.','Median','Max.','Larger','Tied','Omit act','Omit seed'],
  ec6x_detail=['Set','LM (B)','EC6X (B)','Med.','Omit one','Δ (pp) and 95%'],
  prior=['Model','Base','Other','G','95%','Model Δ'])
NOTES=dict(
  pilot='Past and Current are mean bytes per file, Gain and Seeds are percentages. Wins count tracks favoring Current across eight seeds. The last pair keeps one track per performer group.',
  mini='Mean bytes across eight test tracks. Gain is the pooled percent saving. Low and High give individual seed percentages.',
  paired_times='Mean seconds for the LM and DuoRVQ per 180 s. Gain gives percent saved. Faster counts tracks with less time for DuoRVQ. Both uses the mean across passes.',
  models='EC, SS and MN denote EnCodec, SpectroStream and MOSS Nano. Width d, attention count A, depth D and crop length T are fixed within pairs. Bytes include predictor header and scales.',
  samples='Each sample uses one 180-second excerpt per act. Intervals are estimated separately.',
  containers='K levels are stored at each row. EnCodec overlaps packets at a 47,520-sample stride. Counts include the last partial packet.',
  mechanisms='First and Later show savings in bits per index. Ideal and Stored are savings in bits per file. Residual is Stored minus Ideal.',
  swaps='Changes are percentages relative to the trained branch with crossed intervals. Positive values indicate larger files after replacement.',
  installed='Model size M and library sizes are in bytes. Files and Total show aggregate percentage savings without and with one model, respectively.',
  playback='Files average all 128 works. CPU includes synthesis and gives the median on the same 12 acts with a warm, single-threaded decoder. Predictor bytes exclude the shared synthesizer.',
  coverage='Matched and Switched count files over all codecs and both routes. Timed counts reads including the repeated subset. Every archive has a separate standalone check.',
  ec6x_detail='Med. gives per-track median savings in percent. Omit one drops each act in turn. Δ subtracts the historical saving in percentage points.',
  prior='Mean bytes per file and aggregate percent saving G. Model change is in bytes. Intervals resample 128 artists with 20,000 draws. The last row contrasts the official LM with EC6P.')
BRIEF={NAME[k]:SHORT[k] for k in K}
BRIEF.update({'18 performer groups':'Groups (18)','20 recording IDs':'Tracks (20)','LM vs. EC6P':'LM / EC6P','Primary external':'Primary',
              'Reserved replication':'Replication','Additional replication':'Replication',
              'Matching PCM, two editions':'Same PCM',
              'No additional act IDs':'No extra IDs','Unflagged, nonidentical channels':'No flags or dual mono',
              'One act per group':'One per group','Named mastering credit':'Mastering credit',
              'Exploratory bridge':'Exploratory','58 FLAC, 4 WAV':'58 FLAC, 4 WAV'})
WIDE=['primary','variation','replications','cpu','ec6x','paired','paired_cost','p1_joint']
# A full-width float is first eligible on the page AFTER its declaration.
# Queue the result tables early to keep them close to the relevant paragraphs.
EARLY={'### Verification and cost':('primary','variation'),
       '### Frozen SpectroStream predictors':('pilot','mini','paired_tracks'),
       '### Primary external test':('replications','mechanisms','swaps'),
       '### Replications and the original comparison':('cpu','installed','sensitivity','prior','ec6x')}


# Reading copies use Tables 1–16 and S1–S21. The journal article includes
# S12–S14 as appendices, so its tables run I–XXI, then XXII–XXXVII in the supplement.
APPENDIX_KEYS=('pilot','mini','paired_tracks','paired_bounds','paired_times')
MAIN_COUNT=16
SUPP_COUNT=16
MAIN_END=MAIN_COUNT+len(APPENDIX_KEYS)

def roman(n):
    if not 1<=n<40:raise ValueError(('Table number',n))
    tens,units=divmod(n,10)
    return 'X'*tens+('','I','II','III','IV','V','VI','VII','VIII','IX')[units]

def check_labels(root,stem,labels,offset):
    aux=(root/(stem+'.aux')).read_text()
    actual=re.findall(r'\\newlabel\{tab:([a-z0-9_]+)\}\{\{([XIV]+)\}',aux)
    expected=[(k,roman(i+offset)) for i,k in enumerate(labels,1)]
    if actual!=expected:
        raise ValueError(('Check table numbers or float order',stem,actual,expected))


def partition(details):
    values=details.content()
    text=(TEXT/Appendix.source_file).read_text()
    if set(re.findall(r'\{\{(\w+)\}\}',text))!=set(values):
        raise ValueError('Supplement fields')
    text=re.sub(r'\{\{(\w+)\}\}',lambda m:values[m[1]],text)
    before,block=text.split('@page Source format\n\n')
    extra,after=block.split('@page Reproduction\n\n')
    # Keep cost accounting and the commands for the paired test beside its results.
    opening,portable=after.split('### Portable checks\n\n')
    title,inventory=opening.split('### EnCodec predictor inventory\n\n')
    checks,mp3,other=portable.split('\n\n',2)
    if not mp3.startswith('**make mp3-audit**'):
        raise ValueError('Paired verification block')
    extra+='### Predictor inventory and verification\n\n'+inventory+mp3+'\n\n'
    after=title+'### Portable checks\n\n'+checks+'\n\n'+other
    keys=re.findall(r'^@table (\w+)$',extra,re.M)
    if (keys!=list(APPENDIX_KEYS) or list(details.tables)[SUPP_COUNT:]!=keys or
            re.findall(r'^## (S\d+)\.',extra,re.M)!=['S12','S13','S14']):
        raise ValueError('Journal appendix order')
    rest=(before+after).replace('Section S14 gives','Appendix C of the main paper gives')
    rest=rest.replace('S15. Reproducing','S12. Reproducing').replace('check in S15','check in S12')
    # Resolve ranges without changing codec names or section numbers.
    def pair(m):
        return 'Tables '+roman(MAIN_END+int(m[1]))+m[2]+roman(MAIN_END+int(m[3]))
    rest=re.sub(r'\bTables S(\d+)(–| and )S(\d+)\b',pair,rest)
    return extra,rest

def main_refs(source,keys):
    """Use internal TeX links in the article, Roman numbers for the companion PDF."""
    names={**{str(i):k for i,k in enumerate(keys,1)},
           **{'S'+str(i):k for i,k in enumerate(APPENDIX_KEYS,SUPP_COUNT+1)}}
    def target(m):
        token=m[1]
        if token.startswith('S') and 1<=int(token[1:])<=SUPP_COUNT:
            return 'Supplementary Table~'+roman(MAIN_END+int(token[1:]))
        return r'Table~\ref{tab:'+names[token]+'}'
    return re.sub(r'\bTable (S?\d+)\b',target,source)

class Journal(Paper):
    wide=(*WIDE,'paired_tracks')
    dims=r'\fontsize{8.35}{10.1}\selectfont'
    colsep='2.6'
    stretch='1.10'
    def table(self,key):
        t=(self.appendix_tables if key in APPENDIX_KEYS else self.s.tables)[key]
        self.tables.append(key)
        wide=key in self.wide
        env='table*' if wide else 'table'
        heads=t.head if wide else H_SMALL.get(key,t.head)
        note=NOTES.get(key,t.note).replace('Table 1 of the paper','Table I of the paper')
        sep={'savings':'1.05','influence':'1.4','pilot':'1.2','mini':'1.35','paired_bounds':'1.5','ec6x_detail':'1.2','sensitivity':'1.5'}.get(key,'4.0' if wide else self.colsep)
        widths='l'*t.left+'r'*(len(heads)-t.left)
        self.tex.extend([r'\begin{'+env+'}[!'+('t' if wide else 'tb')+']',
           r'\centering\caption{'+esc(t.title)+r'}\label{tab:'+key+'}',
           self.dims+r'\setlength{\tabcolsep}{'+sep+r'pt}\renewcommand{\arraystretch}{'+self.stretch+'}',
           r'\sbox{\wftable}{\begin{tabular}{@{}'+widths+r'@{}}\toprule',
           ' & '.join(r'\textbf{'+esc(cell)+'}' for cell in heads)+r'\\\midrule'])
        for j,row in enumerate(t.cells):
            if j in t.breaks:self.tex.append(r'\midrule')
            if key=='ec6x_detail':
                row=[q.replace(', ', ',') for q in row]
                for idx in (1,2):row[idx]=row[idx].replace(',','')
            if key=='savings':
                row=list(row)
                for idx in (2,3):row[idx]=row[idx].replace(',','')
                for idx in (5,6,7):row[idx]=row[idx].replace(', ', ',')
            self.tex.append(' & '.join(esc(x if wide else BRIEF.get(x,x)) for x in row)+r'\\')
        self.tex.extend([r'\bottomrule\end{tabular}}',r'\typeout{WF '+key+r' width \the\wd\wftable / \the\linewidth}',
            r'\begin{adjustbox}{max width=\linewidth}\usebox{\wftable}\end{adjustbox}\par',
            r'\smallskip\parbox{'+(r'.93' if wide else '')+r'\linewidth}{\footnotesize '+esc(note)+'}',
            r'\end{'+env+'}'])
    def figure(self,key):
        img=FIGURES[key](self.s)
        self.figures+=1
        env='figure*' if key!='routing' else 'figure'
        self.tex.extend([r'\begin{'+env+'}[!t]',r'\centering'])
        if key=='routing':
            # Draw each panel once so that text extraction preserves the diagram order.
            for branch in ('Past','Current'):
                self.tex.extend([route(self.s,branch).graph,r'\par'])
        else:self.tex.append(img.graph)
        note=main_refs(esc(img.note),self.s.tables)
        self.tex.extend([r'\caption{'+esc(img.title)+'. '+note+r'}\label{fig:'+key+'}',
                         r'\end{'+env+'}'])
    def references(self):
        assert set(self.cited)==set(self.refs)
        self.tex.append(r'\IEEEtriggeratref{6}\begin{thebibliography}{99}')
        for i,key in enumerate(self.cited,1):
            record=self.refs[key]
            who,title,venue,url=ref_parts(record)
            title=title.removesuffix('.')
            label='\\href{'+url.replace('#',r'\#')+'}{'+esc(title)+'}'
            doi=r' \href{https://doi.org/'+record['doi']+'}{doi '+record['doi']+'}.' if 'doi' in record else ''
            self.tex.append(r'\bibitem{'+key+r'}\hypertarget{ref'+str(i)+'}{}'+esc(who)+' '+
                    label+r'. \emph{'+esc(venue)+'}'+doi)
        self.tex.append(r'\end{thebibliography}')
    def generate(self,extra,appendix_tables):
        self.appendix_tables=appendix_tables
        if len(self.s.tables)!=MAIN_COUNT:
            raise ValueError('Main table count')
        values=self.s.content()
        article=re.sub(r'\{\{(\w+)\}\}',lambda m:values[m[1]],(TEXT/'paper.in.md').read_text())
        article=article.replace('### Acknowledgments','@appendices\n\n'+extra+'### Acknowledgments')
        self.tex=[(TEXT/'journal.tex').read_text()]
        if self.s.proof:self.tex.append(r'\renewcommand{\wfstatus}{Layout proof with results withheld}')
        abstract=False
        for block in re.split(r'\n[ \t]*\n',article.strip()):
            b=block.strip()
            if b.startswith('@page '):continue
            # Keep the level plot near its discussion, and Table XIII and Figure 4 together.
            if b=='### Replications and the original comparison':self.figure('depth')
            if b=='@figure depth':continue
            for key in EARLY.get(b,()):self.table(key)
            if b=='@byline':
                self.tex.append(r'\author{\wfstatus}\maketitle')
            elif b.startswith('# '):self.tex.append(r'\title{'+esc(b[2:])+'}')
            elif b=='## Abstract':abstract=True
            elif b=='## References':continue
            elif b=='@appendices':self.tex.append(r'\appendices')
            elif b.startswith('## '):
                title=re.sub(r'^S?\d+\. ','',b[3:])
                self.tex.append(r'\section{'+esc(title)+'}')
            elif b.startswith('### '):
                cmd=r'\section*' if b.endswith('Acknowledgments') else r'\subsection'
                if b=='### Conclusion':cmd=r'\section'
                self.tex.append(cmd+'{'+esc(b[4:])+'}')
            elif b.startswith('$$'):
                math=b[2:-2].strip()
                if math.startswith(r'\mathcal{T}'):
                    math=math.replace('=',r'&=',1).replace(r'=\sum_{j=2}',r'\\&=\sum_{j=2}')
                    math=r'\begin{aligned}'+math+r'\end{aligned}'
                self.tex.append(r'\begin{equation}'+math+r'\end{equation}')
            elif b.startswith('@table '):
                if b[7:] not in self.tables:self.table(b[7:])
            elif b.startswith('@figure '):self.figure(b[8:])
            elif b=='@references':self.references()
            else:
                tex,_=self.inline(b)
                tex=main_refs(tex,self.s.tables)
                if abstract:
                    self.tex.extend([r'\begin{abstract}'+tex+r'\end{abstract}',
                   r'\begin{IEEEkeywords}Arithmetic coding, audio compression, entropy modeling, residual vector quantization.\end{IEEEkeywords}'])
                    abstract=False
                else:self.tex.append(tex+r'\par')
        if self.tables!=[*self.s.tables,*APPENDIX_KEYS] or self.figures!=Paper.expected_figures:
            raise ValueError(('Figure or table sequence',self.tables,self.figures))
        self.tex.append(r'\end{document}')
        return '', '\n'.join(self.tex)+'\n'

class JournalDetails(Journal):
    """Methods and observations remaining after moving the MP3 sections to the article."""
    wide=('levels','times','repeats')
    dims=r'\fontsize{8.2}{9.2}\selectfont'
    colsep='1.8'
    stretch='1.06'
    def generate(self,text,equations):
        template=(TEXT/'journal.tex').read_text()
        template=template.replace('pdftitle={'+Paper.subject,'pdftitle={'+Appendix.subject)
        self.tex=[template,r'\setcounter{table}{'+str(MAIN_END)+'}',
                  r'\setcounter{equation}{'+str(equations)+'}',
                  r'\setlength{\floatsep}{8pt plus 1pt minus 1pt}',
                  r'\setlength{\textfloatsep}{10pt plus 1pt minus 1pt}',
                  r'\setlength{\dbltextfloatsep}{11pt plus 1pt minus 1pt}']
        if self.s.proof:self.tex.append(r'\renewcommand{\wfstatus}{Layout proof with results withheld}')
        for block in re.split(r'\n[ \t]*\n',text.strip()):
            b=block.strip()
            if b.startswith('@page ') or b.startswith('# '):continue
            if b=='@byline':
                self.tex.append(r'\twocolumn[{\centering\Large '+esc(Paper.subject)+
                    r'\par\vspace{5pt}\normalsize Supplementary material \enspace $\cdot$ \enspace \wfstatus\par\vspace{6pt}}]')
            elif b.startswith('## '):
                self.tex.append(r'\section*{'+esc(b[3:])+'}')
            elif b.startswith('### '):
                self.tex.append(r'\subsection*{'+esc(b[4:])+'}')
            elif b.startswith('$$'):
                self.tex.append(r'\begin{equation}'+b[2:-2].strip()+r'\end{equation}')
            elif b.startswith('@table '):
                key=b[7:]
                if key not in self.tables:self.table(key)
                if key=='seeds2':self.table('levels')
            elif b.startswith('@'):raise ValueError(b)
            else:self.tex.append(self.inline(b)[0]+r'\par')
        if self.tables!=list(self.s.tables)[:SUPP_COUNT]:raise ValueError('Supplementary table sequence')
        self.tex.append(r'\end{document}')
        return '', '\n'.join(self.tex)+'\n'

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--proof',action='store_true')
    parser.add_argument('--dest',type=Path,default=F/'tmp/pdfs')
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--check',action='store_true')
    a=parser.parse_args()
    if a.proof and (a.record or a.check):raise ValueError('Layout proof')
    details=Details(proof=a.proof)
    extra,rest=partition(details)
    main_layout=Journal(Study(proof=a.proof))
    article=main_layout.generate(extra,details.tables)
    supp_layout=JournalDetails(details)
    companion=supp_layout.generate(rest,article[1].count(r'\begin{equation}'))
    for stem,content,limits,layout,offset in [
            ('two-column',article,range(4,14),main_layout,0),
            ('two-column-supplement',companion,range(4,7),supp_layout,MAIN_END)]:
        root=a.dest/('journal-proof' if a.proof else 'journal')
        if re.search(r'Tables? S\d+|\{\{\w+\}\}',content[1]):
            raise ValueError('Stale table reference or field')
        pdf=build(root,content,not a.proof,pages_expected=limits,stem=stem)
        check_labels(root,stem,layout.tables,offset)
        dest=F/'output/pdf'/(stem+'.pdf')
        if a.record:
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(pdf,dest)
        if a.check:
            print(stem,'binary identity on this TeX install:',dest.read_bytes()==pdf.read_bytes())
if __name__=='__main__':main()
