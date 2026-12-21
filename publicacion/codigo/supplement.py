"""Detailed numerical and methodological supplement. Shares the main paper's layout."""
from paper_data import (Study,F,TEXT,DATA,P,K,PANELS,CODES,PANEL,NAME,SHORT,Table,
                        csvs,read,fmt,field,hour,EMPTY,span,bounds)
from manuscript import Paper,build
from pathlib import Path
import argparse, hashlib, statistics, shutil

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

class Appendix(Paper):
    subject='Supplementary material for '+Paper.subject
    prefix='S'
    source_file='supplement.in.md'
    expected_pages=15
    expected_figures=0
    byline=Paper.subject

class Details(Study):
    def table_map(self):
        tables={}
        def add(label,*args,**opts):
            t=Table(*args,**opts)
            if not all(len(t.head)==len(r) for r in t.cells):raise ValueError(label)
            tables[label]=t
        short=[]
        for label,file in [('Fitting lock','training-lock.json'),('Primary plans','plan.sha256'),
               ('Primary releases','releases.sha256'),('Additional plans','transfer-plan.sha256'),
               ('Additional releases','transfer-releases.sha256'),('Evaluation','evaluation.json')]:
            short.append([label,file,EMPTY if self.proof and file=='evaluation.json' else digest(P/file)[:20]])
        add('seals','Local identity of the plans and inventory',
              ['Record','File in publicacion/protocolo','SHA-256 prefix'],short,
              'Twenty hexadecimal characters are shown for identification. SHA256SUMS in the review package lists the full file digests.',left=3)
        items=[]
        for p in ['external','transfer']:
            r={q['id']:q for q in csvs(DATA/p/'sources.csv')}
            actual=[r[f['id']] for f in self.rosters[p]]
            pairs=[m for m in csvs(DATA/p/'matches.csv') if float(m['overlap'])>=20]
            highest=max(float(q['spectral']) for q in pairs)
            def n(label,v):return sum(x[label]==v for x in actual)
            items.append([PANEL[p],str(len(actual)),str(n('format','FLAC')),str(n('subtype','PCM_24')),
                  str(n('rate','44100')),str(n('rate','48000')),str(n('rate','96000')),fmt(highest,4)])
        add('audio','Primary format and sampling rate before excerpt conversion',
            ['Label','Acts','FLAC','24 bit','44.1 kHz','48 kHz','96 kHz','Max. r'],items,
            'Other selected files are PCM WAV or 16-bit audio in their respective columns. Max. r is the largest refined spectral correlation over qualifying overlaps. The labels received 930 and 735 queries, respectively.')
        recipe=[]
        def line(label,f):
            recipe.append([label]+[str(f(self.rec[k])) for k in K])
        line('Training frames available',lambda q:fmt(q['frames'],0))
        line('Crop length and context',lambda q:q['seq'])
        line('Temporal layer lags',lambda q:', '.join(map(str,q['lags'])))
        line('Attention heads per layer',lambda q:q['width']//32)
        line('Input / residual dropout',lambda q:f"{q['dropout']} / {q['residual_drop']}")
        line('Peak learning rate',lambda q:q['lr'])
        line('Weight decay',lambda q:q['wd'])
        line('Validation batches / update interval',lambda q:f"{q['valid_batches']} / {q['interval']}")
        line('Sampled rows per fit',lambda q:fmt(q['steps']*q['seq']*q['batch'],0))
        add('training','Configuration shared by the members of a training pair',
              ['Parameter',*NAME.values()],recipe,
              'Rows can be sampled repeatedly. The trained width, parameter count, depth, batch size and updates appear in Table 1 of the paper.')
        rows=[]
        for k in K:
            if self.proof:rows.append([NAME[k]]+[EMPTY]*6);continue
            g=[q for q in self.graph if q['codec']==k]
            other=[q for q in self.other if q['codec']==k]
            probes=[q for q in self.controls if q['codec']==k]
            rows.append([NAME[k],fmt(sum(int(q['perturbations']) for q in probes),0),
                     fmt(sum(int(q['negative_tests']) for q in probes),0),
                     fmt(sum(int(q['symbols']) for q in other),0),fmt(sum(int(q['logits']) for q in g),0),
                     fmt(max(float(q['max_abs']) for q in g),7),fmt(max(float(q['mlx_gpu_cpu_max_abs']) for q in g),5)])
        add('conformance','Development checks across all eight paired seeds',
            ['Codec','Changes','Rejects','CDFs','Logits','CPU error','GPU gap'],rows,
            'Changes count perturbed inputs. Rejects count invalid reads. CDFs count whole distributions tested by two integer implementations. The final columns are maximum absolute logit differences for CPU cross-framework and MLX GPU versus CPU.',size=9.32)
        rows=[]
        for p in PANELS:
            n=self.n[p]
            counts=[n,8*n,48*n,48*n if p=='external' else 0,0 if p=='historical' else 48*(n+24)]
            rows.append([PANEL[p]]+[fmt(q,0) for q in counts])
        add('coverage','Required distinct observations and timing workload',
            ['Panel','Acts','Pairs / codec','Matched files','Switch files','Timed reads'],rows,
            'Matched and switch files count both routes over all codecs. Timed reads include the repeated subset. An archive may have a timed read in addition to its separate standalone verification.')
        rows=[]
        influence=[]
        for p in PANELS:
            for k in K:
                r=self.main(k,p)
                prefix=[CODES[p],SHORT[k]]
                rows.append(prefix+[field(r,'lag_bps',1),field(r,'now_bps',1),field(r,'saving_pct'),
                     bounds(r,'artist95'),bounds(r),bounds(r,'adjusted')])
                influence.append(prefix+[field(r,'artist_min'),field(r,'median_artist'),field(r,'artist_max'),
                    field(r,'cell_losses',0),field(r,'cell_ties',0),span(r,'loo_artist'),span(r,'loo_seed')])
        add('savings','Rates in bits per second and percentage savings by sample',
            ['Panel','Codec','Past','Current','G (%)','Artist 95%','Crossed 95%','98⅓%'],rows,
            'Rates use every stored byte. The first intervals resample acts alone. The next two cross artists with seeds. Only the three PN rows have a confirmatory interpretation.',left=2,breaks=(3,6,9))
        add('influence','Artist variation, individual reversals and leave-one-out ranges',
            ['Panel','Codec','Min.','Median','Max.','Larger','Tied','Omit artist','Omit seed'],influence,
            'Min., Median and Max. summarize artist-level savings in percent after summing seeds. Larger and Tied count paired cells in which Current grew or tied. All remaining cells saved bytes.',left=2,breaks=(3,6,9))
        for index,(one,two) in enumerate([PANELS[:2],PANELS[2:]],1):
            data=[]
            for seed in list(range(202701,202709))+['Mean','SD']:
                label={ 'Mean':'seed_mean','SD':'seed_sd'}.get(seed)
                data.append([str(seed)]+[(field(self.main(k,p),label,3) if label else
                   field(self.at('seeds',p,k,str(seed)),'saving_pct',3)) for p in (one,two) for k in K])
            add('seeds'+str(index),PANEL[one]+' and '+PANEL[two],
                ['Seed']+[CODES[p]+' · '+SHORT[k] for p in (one,two) for k in K],data,
                'Each column summarizes all eligible acts of one sample and codec for each fitted pair.',breaks=(8,))

        rows=[]
        for j in range(1,17):
            a=[self.depth(k,j) if j<=n else None for k,n in zip(K,(4,12,16))]
            row=[str(j)]
            for r in a:
                row+=['',''] if r is None else [field(r,'delta_bits_index',4,True),bounds(r,d=4)]
            rows.append(row)
        add('levels','Pueblo Nuevo change in ideal bits per index by level',
             ['Level','EC','95%','SS','95%','MN','95%'],rows,
             'Past minus Current, with pointwise crossed intervals. Blank cells have no corresponding level. All four panels have raw level records and an analysis in depth.csv.',size=9.1)
        rows=[]
        for k in K:
            for a in ('lag','now'):
                r=self.at('swaps','external',k,a)
                rows.append([SHORT[k],{'lag':'P to C','now':'C to P'}[a],field(r,'matched_bytes',1),
                    field(r,'swapped_bytes',1),field(r,'penalty_pct',2,True),bounds(r,'penalty95'),
                    field(r,'later_penalty_bits_index',4,True),field(r,'more_bytes_artists',0)])
        add('reroute','Pueblo Nuevo, use of a fixed network with the other route',
             ['Codec','Switch','Trained','Switched','Cost (%)','Crossed 95%','Later','Larger'],rows,
             'File columns are mean bytes. Later shows additional bits per index for levels after the first. Larger counts acts where replacement increased total file bytes across seeds.',left=2,breaks=(2,4),size=9.18)
        for repeat in [False,True]:
            rows=[]
            for p in PANELS[:-1]:
                for k in K:
                    r=self.cpu(k,p,repeat)
                    rows.append([CODES[p],SHORT[k],field(r,'lag_cpu_s',4),field(r,'now_cpu_s',4),
                          field(r,'cpu_ratio',4),bounds(r,'ratio_artist95',4),bounds(r,'ratio_cross95',4),
                          field(r,'ratio_seed_sd',4),field(r,'wall_ratio',4)])
            add('repeats' if repeat else 'times',
             'Medians of three trials per cell on 12 acts per sample' if repeat else 'First-pass CPU time, all eligible acts',
             ['Panel','Codec','Past','Current','Ratio','Artist 95%','Crossed 95%','SD','Wall'],rows,
             'Past and Current are medians in seconds. CPU and wall ratios use separate sums. SD describes the eight seed-specific ratios.',left=2,breaks=(3,6),size=9.22)
        p=self.past
        rows=[]
        for r in p[:3]:
            rows.append([NAME[r['codec']],field(r,'extra_parameters',0),field(r,'extra_bytes',0),
               field(r,'control_sum',0),field(r,'treatment_sum',0),field(r,'positive',0),
               field(r,'library_saving',0)])
        add('earlier','Exploratory results with unmatched capacity on historical Jamendo',
            ['Codec','Extra scalars','Extra bytes','Time-only','Prefix','Wins','Net bytes'],rows,
            'Time-only and Prefix are sums of whole file bytes. Net bytes is the reduction after counting the extra predictor cost once. Each row comprises 128 artists.')
        add('playback','Historical system results and playback through synthesis',
            ['System','All 128, mean bytes','Predictor bytes','Timed acts','Median CPU (s)'],
            [[{'LM':'Official LM','meta8':'Local integer port','EC6P':'EC6P'}[q['profile']],
              field(q,'mean_bytes',2),field(q,'predictor_bytes',0),q['artists'],field(q,'playback_median_s',2)]
              for q in self.oldtime],
            'The earlier warm, one-thread benchmark measured through waveform synthesis on the same subset of 12 acts. All systems share the base synthesizer, excluded from predictor bytes.')
        import ec6x_paper
        tables['playback'].cells.append(ec6x_paper.playback(self.proof))
        tables['ec6x_detail']=ec6x_paper.detail(self.proof)
        import format_paper
        tables.update(format_paper.extra_tables(self.proof))
        return tables
    def content(self):
        needed=['framing_note','stamp','decision_note','graph_note','training_note','rerun_note']
        e=self.env
        errors=[float(r['error_dBFS']) for r in csvs(DATA/'external/edition-diagnostics.csv') if r['category']=='different']
        q,=[q for q in csvs(DATA/'cohorts/near.csv') if q['a']=='track_1159622']
        m=e['venv']['distributions']
        p=self.past[-1]
        values=dict(runtime=(f"an {e['chip']}, {int(e['ram_bytes'])//(1<<30)} GiB RAM, {e['system'].split('-')[0]} "
                  f"{e['system'].split('-')[1]}, Python {e['python']}, MLX {m['mlx']}, PyTorch {m['torch']}, "
                  f"TensorFlow {e['tf']['distributions']['tensorflow']} and ONNX Runtime {m['onnxruntime']}"),
              replica_corr=field(q,'spectral',4),
              wave_corr=fmt(max(abs(float(q[k+'_peak'])) for k in ('left','right')),4),
              edition_error=fmt(min(errors))+' to '+fmt(max(errors)),
              prior_note=(f"The official LM used {field(p,'control_sum',0)} bytes and EC6P used "
                  f"{field(p,'treatment_sum',0)}, a saving of {field(p,'saving_pct')}% over 128 recordings."))
        import ec6x_paper
        values.update(ec6x_paper.text(self.proof,extra=True))
        import format_paper
        values.update(format_paper.text(self.proof,extra=True))
        if self.proof:
            for k in needed:values[k]='〈Awaiting locked measurements.〉'
            return values
        values['stamp']=read(P/'evaluation.json')['utc'].replace('T',' ').replace('+00:00',' UTC')
        values['decision_note']=super().content()['primary_decision']
        g=self.graph
        count=sum(int(r['logits']) for r in g)
        values['graph_note']=(f"Across {count:,} logits, the largest absolute CPU-to-CPU difference was "
            f"{fmt(max(float(r['max_abs']) for r in g),8)}. The largest GPU-to-CPU difference was "
            f"{fmt(max(float(r['mlx_gpu_cpu_max_abs']) for r in g),6)}. The largest absolute change "
            f"in mean cost was {fmt(max(abs(float(q['bits_mlx_gpu'])-float(q['bits_mlx_cpu'])) for q in g),7)} bits per index.")
        vals=[self.main(k) for k in K]
        values['framing_note']=("Mean framing costs on Pueblo Nuevo were "+
            ', '.join(field(r,'framing',2) for r in vals)+' bytes for EC, SS and MN, respectively.')
        values['training_note']=(f"The {len(self.fits)} fits cover {sum(int(r['steps']) for r in self.fits):,} updates. "
            f"We checked {len(self.hist):,} monitoring records. Logged fitting time summed to "
            f"{hour(sum(float(q['elapsed']) for q in self.fits))} hours.")
        values['rerun_note']=read(TEXT/'replication.json')['rerun_note']
        return values

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--tables',type=Path)
    p.add_argument('--proof',action='store_true')
    p.add_argument('--dest',type=Path,default=F/'tmp/pdfs')
    p.add_argument('--record',action='store_true')
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    if a.proof and (a.record or a.check):raise ValueError('A layout proof is not a research artifact')
    d=a.dest/('appendix-proof' if a.proof else 'appendix')
    content=Appendix(Details(a.tables,a.proof)).generate()
    target=F/'supplement.md'
    if a.check and target.read_text()!=content[0]:raise ValueError('Supplement differs')
    pdf=build(d,content,not a.proof,pages_expected=Appendix.expected_pages,stem='supplement')
    final=F/'output/pdf/supplement.pdf'
    if a.record:
        target.write_text(content[0])
        final.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(pdf,final)
    if a.check:
        print('Matching supplemental Markdown. PDF binary identity on this TeX install:',final.read_bytes()==pdf.read_bytes())
if __name__=='__main__':main()
