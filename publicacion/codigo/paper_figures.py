"""Small vector figures from the tabulated values. All coordinates are in cm."""
from paper_data import K,NAME,EMPTY,fmt
from dataclasses import dataclass
from math import floor,ceil,log10

@dataclass
class Figure:
    title:str
    graph:str
    note:str
    alternate:str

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

def primary(study):
    from paper_data import PANELS,PANEL
    from format_paper import data
    title='Original savings and the initial SpectroStream losses'
    note=('Top, the original results with 95% intervals over acts and seeds. Positive means smaller files with '
          'Current. Only Pueblo Nuevo determines the primary decision (Table 4). Bottom, a post hoc subset '
          'of the 20-track pilot. Both percentages use the same 14 tracks. The pilot did not include blocSonic.')
    if study.proof:
        return Figure(title,frame([rect(0,.05,16.32,6.68,'mist'),node(8.16,3,'Estimates pending',color='slate')],6.8),
                      note,'Results withheld in layout proof.')
    loss=data()['by_initial_sign']['loss']
    def percent(v,plus=False):
        return fmt(v,2,plus).replace('−',r'\ensuremath{-}')+r'\%'
    def tone(v):
        return 'copper' if v<0 else 'ocean'
    alt=(f"Of the 20 Pueblo Nuevo pilot recordings, {loss['n']} cost more with Current than Past. "
         f"On those same recordings, savings moved from {fmt(loss['original_pct'],2,True)}% to "
         f"{fmt(loss['mp3_pct'],2,True)}% after MP3. All {loss['mp3_wins']} then cost less with Current.")
    values=[float(study.main(k,p)[q]) for k in K for p in PANELS for q in ('cross95_lo','cross95_hi')]
    extent=max(12,ceil(max(abs(x) for x in values)))
    tick=10 if extent==12 else extent
    formats={'external':'58 FLAC, 4 WAV','replica':'127 MP3','transfer':'49 FLAC','historical':'128 MP3'}
    y0=5.14
    parts=[node(.10,6.56,'Current versus Past · File savings','ink',10.05,'west',True),
           node(16.22,6.56,'Trained on Jamendo MP3 at 320 kb/s','slate',9.05,'east'),
           line(.05,6.248,16.29,6.248,'edge',.6),
           rect(.01,y0-.385,16.31,.77,'mist',roundcorner=1.8),
           line(.05,3.04,16.29,3.04,'fine',.58),
           node(.10,5.91,'Delivered input','slate',9.15,'west',True)]
    for row,p in enumerate(PANELS):
        y=y0-.84*row
        parts.extend([node(.10,y+.145,PANEL[p],'ink' if row!=3 else 'slate',9.05,'west',row==0),
                      node(.10,y-.176,formats[p],'slate',8.35,'west')])
    for j,k in enumerate(K):
        left=3.23+4.44*j
        mid=left+1.36
        def x(t):return mid+1.36*float(t)/extent
        parts.append(node(mid,5.91,NAME[k],'ink',9.75,'center',True))
        for h in (-tick,0,tick):
            parts.extend([line(x(h),2.25,x(h),5.55,'edge' if h==0 else 'fine',.8 if h==0 else .5),
                          node(x(h),1.97,label(h)+r'\%','slate',8.25)])
        for row,p in enumerate(PANELS):
            r=study.main(k,p)
            avg=float(r['saving_pct'])
            color=tone(avg)
            y=y0-.84*row
            l,h=x(r['cross95_lo']),x(r['cross95_hi'])
            lower,upper=sorted((mid,x(avg)))
            parts.extend([rect(lower,y-.114,upper-lower,.228,color),
                          line(l,y,h,y,'ink',.94),line(l,y-.075,l,y+.075,'ink',.84),
                          line(h,y-.075,h,y+.075,'ink',.84),
                          node(left+4.11,y,percent(avg),color,9.1,'east',True)])
    parts+=[line(.05,1.655,16.29,1.655,'edge',.6),
            node(.1,1.30,'SpectroStream · Pueblo Nuevo pilot','ink',9.55,'west',True),
            node(16.22,1.30,'Same initial losses before and after MP3 at 320 kb/s','slate',8.9,'east'),
            rect(.01,.06,16.31,.91,'mist',roundcorner=2),
            node(.22,.52,f"{loss['n']} initial losses among 20 tracks",'ink',9.35,'west',True),
            node(7.74,.52,percent(loss['original_pct'],True),'copper',10.8,'east',True),
            line(8.0,.52,8.91,.52,'slate',.78,',->'),
            node(9.17,.52,percent(loss['mp3_pct'],True),'ocean',10.8,'west',True),
            node(16.02,.52,f"{loss['mp3_wins']} of {loss['n']} became wins",'ocean',9.45,'east',True)]
    return Figure(title,frame(parts,6.80),note,alt)

