"""Derive the P2 report and the Markdown summary from the same event tables."""
GROUPS={'all':'All 20','wav4':'Primary WAV','matched16':'FLAC with matching WAV'}
TITLES={'original':'Original','mp3':'After MP3'}
PILOT={'all':'pueblo20','wav4':'originales4','matched16':'pares16','one':'grupos18'}


def bounds(pair,digits=3):
    return f'[{pair[0]:+.{digits}f}, {pair[1]:+.{digits}f}]'


def short(d):
    from mp3_groups import breakdown
    loss=breakdown(d['ss'])['loss']
    cpu={q['version']:q['saving_pct'] for q in d['timing']
         if (q['subset'],q['clock'],q['passes'])==('all','cpu','average')}
    x=d['estimates']['subsets']['all']
    s=d['ss']['summary']
    band=d['estimates']['intervals']['group']['shift_pp']
    a,b=[s['WF1/pueblo20/'+v]['saving_pct'] for v in ('wav','mp3')]
    return '\n'.join([
        '## Same music before and after MP3',
        '',
        '**Exploratory, 20 of the 62 Pueblo Nuevo recordings.** The excerpts are reused. '
        'They do not add to the 238 validation tracks. The WF1 predictors were fitted on Jamendo MP3 at 320 kb/s. '
        'We passed the same WAV audio once through MP3 at that rate, then rebuilt the codec streams.',
        '',
        '| Complete-file saving | Original | After MP3 | Change |',
        '|---|---:|---:|---:|',
        f"| DuoRVQ vs released EnCodec LM | {x['original_pct']:+.2f}% | {x['mp3_pct']:+.2f}% | {x['shift_pp']:+.3f} pp |",
        f'| SpectroStream, Current vs Past | {a:+.2f}% | {b:+.2f}% | {b-a:+.2f} pp |',
        '',
        f"DuoRVQ produced smaller files on **{x['original_wins']}/20 originals and {x['mp3_wins']}/20 MP3 versions**. "
        f"Its advantage grew on {x['up']} tracks and fell on {x['down']}. The paired 95% interval for its change "
        f"was **{bounds(band)} pp** across 18 performer groups. Mean CPU time through synthesis was "
        f"**{cpu['original']:.2f}% lower** on originals and **{cpu['mp3']:.2f}% lower** after MP3 "
        f"than with the released LM, averaging two passes. The installed files were unchanged.",
        '',
        f"In **SpectroStream**, all {loss['n']} tracks on which Current initially lost to Past changed sign. "
        f"Their pooled saving went from **{loss['original_pct']:+.2f}% to {loss['mp3_pct']:+.2f}%**. "
        "This [subgroup](08_formatos/resultados/by_initial_sign.csv) was defined after seeing the results. "
        "Each row in the table has its own reference.",
        '',
        'MP3 changes the signal. Exact reconstruction holds within each input condition. '
        'The delivered versions of Pueblo Nuevo and blocSonic were lossless. We did not transcode blocSonic.',
        '',
        '![One line per excerpt before and after MP3. The left panel compares DuoRVQ with Meta. '
        'The right panel shows Current and Past in SpectroStream.](publicacion/output/figures/source.svg)',
        '',
        'Each line follows one recording. Copper marks a loss on the original. Both vertical axes show percent saved.',
        '',
        '[Results and timings](pareto/mp3/REPORT.md) · [Plan](pareto/mp3/protocol.md) · '
        '[Per track](pareto/mp3/paired.csv) · [SpectroStream pilot](08_formatos/README.md)'
    ])


