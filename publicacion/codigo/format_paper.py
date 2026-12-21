"""Format intervention. Keep the matched pilot, system comparison and P1 totals separate."""
from functools import lru_cache
from paper_data import DATA, PANEL, Table, EMPTY, read, fmt
from statistics import median
from math import isclose

PANELS=(('all','pueblo20','All 20'),('wav4','originales4','4 WAV'),
        ('matched16','pares16','16 pairs'))
VERSIONS=(('original','Original'),('mp3','MP3'))
KEYS=('format_abstract','format_near','format_result','system_result','system_change',
      'system_read','training_short','format_conclusion','duo_abstract','p1_joint','p1_means','model_comparison')
EXTRA=('format_audit','pilot_detail','fitting_detail','pilot_changes','group_detail',
       'cpu_context','system_install')


def signed(x,digits=2):
    return fmt(x,digits,True)


def band(x,digits=2):
    return '['+', '.join(signed(t,digits) for t in x)+']'


def close(x,y):
    if not isclose(float(x),float(y),abs_tol=1.e-8,rel_tol=1.e-10):
        raise ValueError(('Inconsistent source-format summary',x,y))


@lru_cache(maxsize=1)
def data():
    d=read(DATA/'formats/paired.json')
    e=d['estimates']
    if (len(d['tracks'])!=20 or len({q['id'] for q in d['tracks']})!=20 or
            e['timed_outputs']!=160 or e['subsets']['all']['groups']!=18 or
            d['ss']['total_files']!=1360 or d['ss']['better_cells']!=160 or
            len(d['timing'])!=12 or sum(d['formats'].values())!=923):
        raise ValueError('Source-format evidence changed')
    for key,panel,_ in PANELS:
        q=e['subsets'][key]
        for v,_ in VERSIONS:
            close(q[v+'_pct'],100*(1-q[v+'_ec6x']/q[v+'_lm']))
            s=pilot(d,panel,'wav' if v=='original' else 'mp3')
            close(s['saving_pct'],100*(1-s['now_bytes']/s['lag_bytes']))
            close(q['n'],s['tracks'])
        close(q['shift_pp'],q['mp3_pct']-q['original_pct'])
    close(median(r['shift_pp'] for r in d['tracks']),e['subsets']['all']['median_pp'])
    for r in d['tracks']:
        close(r['mp3_pct']-r['original_pct'],r['shift_pp'])
        close(r['ss_mp3_pct']-r['ss_wav_pct'],r['ss_shift_pp'])
    return d


def pilot(d,panel,version,fit='WF1'):
    return d['ss']['summary']['/'.join((fit,panel,version))]


def timing(d,v,metric='cpu',which='average'):
    q,=[r for r in d['timing'] if (r['version'],r['clock'],r['passes'])==(v,metric,which)]
    close(q['saving_pct'],100*(1-q['ec6x_mean_s']/q['lm_mean_s']))
    return q


def table(proof):
    paired=[]
    costs=[]
    panels=[]
    if not proof:
        d=data()
        for method in ('DuoRVQ / LM','Current / Past'):
            for k,panel,name in PANELS:
                if method.startswith('Duo'):
                    q=d['estimates']['subsets'][k]
                    a,b=q['original_pct'],q['mp3_pct']
                    u,w=q['original_wins'],q['mp3_wins']
                else:
                    r,s=pilot(d,panel,'wav'),pilot(d,panel,'mp3')
                    a,b=r['saving_pct'],s['saving_pct']
                    u,w=r['wins'],s['wins']
                paired.append([method,name,signed(a),signed(b),signed(b-a,3 if method.startswith('Duo') else 2),f'{u} to {w}'])
        for k in ('historical','replica','external','transfer'):
            r=d['p1_panels'][k]
            cpu=r['cpu']
            def adjusted(key):
                z=r[key]
                if k=='historical':
                    return '–'
                return '['+fmt(z['lo_adjusted'])+', '+fmt(z['hi_adjusted'])+']'
            panels.append([PANEL[k],fmt(cpu['n'],0),fmt(r['bytes']['gain']),adjusted('bytes'),
                           fmt(cpu['gain']),adjusted('cpu'),fmt(r['wall']['gain'])])
        p=d['p1']
        n=int(p['cpu']['n'])
        costs.append(['P1 validation',str(n),fmt(p['bytes']['lm_sum'],0),fmt(p['bytes']['ec6x_sum'],0),
                      fmt(float(p['cpu']['lm_sum'])/n),fmt(float(p['cpu']['ec6x_sum'])/n),
                      fmt(p['cpu']['gain'])])
        q=d['estimates']['subsets']['all']
        for v,label in VERSIONS:
            t=timing(d,v)
            costs.append(['P2 '+(label if v=='mp3' else label.lower()),str(q['n']),fmt(q[v+'_lm'],0),fmt(q[v+'_ec6x'],0),
                          fmt(t['lm_mean_s']),fmt(t['ec6x_mean_s']),fmt(t['saving_pct'])])
    return dict(
      paired=Table('Savings on the same excerpts before and after MP3',
        ['Comparison','Subset','Original (%)','MP3 (%)','Change (pp)','Wins'],
        paired or [[EMPTY]*6 for _ in range(6)],
        'DuoRVQ uses EnCodec. Current and Past use SpectroStream with eight paired seeds. The reference follows the slash. Wins count recordings with smaller files before and after conversion. The four primary WAVs and 16 matched editions partition the same 20 tracks.',
        left=2,breaks=(3,),size=9.2),
      paired_cost=Table('DuoRVQ and the released EnCodec LM through waveform synthesis',
        ['Input','n','LM (B)','DuoRVQ (B)','LM (s)','DuoRVQ (s)','CPU saved (%)'],
        costs or [[EMPTY]*7 for _ in range(3)],
        'Bytes are totals. Seconds are mean process CPU time per three-minute excerpt on one thread. P1 uses the first pass. P2 averages two passes on 20 of those recordings.',
        breaks=(1,),size=9.1),
      p1_joint=Table('Reductions against the released EnCodec LM by collection',
        ['Collection','n','File (%)','Adjusted (%)','CPU (%)','Adjusted (%)','Elapsed (%)'],
        panels or [[EMPTY]*7 for _ in range(4)],
        'First-pass P1 estimates. Each interval follows its point estimate. The six adjusted intervals cover two costs in three validation samples. Original Jamendo and elapsed time are descriptive.',
        breaks=(1,),size=9.0))