def route(study,focus=None):
    if focus not in (None,'Past','Current'):raise ValueError(focus)
    parts=[] if focus else [line(8.15,.1,8.15,2.73,'fine',.6)]
    for branch,x0,c,f in [('Past',.17,'copper','peach'),('Current',8.54,'ocean','seaglass')]:
        if focus:
            if branch!=focus:continue
            x0=.17
        parts.append(node(x0,2.49,branch+' branch',c,10.5,'west',True))
        for frameid,idx,y in [('Past',r'$t-1$',1.62),('Current',r'$t$',.59)]:
            parts.append(node(x0,y,idx,'slate',10.2,'west'))
            for j in range(4):
                active=frameid==branch and j<2
                target=frameid=='Current' and j==2
                later=frameid=='Current' and j==3
                x=x0+1.13+j*1.54
                bg='ink' if target else ('white' if later else f if active else 'mist')
                stroke='ink' if target else c if active else 'fine'
                fg='white' if target else c if active else 'slate'
                parts.append(rect(x,y-.32,1.39,.64,bg,stroke,1.9))
                parts.append(node(x+.695,y,'target' if target else 'unread' if later else f'level {j+1}',
                                  fg,8.65 if not active else 8.9,bold=target or active))
        parts.append(node(x0+7.12,2.49,r'$j=3$','slate',9.5,'east'))
        x=x0+1.18
        y=1.22 if branch=='Past' else .19
        parts.extend([line(x,y,x+2.84,y,c,.9),line(x,y,x,y+.06,c,.8),line(x+2.84,y,x+2.84,y+.06,c,.8)])
    return Figure('Predicting the third index of a four-level frame',frame(parts,2.82,7.5 if focus else 16.35),
         'Colored cells enter the auxiliary projection. All four previous indices feed the temporal path in both arms. '
         'The target and unread symbols cannot affect the prediction.',
         'For level 3, P uses levels 1 and 2 of frame t − 1. C uses levels 1 and 2 of frame t. Both use the same temporal architecture.')

