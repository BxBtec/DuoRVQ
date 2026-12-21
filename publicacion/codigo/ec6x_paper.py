"""Report the fixed EnCodec system comparison, apart from the WF1 decision."""
from paper_data import DATA,EMPTY,PANEL,CODES,Table,read,csvs,field,bounds,span,fmt
from ec6x_data import SEAL,X_SIZE,LM_SIZE
from functools import lru_cache

ORDER=('historical','replica','external','transfer')
AREA=DATA/'ec6x'

@lru_cache(maxsize=1)
def data():
    from ec6x_audit import audit
    pairs=audit()
    s={q['panel']:q for q in csvs(AREA/'summary.csv')}
    sens={q['panel']:q for q in csvs(AREA/'sensitivity.csv')}
    decision=read(AREA/'decision.json')
    if decision['seal']!=SEAL or list(s)!=list(ORDER) or list(sens)!=list(ORDER[1:]):
        raise ValueError('Missing EC6X evidence')
    for p in ORDER:
        rows=[r for r in pairs if r['panel']==p]
        a,b=(sum(int(r[k+'_bytes']) for r in rows) for k in ('lm','ec6x'))
        if (len(rows),a,b)!=(int(s[p]['n']),int(s[p]['lm_bytes']),int(s[p]['ec6x_bytes'])) or (
              abs(100*(a-b)/a-float(s[p]['saving_pct']))>1e-8):
            raise ValueError(('Inconsistent EC6X totals',p))
    validation=[r for r in pairs if r['panel'] in ORDER[1:]]
    library=decision['validation_library']
    lm,x=(sum(int(r[k+'_bytes']) for r in validation) for k in ('lm','ec6x'))
    wins=sum(int(r['lm_bytes'])>int(r['ec6x_bytes']) for r in validation)
    expected=dict(n=len(validation),hours=len(validation)*180/3600,wins=wins,lm_bytes=lm,
                  ec6x_bytes=x,saved_bytes=lm-x,lm_installed=lm+LM_SIZE,ec6x_installed=x+X_SIZE)
    if (any(library[key]!=v for key,v in expected.items()) or
        abs(100*(lm-x)/lm-library['saving_pct'])>1e-8 or
        decision['benchmark_pct']!=float(s['historical']['saving_pct'])):
        raise ValueError('Inconsistent validation library or reference estimate')
    return pairs,s,sens,decision

def rows(proof):
    return {k:{} for k in ORDER} if proof else data()[1]

def table(proof):
    cells=[]
    for p,r in rows(proof).items():
        split=' / '.join(r[q] for q in ('wins','ties','losses')) if r else EMPTY
        cells.append([PANEL[p],field(r,'n',0),field(r,'lm_mean',0),field(r,'ec6x_mean',0),
            field(r,'saving_pct'),bounds(r,'artist95'),('–' if p=='historical' else bounds(r,'adjusted')),split])
    return Table('EC6X against the official EnCodec LM at fixed reconstruction',
        ['Collection','Acts','LM (B)','EC6X (B)','Saved (%)','Artist 95%','Adjusted 98⅓%','S / T / L'],cells,
        'Mean bytes per 180 s. Savings use the sum of LM bytes as denominator. S, T and L count smaller, tied and larger EC6X files. Only the last three samples enter the validation rule.',
        breaks=(1,),size=9.05)

def detail(proof):
    cells=[]
    for p,r in rows(proof).items():
        gap='–' if p=='historical' else (
            field(r,'gap_pp',2,True)+' '+bounds(r,'gap95') if r else EMPTY)
        cells.append([CODES[p],field(r,'lm_bytes',0),field(r,'ec6x_bytes',0),field(r,'median_pct'),
                      span(r,'loo'),gap])
    return Table('Complete system totals and differences from original Jamendo',
       ['Set','LM (B)','EC6X (B)','Median (%)','Omit one (%)','Δ (pp) and 95%'],cells,
       'Median is per track. Omit one drops each act in turn. Δ subtracts the historical saving in percentage points.',
       breaks=(1,),size=9.15)

def playback(proof):
    if proof:return ['EC6X',EMPTY,fmt(X_SIZE,0),'12',EMPTY]
    _,s,_,d=data()
    return ['EC6X',field(s['historical'],'ec6x_mean'),fmt(X_SIZE,0),'12',field(d,'original_playback_median_s')]