def extra_tables(proof):
    fixed=[]
    mini=[]
    tracks=[]
    bands=[]
    times=[]
    if not proof:
        d=data()
        for key,panel,name in (*PANELS,('one','grupos18','18 groups')):
            for v,label in (('wav','Original'),('mp3','MP3')):
                q=pilot(d,panel,v)
                fixed.append([name,label,fmt(q['lag_mean']),fmt(q['now_mean']),signed(q['saving_pct']),
                              signed(q['seed_min'])+' to '+signed(q['seed_max']),str(q['wins'])])
        for train in ('mp3','wav','flac'):
            for v,label in (('wav','Original'),('mp3','MP3')):
                q=pilot(d,'prueba8',v,train)
                mini.append([train.upper(),label,fmt(q['lag_mean']),fmt(q['now_mean']),
                             signed(q['saving_pct']),signed(q['seed_min']),signed(q['seed_max'])])
        for t in d['tracks']:
            tracks.append([t['id'],t['primary'].upper()]+[signed(t[x],3 if x=='shift_pp' else 2) for x in (
                'original_pct','mp3_pct','shift_pp','ss_wav_pct','ss_mp3_pct','ss_shift_pp')])
        for k,label in [('group','18 performer groups'),('id','20 recording IDs')]:
            bands.append([label]+[band(d['estimates']['intervals'][k][x],3 if x=='shift_pp' else 2)
                                  for x in ('original_pct','mp3_pct','shift_pp')])
        for v,label in VERSIONS:
            for timer,clock in [('cpu','CPU'),('wall','Elapsed')]:
                for mode,tag in [('first','1'),('second','2'),('average','Both')]:
                    t=timing(d,v,timer,mode)
                    times.append([label,clock,tag,fmt(t['lm_mean_s'],3),fmt(t['ec6x_mean_s'],3),
                                  fmt(t['saving_pct']),str(t['faster'])])
    return dict(
      pilot=Table('Frozen SpectroStream predictors on matched inputs',
        ['Subset','Input','Past (B)','Current (B)','Saved (%)','Seed range (%)','Wins'],
        fixed or [[EMPTY]*7 for _ in range(8)],
        'Means pool eight seeds. Wins count tracks favoring Current. The last pair keeps one recording per performer group.',
        left=2,breaks=(2,4,6),size=9.1),
      mini=Table('Changing the training source on a smaller SpectroStream split',
        ['Train','Test','Past (B)','Current (B)','Saved (%)','Low (%)','High (%)'],
        mini or [[EMPTY]*7 for _ in range(6)],
        'Mean bytes across eight held-out tracks and two seeds. Low and High give the individual seed estimates.',
        left=2,breaks=(2,4),size=9.1),
      paired_tracks=Table('Changes by recording in the two comparisons',
        ['ID','Primary','Duo orig.','Duo MP3','Δ Duo','SS orig.','SS MP3','Δ SS'],
        tracks or [[EMPTY]*8 for _ in range(20)],
        'Duo gives percent saved by DuoRVQ over the official EnCodec LM. SS gives percent saved by Current over Past in SpectroStream, pooling the eight seeds. Each Δ subtracts the original saving from the MP3 saving in percentage points. Primary is the label edition used in the original study.',
        left=2,breaks=(5,10,15),size=9.15),
      paired_bounds=Table('Paired 95% intervals for the DuoRVQ advantage over the LM',
        ['Resampling unit','Original (%)','After MP3 (%)','Change (pp)'],
        bands or [[EMPTY]*4 for _ in range(2)],
        'Each draw retains both input versions and both systems together. The change is recomputed in each draw. The recording analysis ignores known performer links.',
        size=9.4),
      paired_times=Table('Two counterbalanced passes on each source condition',
        ['Input','Clock','Pass','LM (s)','DuoRVQ (s)','Saved (%)','Faster'],
        times or [[EMPTY]*7 for _ in range(12)],
        'Mean seconds per 180 s. Savings use sums of unrounded times. Faster counts tracks with less time for DuoRVQ. Both uses the two-pass mean per track.',
        left=2,breaks=(3,6,9),size=9.2))