def depth(study):
    title='Ideal bits saved per index by level on Pueblo Nuevo'
    note=('Bars show Past minus Current for the matched models. Whiskers give pointwise 95% crossed intervals. '
          'The scale is shared across panels. Level 1 is the first symbol read in each frame.')
    alt='Complete values and intervals for every level are in [depth.csv](resultados/tables/depth.csv).'
    if study.proof:
        return Figure(title,frame([rect(0,.04,16.31,4,'mist'),node(8.17,2.04,'Level estimates pending',color='slate')],4.10),note,alt)
    counts=dict(ec=4,ss=12,mn=16)
    allrows=[study.depth(k,j) for k in K for j in range(1,counts[k]+1)]
    lo,hi,ticks=scale([float(r[n]) for r in allrows for n in ('cross95_lo','cross95_hi','delta_bits_index')],5)
    def y(t):return .57+(float(t)-lo)*2.97/(hi-lo)
    elements=[]
    for i,k in enumerate(K):
        x0=1.05+i*5.20
        w=4.80
        elements.append(node(x0,3.91,NAME[k],'ink',9.65,'west',True))
        for t in ticks:
            elements.append(line(x0,y(t),x0+w,y(t),'edge' if abs(t)<1.e-9 else 'fine',.68 if abs(t)<1.e-9 else .45))
            if i==0:elements.append(node(.86,y(t),label(t),'slate',8.15,'east'))
        for j in range(1,counts[k]+1):
            q=study.depth(k,j)
            t=float(q['delta_bits_index'])
            x=x0+w*(j-.5)/counts[k]
            bw=min(.45,.7*w/counts[k])
            elements.append(rect(x-bw/2,y(0),bw,y(t)-y(0),'ocean' if t>=0 else 'copper'))
            a,b=y(q['cross95_lo']),y(q['cross95_hi'])
            elements+=[line(x,a,x,b,'ink',.72),line(x-.045,a,x+.045,a,'ink',.72),
                       line(x-.045,b,x+.045,b,'ink',.72)]
            if k=='ec' or j in [1,counts[k]] or j%2==0:
                elements.append(node(x,.27,str(j),'slate',8.2))
    return Figure(title,frame(elements,4.1),note,alt)

def source_change(study):
    from format_paper import data
    title='DuoRVQ on all 20 tracks and SpectroStream on its initial losses'
    note=('The left panel keeps all 20 tracks. The right panel selects the 14 initial losses after observing the original results. Both panels use the same '
          'vertical scale. Some lines overlap. Table S19 lists all paired values.')
    h=5.25
    if study.proof:
        return Figure(title,frame([rect(.01,.01,16.3,5.2,'mist'),node(8.1,2.6,'Estimates pending')],h),note,'')
    tracks=data()['tracks']
    limits=[abs(t[k]) for t in tracks for k in ('original_pct','mp3_pct','ss_wav_pct','ss_mp3_pct')]
    extent=5*ceil(max(limits)/5)
    def y(v):
        return 2.55+1.92*v/extent
    parts=[]
    for i,(head,a,b) in enumerate([('DuoRVQ vs. the EnCodec LM','original_pct','mp3_pct'),
                                    ('SpectroStream · 14 initial losses','ss_wav_pct','ss_mp3_pct')]):
        x=1.26+i*8.22
        w=6.61
        parts.append(rect(x,.61,w,3.88,'mist',roundcorner=1.4))
        parts.append(node(x+w/2,4.96,head,'ink',9.7,'center',True))
        for tick in range(-20,21,10):
            parts.extend([line(x,y(tick),x+w,y(tick),'slate' if tick==0 else 'edge',
                               .74 if tick==0 else .4),
                          node(x-.12,y(tick),label(tick)+r'\%','slate',8.15,'east')])
        left,right=x+.22,x+w-.22
        parts.extend([node(left-.15,.24,'Original','slate',8.7,'west'),
                      node(right+.15,.24,'After MP3','slate',8.7,'east')])
        for t in tracks:
            if i==1 and t[a]>=0:continue
            u,v=y(t[a]),y(t[b])
            color='copper' if t[a]<0 else 'ocean'
            parts.extend([line(left,u,right,v,color,.62,',opacity=.83'),
                          dot(left,u,color,1.45,'none'),dot(right,v,color,1.45,'none')])
    changes=sum(t['ss_wav_pct']<0<t['ss_mp3_pct'] for t in tracks)
    largest=max(abs(t['shift_pp']) for t in tracks)
    alt=(f'For DuoRVQ, the largest absolute shift was {fmt(largest,3)} percentage points. '
         f'All {changes} SpectroStream losses became wins. The panels cover different subsets.')
    return Figure(title,frame(parts,h),note,alt)


from ec6x_paper import distribution
FIGURES={'main':primary,'routing':route,'depth':depth,'ec6x':distribution,'source':source_change}