def text(proof,extra=False):
    names=('ec6x_checks','ec6x_original') if extra else ('ec6x_abstract','ec6x_original','ec6x_status','ec6x_storage','ec6x_conclusion')
    if proof:return {k:'〈Awaiting locked measurements.〉' for k in names}
    _,s,u,d=data()
    old=s['historical']
    original=field(old,'saving_pct')+'%'
    ly=d['validation_library']
    current=ORDER[1:]
    if extra:
        q=u['replica']
        note=(f"Excluding the flagged recording left {q['n']} Jamendo artists and {field(q,'saving_pct')}% savings. "
            f"Resampling {u['external']['units']} and {u['transfer']['units']} linked performer groups gave 95% intervals of "
            f"{bounds(u['external'],'artist95')}% for Pueblo Nuevo and {bounds(u['transfer'],'artist95')}% for blocSonic.")
        return dict(ec6x_checks=note,ec6x_original=original)
    # The released interpretation is specific to these observed signs and checks.
    # If the evidence changes, require a new reading before producing the article.
    if (ly['wins']!=ly['n'] or not d['all_lower_bounds_positive'] or d['benchmark_comparison']!=
           dict(replica='overlaps',external='below',transfer='below')):
        raise ValueError('Review the EC6X interpretation against the new evidence')
    gains=[float(s[p]['saving_pct']) for p in current]
    limits=fmt(min(gains))+'% to '+fmt(max(gains))+'%'
    abstract=(f"In a separate comparison of complete systems, EC6X saved {original} against "
              f"Meta’s official EnCodec language model on the original Jamendo sample. All "
              f"{ly['n']} validation files were smaller with EC6X and yielded identical EnCodec output. "
              f"Savings totaled {field(ly,'saving_pct')}% and ranged from {limits} by collection.")
    gaps=[fmt(-float(s[p]['gap_pp'])) for p in current]
    status=(f"EC6X produced smaller files on all {ly['n']} validation tracks (Figure 4). Savings fell by {gaps[0]} percentage points on reserved "
            f"Jamendo, {gaps[1]} on Pueblo Nuevo and {gaps[2]} on blocSonic. All three adjusted intervals "
            f"excluded zero. Only the interval for reserved Jamendo included the original {field(old,'saving_pct')}% estimate.")
    storage=(f"For {field(ly,'hours',1)} hours of validation audio, the files shrank from {field(ly,'lm_bytes',0)} to "
             f"{field(ly,'ec6x_bytes',0)} bytes ({field(ly,'saving_pct')}%). The LM checkpoint occupies {fmt(LM_SIZE,0)} bytes "
             f"and the EC6X bundle {fmt(X_SIZE,0)}. Including one copy per library gives totals of "
             f"{field(ly,'lm_installed',0)} and {field(ly,'ec6x_installed',0)} bytes, respectively.")
    conclusion=(f"EC6X saved {limits} against the released EnCodec LM across the three validation samples. "
                "Its advantage combines several changes to the storage system.")
    return dict(ec6x_abstract=abstract,ec6x_original=original,ec6x_status=status,ec6x_storage=storage,ec6x_conclusion=conclusion)

def distribution(study):
    from paper_figures import Figure,node,line,rect,frame,scale,label,dot
    title='Track-level savings against Meta’s EnCodec LM'
    note='Each dot represents one track. Tracks run from smallest to largest saving within each panel. '
    if study.proof:
        return Figure(title,frame([rect(.01,.02,16.3,3.91,'mist'),node(8.1,2,'Outcomes withheld','slate')],4),note,'')
    pairs,s,_,d=data()
    note+=f"The dashed line marks the original {fmt(d['benchmark_pct'])}% aggregate saving. All panels share one vertical scale."
    curves={}
    for p in ORDER:
        rates=[100*(1-int(r['ec6x_bytes'])/int(r['lm_bytes'])) for r in pairs if r['panel']==p]
        curves[p]=sorted(rates)
    alt='Median per-track savings were '+', '.join(PANEL[p]+' '+field(s[p],'median_pct')+'%' for p in ORDER)+'.'
    lo,hi,ticks=scale([q for y in curves.values() for q in y],5)
    def y(v):return .41+2.81*(v-lo)/(hi-lo)
    parts=[]
    for tick in ticks:parts.append(node(.98,y(tick),label(tick)+r'\%','slate',8.35,'east'))
    for n,p in enumerate(ORDER):
        x=1.16+n*3.83
        w=3.57
        color='slate' if p=='historical' else 'ocean'
        points=curves[p]
        parts.extend([rect(x,.37,w,2.89,'mist',roundcorner=1.6),
             node(x+w/2,3.67,PANEL[p],color,9.8,'center',True)])
        for v in ticks:parts.append(line(x,y(v),x+w,y(v),'edge' if v==0 else 'fine',.75 if v==0 else .42))
        target=y(d['benchmark_pct'])
        parts.append(line(x,target,x+w,target,'copper',.85,',dash pattern=on 2pt off 2pt'))
        for j,v in enumerate(points):
            xx=x+.06+(w-.12)*j/(len(points)-1)
            cc=color if v>0 else 'copper'
            parts.append(dot(xx,y(v),cc,.86 if len(points)>100 else 1.07,outline='none'))
    return Figure(title,frame(parts,4),note,alt)
