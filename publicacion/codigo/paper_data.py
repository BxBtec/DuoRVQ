"""Paper tables. The layout-only proof never substitutes invented outcomes."""
from pathlib import Path
import csv, json, math, statistics
from dataclasses import dataclass

F=Path(__file__).resolve().parents[1]
DATA=F/'resultados'
TEXT=F/'manuscrito'
P=F/'protocolo'
K=('ec','ss','mn')
NAME=dict(ec='EnCodec',ss='SpectroStream',mn='MOSS Nano')
SHORT=dict(ec='EC',ss='SS',mn='MN')
PANELS=('external','replica','transfer','historical')
PANEL=dict(external='Pueblo Nuevo',replica='Jamendo reserved',transfer='blocSonic',historical='Jamendo original')
CODES=dict(external='PN',replica='JR',transfer='BS',historical='JO')
EMPTY='∅'
def read(path):
    return json.loads(path.read_text())
def csvs(path):
    with path.open(newline='') as f:return list(csv.DictReader(f))
def unique(rows,keys):
    out={tuple(r[k] for k in keys):r for r in rows}
    if len(out)!=len(rows):raise ValueError(f'Duplicate keys {keys}')
    return out
def fmt(value,decimals=2,signed=False,comma=True):
    if value in (None,EMPTY):return EMPTY
    x=float(value)
    if not math.isfinite(x):raise ValueError(x)
    if abs(x)<.5*10**(-decimals):x=0.
    return format(x,('+' if signed else '')+(',' if comma else '')+'.'+str(decimals)+'f').replace('-','−')
def field(r,key,d=2,sign=False):
    return fmt(r[key] if r else None,d,sign)
def bounds(r,base='cross95',d=2,keys=('lo','hi')):
    if not r:return EMPTY
    return '['+', '.join(field(r,base+'_'+q,d) for q in keys)+']'
def span(r,key,d=2):
    return bounds(r,key,d,('min','max'))
def trio(values):
    a,b,c=values
    return a+', '+b+' and '+c
def hour(x):
    return fmt(x/3600,2)
@dataclass
class Table:
    title:str
    head:list
    cells:list
    note:str
    left:int=1
    breaks:tuple=()
    size:float=9.45

SUBSETS=[
    ('external','verified two-edition PCM','Matching PCM, two editions'),
    ('external','no other credited IDs','No additional act IDs'),
    ('external','high band above -65 dB','High-band screen'),
    ('external','one act per linked performer group','One act per group'),
    ('replica','remove acoustic flags and dual mono','Unflagged, nonidentical channels'),
    ('transfer','mastering credit','Named mastering credit'),
    ('transfer','high band above -65 dB','High-band screen'),
    ('transfer','one act per linked performer group','One act per group'),
    ('transfer','hip-hop tag','Tagged hip-hop'),
    ('transfer','without hip-hop tag','Other tags'),
    ('historical','remove known alias and dual mono','Two prior concerns removed')]