def markdown(d):
    e=d['estimates']
    full=e['subsets']['all']
    bands=e['intervals']
    influence=e['omit_group_pp'].values()
    models=d['models']
    ss=d['ss']
    pilots=ss['summary']
    from mp3_groups import breakdown
    groups=breakdown(ss)
    def pilot(panel,v):
        return pilots[f'WF1/{PILOT[panel]}/{v}']
    def rate(x):
        return f"{x['saving_pct']:+.2f}%"
    def order(x,v):
        w,t=x[v+'_wins'],x[v+'_ties']
        return f"{w} / {t} / {x['n']-w-t}"
    def row(r):
        return '| '+' | '.join(map(str,r))+' |'
    interval=bands['group']['shift_pp']
    y,z=map(lambda v:pilot('all',v),('wav','mp3'))
    omitted=f'{min(influence):+.3f} to {max(influence):+.3f}'
    m=100*(1-models['ec6x_bytes']/models['lm_bytes'])
    lines=[
        '# Does the source format change DuoRVQ’s advantage over the EnCodec LM?',
        '',
        'P2 · Exploratory paired follow-up to [P1](../results/REPORT.md) and the '
        '[SpectroStream pilot](../../08_formatos/README.md).',
        '',
        f"**DuoRVQ saved {full['original_pct']:.2f}% on the original excerpts and "
        f"{full['mp3_pct']:.2f}% after one 320 kb/s MP3 round trip.** The change was "
        f"**{full['shift_pp']:+.3f} percentage points** (paired performer-group 95% interval "
        f"{bounds(interval)} pp). Its relative advantage increased on {full['up']}, stayed equal on "
        f"{full['same']} and decreased on {full['down']} recordings. Median track change "
        f"{full['median_pp']:+.3f} pp.",
        '',
        f"DuoRVQ produced smaller files on {full['original_wins']}/20 originals and {full['mp3_wins']}/20 conversions. "
        f"The MP3 step added {full['mp3_lm']-full['original_lm']:,} B to the LM total and "
        f"{full['mp3_ec6x']-full['original_ec6x']:,} B to DuoRVQ. The paired interval includes zero. "
        'The data do not support a larger advantage after MP3. No equivalence margin was specified.',
        '',
        f"The earlier SpectroStream pilot on these excerpts compared Current with Past. Its change was "
        f"**{z['saving_pct']-y['saving_pct']:+.2f} pp**. The denominators, codec representations and "
        'model contrasts differ. These numbers cannot be pooled or subtracted to isolate a mechanism.',
        '',
        '## Files and paired changes',
        '',
        'The panel comprises 20 three-minute stereo recordings from the 62 already measured in Pueblo Nuevo. '
        'Four primary editions were WAV. Sixteen were FLAC with a label WAV yielding exactly the same samples. '
        'Every MP3 was made from the WAV. Original bytes and file digests match [Table 13](../../publicacion/paper.md). '
        'No recording was added to the validation totals.',
        '',
        '| Panel | Input | Tracks | LM bytes | DuoRVQ bytes | Saved | Smaller / tied / larger |',
        '|---|---|---:|---:|---:|---:|---:|']
    for subset,label in GROUPS.items():
        x=e['subsets'][subset]
        for v,title in TITLES.items():
            lines.append(row([label,title,x['n'],f"{x[v+'_lm']:,}",f"{x[v+'_ec6x']:,}",
                              f"{x[v+'_pct']:+.2f}%",order(x,v)]))
    lines += [
        '',
        'Each saving is 100 × (1 − total DuoRVQ bytes / total LM bytes). The change subtracts the original '
        'saving from the MP3 saving. A positive value means a larger relative advantage after MP3. '
        'Each system’s own reduction uses its own original total as the denominator. '
        'All sizes include headers. The intermediate MP3 is excluded.',
        '',
        '| Panel | Change in saving | Up / tied / down | LM own reduction | DuoRVQ own reduction |',
        '|---|---:|---:|---:|---:|']
    for subset,label in GROUPS.items():
        x=e['subsets'][subset]
        lines.append(row([label,f"{x['shift_pp']:+.3f} pp",f"{x['up']} / {x['same']} / {x['down']}",
                          f"{x['lm_shrink_pct']:+.2f}%",f"{x['ec6x_shrink_pct']:+.2f}%"]))
    lines += [
        '',
        '### Uncertainty in pooled savings',
        '',
        '| Resampling unit | Original (%), 95% | After MP3 (%), 95% | Difference (pp), 95% |',
        '|---|---:|---:|---:|']
    for key,label in [('group','18 performer groups'),('id','20 recording IDs')]:
        lines.append(row([label]+[bounds(bands[key][q],3 if q=='shift_pp' else 2) for q in ('original_pct','mp3_pct','shift_pp')]))
    lines += [
        '',
        f"All four byte counts move together in each of {e['bootstrap']['draws']:,} draws. "
        f"Seed {e['bootstrap']['seed']}, percentile intervals with linear interpolation. "
        f"The change ranged from {omitted} pp when omitting one performer group at a time. "
        'The intervals describe variation within this selected panel. They exclude training, model selection '
        'and the choice of recordings or bitrate. The earlier pilot and original sizes were known. '
        'The [plan](protocol.md) was fixed locally before measuring the EnCodec MP3 versions.',
        '',
        '## One line per recording',
        '',
        'The first two savings columns compare DuoRVQ with the official EnCodec LM. '
        'The other pair compares Current with Past in SpectroStream, pooling eight paired seeds per recording. '
        'All savings are percentages. Both changes are in percentage points.',
        '',
        '| ID | Primary | Duo original | Duo MP3 | Change | SS original | SS MP3 | Change |',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for t in d['tracks']:
        other=ss['records'][t['id']]
        lines.append(row([t['id'],t['primary'].upper()]+[
            f'{val:+.3f}' for val in (t['original_pct'],t['mp3_pct'],t['shift_pp'],
                                      other['wav_pct'],other['mp3_pct'],other['shift_pp'])]))
    lines += [
        '',
        '## EnCodec playback and installed files',
        '',
        f"One thread on {d['cpu']}, two serial passes, reversed decoder and source order within recording. "
        'Times are seconds per 180 s with models resident and inputs in memory. The timed path includes '
        'waveform synthesis. Loading, reads from disk, validation and MP3 preparation are outside the timer. '
        'Mean times across both passes give equal weight to each track. CPU measures process time. '
        'Elapsed time uses a monotonic clock. These are descriptive measurements on one implementation and device.',
        '',
        '| Input | Clock | Pass | LM (s) | DuoRVQ (s) | Saved | Faster / 20 |',
        '|---|---|---|---:|---:|---:|---:|']
    for q in d['timing']:
        if q['subset']=='all':
            lines.append(row([TITLES[q['version']],{'cpu':'CPU','wall':'Elapsed'}[q['clock']],q['passes'],
                              f"{q['lm_mean_s']:.3f}",f"{q['ec6x_mean_s']:.3f}",rate(q),q['faster']]))
    lines += [
        '',
        f"The installed predictors are identical across source conditions. The released LM is "
        f"{models['lm_bytes']:,} B and DuoRVQ is {models['ec6x_bytes']:,} B ({m:.2f}% smaller). "
        f"DuoRVQ has more parameters and uses quantized weights. Counting the transformer and only four "
        f"active levels gives {models['lm_four_fp32_bytes']:,} B for the LM’s FP32 tensors, below DuoRVQ. "
        'The common EnCodec checkpoint is excluded. The native and Python/PyTorch implementations differ. '
        'This comparison cannot locate a global Pareto frontier.',
        '',
        '### Integrity and signal changes',
        '',
        'Both inputs reproduce the exact PCM digests from the pilot. We checked zero sample lag in three '
        'regions per recording, matched resampling and gain, length and absence of clipping. '
        'Both systems restored the fixed EnCodec indices and scales under each input. '
        f"All {e['timed_outputs']} timed waveform digests also matched the corresponding reference. "
        f"Across inputs, {full['changed']:,} of {full['indices']:,} EnCodec index positions changed "
        f"({100*full['changed']/full['indices']:.2f}%). The corresponding SpectroStream fraction was "
        f"{100*ss['index_changes']/ss['index_count']:.2f}%. A change in the index sequence says nothing "
        'about audibility. These tests do not recommend lossy preprocessing or establish equal source quality.',
        '',
        '## Context for the SpectroStream reversal',
        '',
        'The [input audit](../../08_formatos/resultados/delivered.csv) covers 923 source files. '
        'The 525 fitting, 32 development, 128 original Jamendo and 127 reserved Jamendo inputs arrived as '
        '320 kb/s MP3. Pueblo Nuevo supplied 58 FLAC and four WAV files. blocSonic supplied 49 FLAC files. '
        'Earlier processing is unknown. No paired MP3 trial was run on blocSonic.',
        '',
        '| SpectroStream, Current vs Past | Original | After MP3 | Change |',
        '|---|---:|---:|---:|']
    for key,title in {**GROUPS,'one':'One per linked group'}.items():
        a,b=pilot(key,'wav'),pilot(key,'mp3')
        lines.append(row([title,rate(a),rate(b),f"{b['saving_pct']-a['saving_pct']:+.2f} pp"]))
    small={k:pilots[k+'/prueba8/wav'] for k in ('wav','flac','mp3')}
    diff=100*(1-small['wav']['now_mean']/small['mp3']['now_mean'])
    lines += [
        '',
        f"With the WF1 predictors frozen, the relative saving improved on {ss['improved']}/20 tracks, "
        f"including {ss['flips']} reversals from negative to positive. "
        f"It improved in {ss['better_cells']}/160 paired track–seed cells. Repeated seeds do not increase "
        f"the number of recordings. WAV and FLAC controls yielded identical input samples. "
        'Repacking an unchanged signal differs from applying a lossy MP3 encoder.',
        '',
        '### The recordings where Current originally lost',
        '',
        'The following [breakdown](../../08_formatos/resultados/by_initial_sign.csv) was defined after '
        'observing the original outcomes. It groups recordings by the sign of the original eight-seed contrast. '
        'It is descriptive and cannot serve as an independent test.',
        '',
        '| Original result | Tracks | Original saving | After MP3 | Change |',
        '|---|---:|---:|---:|---:|']
    for key,g in groups.items():
        label={'loss':'Current larger','win':'Current smaller'}[key]
        lines.append(row([label,g['n'],f"{g['original_pct']:+.2f}%",f"{g['mp3_pct']:+.2f}%",f"{g['shift_pp']:+.2f} pp"]))
    lines += [
        '',
        '### A smaller experiment varied the fitting source',
        '',
        'The same eight held-out lossless recordings were evaluated after training on 10 other recordings '
        'with two development examples, two paired seeds and 420 updates per fit. WAV and FLAC use the same '
        'PCM. Separate fits on them check run-to-run variation.',
        '',
        '| Training input | Past mean (B) | Current mean (B) | Current saving |',
        '|---|---:|---:|---:|']
    for label,q in small.items():
        lines.append(row([label.upper(),f"{q['lag_mean']:,.2f}",f"{q['now_mean']:,.2f}",rate(q)]))
    lines += [
        '',
        f"Switching the small fit from MP3 to WAV reduced Current’s mean size by {diff:.2f}% on lossless "
        'inputs. Past still used fewer bytes in the aggregate. The training budget and repertoire differ '
        'from WF1. This does not establish why the original catalogues differed.',
        '',
        '## Verification',
        '',
        'Run `make mp3-audit` for offline checks and `make mp3-stats` to reproduce the paired resampling '
        'and its independent cross-check. See the [replay instructions](../../REPRODUCE.md), '
        '[sealed plan](plan.json), [event records](files.csv), [both comparisons](paired.csv), [track estimates](tracks.csv), '
        '[raw timing](clocks.csv), [timing summary](timing.csv), [estimates](estimates.json), '
        '[environment](environment.json) and [timer identity](clock.json). No audio or weights are included.',
        '']
    return '\n'.join(lines)


def local_links(body,reference,destination):
    """Link a local replay to the published protocols and its own timing and file tables."""
    import os
    import re
    from urllib.parse import quote
    def adjust(m):
        rel=m.group(1)
        if rel.startswith('../') or rel in ('protocol.md','plan.json','paired.csv'):
            target=os.path.relpath((reference/rel).resolve(),destination.resolve())
            return ']('+quote(target)+')'
        return m.group()
    return re.sub(r'\]\(([^()\s]+)\)',adjust,body)