def text(proof,extra=False):
    names=EXTRA if extra else KEYS
    if proof:
        return {k:'〈Awaiting locked measurements.〉' for k in names}
    d=data()
    e=d['estimates']
    q=e['subsets']['all']
    ss=d['ss']
    a,b=pilot(d,'pueblo20','wav'),pilot(d,'pueblo20','mp3')
    x,y=pilot(d,'originales4','wav'),pilot(d,'originales4','mp3')
    m,w=[pilot(d,'prueba8','wav',s) for s in ('mp3','wav')]
    diff=100*(1-w['now_mean']/m['now_mean'])
    move=signed(a['saving_pct'])+'% to '+signed(b['saving_pct'])+'%'
    duo=fmt(q['original_pct'])+'% to '+fmt(q['mp3_pct'])+'%'
    shift=signed(q['shift_pp'],3)
    interval=band(e['intervals']['group']['shift_pp'],3)
    models=d['models']
    loss,win=[d['by_initial_sign'][k] for k in ('loss','win')]
    def signs(g):
        return signed(g['original_pct'])+'% to '+signed(g['mp3_pct'])+'%'
    if (q['original_wins']!=q['n'] or q['mp3_wins']!=q['n'] or
            not e['intervals']['group']['shift_pp'][0]<0<e['intervals']['group']['shift_pp'][1] or
            not q['lm_shrink_pct']<0 or not q['ec6x_shrink_pct']<0 or
            ss['flips']!=14 or not m['saving_pct']<w['saving_pct']<0 or not a['saving_pct']<0<b['saving_pct']):
        raise ValueError('Review the paired interpretation against these observations')
    if extra:
        z=d['formats']
        influence=e['omit_group_pp'].values()
        return dict(
          format_audit=(f"FFprobe and SHA-256 checks covered {sum(z.values()):,} delivered files. The {z['train_mp3']} fitting, "
            f"{z['dev_mp3']} development, {z['test_mp3']} original test and {z['replica_mp3']} reserved Jamendo recordings were "
            f"320 kb/s MP3. Pueblo Nuevo supplied {z['external_wav']} WAV and {z['external_flac']} FLAC files. All "
            f"{z['transfer_flac']} blocSonic files were FLAC. We cannot infer processing before release."),
          pilot_detail=(f"Savings grew in all {ss['better_cells']} recording–seed pairs, with 20 distinct recordings. "
            f"For the four primary WAVs, the gain moved from {signed(x['saving_pct'])}% to {signed(y['saving_pct'])}% "
            f"({signed(y['saving_pct']-x['saving_pct'])} points). "
            f"Grouping by the observed original sign gave {signs(loss)} on {loss['n']} losses and {signs(win)} on {win['n']} wins. "
            "This split is post hoc."),
          fitting_detail=(f"With lossless test inputs, training on WAV reduced mean Current bytes by {fmt(diff)}% compared with training on MP3. "
            f"The saving against Past changed from {signed(m['saving_pct'])}% to {signed(w['saving_pct'])}%. "
            "Both estimates still favor Past. This smaller fit cannot resolve how full-scale retraining would behave."),
          pilot_changes=(f"The MP3 step changed {q['changed']:,} of {q['indices']:,} EnCodec index positions "
            f"({fmt(100*q['changed']/q['indices'])}%) and {ss['index_changes']:,} of {ss['index_count']:,} SpectroStream positions "
            f"({fmt(100*ss['index_changes']/ss['index_count'])}%). Index changes do not quantify perceived quality."),
          group_detail=(f"Omitting each group in turn gave changes of {signed(min(influence),3)} to {signed(max(influence),3)} points. "
            f"The median individual change was {signed(q['median_pp'],3)} points, with "
            f"{q['up']} increases, {q['same']} ties and {q['down']} decreases."),
          cpu_context=(f"We used one thread on {d['cpu']}. All {e['timed_outputs']} timed outputs matched the reference float32 waveform "
            "for that version. The shared EnCodec synthesizer was resident throughout."),
          system_install=(f"The installed predictor files occupy {models['lm_bytes']:,} B for the LM and {models['ec6x_bytes']:,} B "
            f"for DuoRVQ. They contain {models['lm_parameters']:,} and {models['ec6x_parameters']:,} parameters. "
            f"Counting only active FP32 tensors gives {models['lm_four_fp32_bytes']:,} B for a hypothetical four-level LM. "
            "That smaller file was not benchmarked."))
    p1=d['p1']
    decision=d['p1_decision']
    if not decision['supported'] or int(p1['cpu']['joint_wins'])!=int(p1['cpu']['n']):
        raise ValueError('Review the P1 interpretation')
    count=int(p1['cpu']['n'])
    wall=p1['wall']
    both=lambda arm:models[arm+'_bytes']+models['shared_bytes']
    return dict(
      p1_joint=(f"All six lower limits exceeded zero. DuoRVQ took fewer bytes and less CPU time on every one of "
                f"the {count} validation tracks. The smaller installed predictor satisfied the third condition. "
                f"All {decision['verified_outputs']} timed outputs matched the fixed waveform in P1."),
      p1_means=(f"Mean elapsed time fell from {fmt(float(wall['lm_sum'])/count)} to "
                f"{fmt(float(wall['ec6x_sum'])/count)} s per validation track. In P2, DuoRVQ used "
                f"{fmt(timing(d,'original')['saving_pct'])}% less CPU time on the originals and "
                f"{fmt(timing(d,'mp3')['saving_pct'])}% less after MP3 (Table S21)."),
      model_comparison=(f"Including the shared EnCodec checkpoint changes the installed totals to "
                f"{fmt(both('lm'),0)} and {fmt(both('ec6x'),0)} bytes, a reduction of "
                f"{fmt(100*(1-both('ec6x')/both('lm')))}%. The LM transformer and four active levels use "
                f"{fmt(models['lm_four_fp32_bytes'],0)} bytes of FP32 tensors, less than DuoRVQ. "
                "We did not install or time a trimmed LM."),
      format_abstract=(f"After a 320 kb/s MP3 round trip on 20 Pueblo Nuevo recordings, "
                       f"SpectroStream savings moved from {move} at fixed weights."),
      duo_abstract=(f"On the same 20 paired excerpts, its saving changed from {duo} after MP3 "
                    f"({shift} percentage points, paired 95% interval {interval})."),
      format_near=(f"One MP3 pass changed SpectroStream savings from {move} on 20 Pueblo Nuevo tracks (Table 14). "
                   f"Among the {loss['n']} that initially cost more, savings moved from {signs(loss)} (post hoc)."),
      format_result=(f"With fixed SpectroStream predictors, the advantage of Current increased by "
                     f"{fmt(b['saving_pct']-a['saving_pct'])} percentage points. It grew on all {ss['improved']} recordings "
                     f"and changed from a loss to a saving on {ss['flips']}."),
      system_result=(f"DuoRVQ beat the LM on every track in both conditions. Savings moved from {duo}, a change of {shift} points "
                     f"(paired 95% interval {interval} across 18 performer groups). "
                     f"It gained ground on {q['up']} recordings and lost ground on {q['down']}."),
      system_change=(f"Both totals grew slightly after MP3, by {fmt(-q['lm_shrink_pct'])}% for the LM and "
                     f"{fmt(-q['ec6x_shrink_pct'])}% for DuoRVQ."),
      system_read=(f"P1 measured a {fmt(d['p1']['cpu']['gain'])}% CPU reduction across the "
                   f"{d['p1']['cpu']['n']} validation tracks. The quantized bundle occupied "
                   f"{fmt(100*(1-models['ec6x_bytes']/models['lm_bytes']))}% fewer bytes than the released 16-level LM."),
      training_short=(f"In smaller fits, moving from MP3 to WAV training reduced Current bytes by {fmt(diff)}% on eight "
                      f"lossless test recordings. Past still used fewer bytes (Table S18)."),
      format_conclusion=(f"On 20 Pueblo Nuevo tracks the MP3 step reversed SpectroStream’s result ({move}). "
                         f"DuoRVQ’s advantage over Meta’s LM changed little ({duo})."))