class Study:
    def __init__(self,table_root=None,proof=False):
        self.proof=proof
        self.out=table_root or DATA/'tables'
        self.rosters={p:csvs(DATA/'cohorts'/(p+'.csv')) for p in PANELS}
        self.n={p:len(v) for p,v in self.rosters.items()}
        self.rec={k:read(P/'ajuste'/(p+'.json')) for k,p in zip(K,('ec128','ss128','mn96'))}
        self.env=read(DATA/'environment.json')
        self.past=csvs(DATA/'previo/contrasts.csv')
        self.oldtime=csvs(DATA/'previo/playback.csv')
        self.maps={}
        if not proof:
            self.decision=read(self.out/'decision.json')
            if self.decision['scope']!='external only':raise ValueError('Wrong confirmatory population')
            for name,extra in [('main',()),('depth',('level',)),('cpu',('condition',)),
                     ('seeds',('seed',)),('artists',('id',)),('sensitivity',('restriction',)),
                     ('swaps',('trained',)),('cpu_seeds',('seed',))]:
                self.maps[name]=unique(csvs(self.out/(name+'.csv')),('cohort','codec',*extra))
            self.fits=csvs(DATA/'training.csv')
            self.hist=csvs(DATA/'history.csv')
            self.controls=csvs(DATA/'conformance.csv')
            self.other=csvs(DATA/'independent.csv')
            self.graph=csvs(DATA/'graph.csv')
            self.n_files=sum(len(csvs(DATA/'primary'/p/'files.csv')) for p in PANELS)
            self.n_cpu=sum(len(csvs(DATA/'primary'/p/'timing.csv')) for p in PANELS[:-1])
            if self.n_files!=48*(sum(self.n.values())+self.n['external']) or self.n_cpu!=48*(
                    sum(self.n[x] for x in PANELS[:-1])+72):raise ValueError('Coverage')
            for p in PANELS:
                for k in K:
                    r=self.main(k,p)
                    assert int(r['artists'])==self.n[p] and int(r['seeds'])==8
                    assert int(r['params'])==self.rec[k]['params']
        self.tables=self.table_map()
    def at(self,name,*args):
        if self.proof:return {}
        return self.maps[name][args]
    def main(self,k,p='external'):
        return self.at('main',p,k)
    def cpu(self,k,p='external',repeat=False):
        return self.at('cpu',p,k,'median of three' if repeat else 'all, first pass')
    def depth(self,k,level,p='external'):
        return self.at('depth',p,k,str(level))
    def table_map(self):
        out={}
        def add(label,*args,**kwargs):
            t=Table(*args,**kwargs)
            if any(len(row)!=len(t.head) for row in t.cells):raise ValueError(label)
            out[label]=t
        cells=[]
        for k in K:
            cfg=self.rec[k]
            r=self.main(k)
            cells.append([NAME[k],str(cfg['width']),str(cfg['attention']),str(cfg['depth']),
                  f"{cfg['batch']} × {cfg['seq']}",fmt(cfg['steps'],0),fmt(cfg['params'],0),
                  field(r,'model_bytes',0)])
        add('models','Model size and training budget per arm and seed',
            ['Codec','Width','Attn.','Depth','Batch × length','Updates','Parameters','Bytes'],cells,
            'Attn. counts temporal attention blocks. Depth counts residual blocks per level. Bytes cover one installed predictor, including its header and scales. Each row applies to both routes.',size=9.15)
        add('samples','Four distinct evaluations with one recording per credited act',
            ['Sample','Role','Distribution','Acts','Hours'],
            [[PANEL[p],purpose,source,str(self.n[p]),hour(self.n[p]*180)]
            for p,purpose,source in zip(PANELS,('Primary external','Reserved replication',
             'Additional replication','Exploratory bridge'),('58 FLAC, 4 WAV','MP3, 320 kb/s','49 FLAC','MP3, 320 kb/s'))],
            'The new tests use disjoint artist keys. No cohort contributes any weight to another cohort’s estimate.',left=3)
        cells=[]
        for k,label,body in zip(K,('ECDC v0','SS10','MS10'),('150 nominal','25','12.5')):
            q=csvs(DATA/'cohorts'/('historical-'+k+'.csv'))[0]
            cells.append([NAME[k],label,body,q['levels'],fmt(q['rows'],0),
                          fmt(int(q['rows'])*int(q['levels']),0),fmt(q['fixed_bytes'],0)])
        add('containers','Reference containers for a three-minute excerpt',
            ['Codec','Format','Frames/s','Levels','Rows','Indices','Bytes'],cells,
            'EnCodec uses overlapping one-second packets at a 47,520-sample stride. Its row count includes repeated coverage and the last partial packet. Bytes here precede entropy recoding.',left=2)
        cells=[]
        for k in K:
            r=self.main(k)
            cells.append([NAME[k],field(r,'lag_mean',1),field(r,'now_mean',1),field(r,'difference',1),
                          field(r,'saving_pct'),bounds(r,'artist95'),bounds(r),bounds(r,'adjusted')])
        add('primary','Pueblo Nuevo, complete archive bytes and paired savings',
            ['Codec','Past','Current','Saved','G (%)','Artist 95%','Crossed 95%','Adjusted'],cells,
            'Past and Current are means per excerpt. Saved is Past minus Current. All intervals are in percent. Adjusted intervals cross artists and seeds at 98⅓% for each of the three primary tests.',size=9.12)
        cells=[]
        for k in K:
            r=self.main(k)
            cells.append([NAME[k],self.counts(r),field(r,'positive_seeds',0),field(r,'seed_sd',3),
                       span(r,'seed'),span(r,'loo_artist'),span(r,'loo_seed')])
        add('variation','Consistency across the primary artists and training seeds',
            ['Codec','W / T / L','Seeds +','Seed SD','Seed range','Omit artist','Omit seed'],cells,
            'W, T and L count smaller, tied and larger files by artist after summing over seeds. Seeds + counts positive contrasts out of eight. SD is in percentage points. Ranges are percentages.',size=9.3)
        cells=[]
        for p in PANELS[1:]:
            for k in K:
                r=self.main(k,p)
                cells.append([PANEL[p] if k=='ec' else '',SHORT[k],field(r,'lag_mean',0),
                     field(r,'now_mean',0),field(r,'saving_pct'),bounds(r),field(r,'seed_sd',3),self.counts(r)])
        add('replications','Complete bytes and paired savings in the three secondary samples',
            ['Sample','Codec','Past','Current','G (%)','Crossed 95%','Seed SD','W / T / L'],cells,
            'EC, SS and MN denote EnCodec, SpectroStream and MOSS Nano. Bytes are means. Artist-only intervals, all eight estimates and leave-one-out ranges are in the supplement.',left=2,breaks=(3,6),size=9.25)
        cells=[]
        for k in K:
            r=self.main(k)
            cells.append([NAME[k],field(r,'first_delta_bits_index',4,True),
              field(r,'later_delta_bits_index',4,True),field(r,'ideal_gain_bits_file',2),
              field(r,'physical_gain_bits_file',2),field(r,'coding_residual_bits_file',3,True)])
        add('mechanisms','Pueblo Nuevo, ideal and realized savings',
            ['Codec','First level','Later levels','Ideal bits/file','Stored bits/file','Residual'],cells,
            'First and later levels report bits saved per index. Later levels share one denominator. The residual is stored minus ideal savings in bits per file.')
        cells=[]
        for k in K:
            p,c=[self.at('swaps','external',k,a) for a in ('lag','now')]
            cells.append([NAME[k],field(p,'penalty_pct',2,True),bounds(p,'penalty95'),
                                 field(c,'penalty_pct',2,True),bounds(c,'penalty95')])
        add('swaps','Replacing a branch input at fixed weights',
            ['Codec','P to C (%)','Crossed 95%','C to P (%)','Crossed 95%'],cells,
            'The denominator is the archive total with the trained route. Here a positive change means the replacement costs more bytes. These are diagnostic comparisons only.')
        cells=[]
        for p in PANELS[:-1]:
            for k in K:
                r=self.cpu(k,p)
                cells.append([PANEL[p] if k=='ec' else '',SHORT[k],field(r,'lag_cpu_s',3),
                      field(r,'now_cpu_s',3),field(r,'cpu_ratio',4),bounds(r,'ratio_cross95',4),
                      field(r,'wall_ratio',4),field(self.cpu(k,p,True),'cpu_ratio',4)])
        add('cpu','Reading a three-minute file from memory, one thread',
            ['Sample','Codec','Past (s)','Current (s)','Ratio','Crossed 95%','Wall','Repeat'],cells,
            'Seconds are median process CPU times. Ratio and Repeat refer to aggregate CPU time. Wall is the ratio of total elapsed times. All ratios divide Current by Past.',left=2,breaks=(3,6),size=9.28)
        cells=[]
        for k in K:
            r=self.main(k)
            cells.append([NAME[k],field(r,'model_bytes',0),field(r,'lag_plus_install',0),
                     field(r,'now_plus_install',0),field(r,'saving_pct'),field(r,'installed_saving_pct')])
        add('installed','One predictor plus all 62 primary recordings',
            ['Codec','Predictor (B)','Past + model','Current + model','Files (%)','Installed (%)'],cells,
            'Library sizes in bytes average eight installations, one for each seed. Files excludes the predictor. Installed includes it once for the complete primary library.')
        cells=[]
        previous=''
        for p,name,label in SUBSETS:
            recs=[self.at('sensitivity',p,k,name) for k in K]
            if not self.proof and len({r['artists'] for r in recs})!=1:raise ValueError('Mismatched sensitivity')
            cells.append([PANEL[p] if p!=previous else '',label,field(recs[0],'artists',0),
                *[field(r,'saving_pct') for r in recs]])
            previous=p
        add('sensitivity','Prespecified subsets and source checks, paired saving in percent',
             ['Sample','Restriction','Acts','EC','SS','MN'],cells,
             'One linked-act sensitivity for Pueblo Nuevo was specified in the release notes. The blocSonic strata use release-level metadata. Each estimate includes all eight seed pairs for the specified acts.',
             left=2,breaks=(4,5,10),size=9.35)
        cells=[]
        for r in self.past:
            system=r['comparison']=='whole system'
            cells.append(['LM vs. EC6P' if system else NAME[r['codec']],field(r,'control_mean',0),
                field(r,'treatment_mean',0),field(r,'saving_pct'),bounds(r,'artist95'),
                field(r,'extra_bytes',0,True)])
        add('prior','Earlier observations on 128 Jamendo artists',
             ['Contrast','Base (B)','Other (B)','G (%)','Artist 95%','Model change (B)'],cells,
             'Mean file sizes and total file savings. The model column gives the change in installed bytes. The last row compares whole systems. The earlier intervals resample artists only, with 20,000 draws.',
             breaks=(3,),size=9.35)
        import ec6x_paper
        out['ec6x']=ec6x_paper.table(self.proof)
        import format_paper
        out.update(format_paper.table(self.proof))
        return out

    def counts(self,r):
        return ' / '.join(r[x] for x in ('wins','ties','losses')) if r else EMPTY

    def content(self):
        import ec6x_paper
        import format_paper
        values={'chip':self.env['chip'],**ec6x_paper.text(self.proof),**format_paper.text(self.proof)}
        required=['archives','primary_abstract','primary_decision','replication_abstract','cpu_abstract','primary_result','primary_variability',
           'replication_result','depth_result','swap_result','cpu_detail','tradeoff','subset_result',
           'discussion','verification','conclusion']
        if self.proof:
            for x in required:
                values[x]='〈Awaiting locked measurements.〉'
            return values
        a=[self.main(k) for k in K]
        values['archives']=fmt(self.n_files,0)
        def change(r,unit='percent'):
            value=float(r['saving_pct' if unit=='percent' else 'difference'])
            return (fmt(abs(value),2 if unit=='percent' else 1)+('%' if unit=='percent' else ' bytes')+
                    (' smaller' if value>0 else ' larger' if value<0 else ' (no change)'))
        values['primary_abstract']=(f"For {self.n['external']} Pueblo Nuevo recordings delivered as FLAC or WAV, files using the current "
              "frame were "+trio([change(r)+' for '+NAME[k] for r,k in zip(a,K)])+".")
        if self.decision['above_one_point_all_three']:
            values['primary_decision']='All three adjusted interval lower limits exceeded the prespecified one-percentage-point threshold.'
        elif self.decision['directional_all_three']:
            values['primary_decision']='The adjusted lower limits exceeded zero for all three representations. The stronger one-point criterion failed.'
        elif self.main('ss')['status']=='reversal' and all(
                float(self.main(k)['adjusted_lo'])>1 for k in ('ec','mn')):
            values['primary_decision']=("All three adjusted 98⅓% intervals excluded zero. "
                "The reversal for SpectroStream contradicted the prediction of savings for all three codecs.")
        else:
            values['primary_decision']='The three representations did not jointly satisfy the prespecified directional criterion.'
        values['verification']=(f"All {self.n_files:,} separate archive reads reproduced the reference containers. "
            f"The independent decoder agreed on {sum(int(q['symbols']) for q in self.other):,} full distributions on development excerpts.")
        values['primary_result']=(f"Across {self.n['external']*8:,} paired observations per codec, "
            "three-minute files using Current were on average "+
            trio([change(r,'bytes')+' for '+NAME[k] for r,k in zip(a,K)])+".")
        jr,bs=[self.main('ss',p) for p in ('replica','transfer')]
        values['replication_abstract']=(f"SpectroStream files were {change(jr)} on {jr['artists']} reserved "
                     f"Jamendo MP3s and {change(bs)} on {bs['artists']} blocSonic FLACs.")
        writing=read(TEXT/'interpretation.json')
        if set(required)-values.keys()!=writing.keys():raise ValueError('Interpretation keys')
        values.update(self.interpret(writing))
        return values

    def interpret(self,writing):
        """Bind quantitative statements in the review text to exported estimates."""
        ec,ss,mn=[self.main(k) for k in K]
        ss_pcm,ss_band=[self.at('sensitivity','external','ss',name)
                        for name in ('verified two-edition PCM','high band above -65 dB')]
        def magnitude(row,key,d=2):
            return fmt(abs(float(row[key])),d)
        data=dict(pn=ss['artists'],ss_larger=ss['losses'],
                  size_low=magnitude(ss,'adjusted_hi'),size_high=magnitude(ss,'adjusted_lo'),
                  first=field(ss,'first_delta_bits_index',3),
                  switched=field(self.at('swaps','external','ss','now'),'penalty_pct'),
                  pcm=ss_pcm['artists'],pcm_cost=magnitude(ss_pcm,'saving_pct'),
                  band=ss_band['artists'],band_cost=magnitude(ss_band,'saving_pct'))
        for p in ('external','replica','transfer'):
            data['later_'+p]=magnitude(self.main('ss',p),'later_delta_bits_index',3)
        for k,r in zip(K,(ec,ss,mn)):
            data['installed_'+k]=magnitude(r,'installed_saving_pct')
        timings=[self.cpu(k,p) for p in PANELS[:-1] for k in K]
        ratios=[float(row['cpu_ratio']) for row in timings]
        data.update(read_count=fmt(self.n_cpu,0),ratio_low=fmt(min(ratios),4),
                    ratio_high=fmt(max(ratios),4))
        # Only the interpretation prose is bound to these observations. Rerun analyses
        # export their own tables and decisions independently of the writing layer.
        return {key:paragraph.format_map(data) for key,paragraph in writing.items()}
