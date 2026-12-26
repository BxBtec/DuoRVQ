"""Derive the P2 report and the README summary from the same event tables."""
GROUPS={'all':'All 20','wav4':'Primary WAV','matched16':'FLAC with matching WAV'}
TITLES={'original':'Original','mp3':'After MP3'}


def bounds(pair,digits=3):
    return f'[{pair[0]:+.{digits}f}, {pair[1]:+.{digits}f}]'


def short(d):
    x=d['estimates']['subsets']['all']
    band=d['estimates']['intervals']['group']['shift_pp']
    return (f"**After an MP3 pass.** On 20 Pueblo Nuevo recordings already in the study, one 320 kb/s MP3 round trip "
            f"moved the saving from {x['original_pct']:.2f}% to {x['mp3_pct']:.2f}%, a change of {x['shift_pp']:+.3f} "
            f"points with a 95% interval of {bounds(band)}. DuoRVQ was smaller on all 20 in both versions. "
            "[Details](pareto/mp3/REPORT.md).")


def markdown(d):
    e=d['estimates']
    full=e['subsets']['all']
    bands=e['intervals']
    influence=e['omit_group_pp'].values()
    models=d['models']
    def rate(x):
        return f"{x['saving_pct']:+.2f}%"
    def order(x,v):
        w,t=x[v+'_wins'],x[v+'_ties']
        return f"{w} / {t} / {x['n']-w-t}"
    def row(r):
        return '| '+' | '.join(map(str,r))+' |'
    interval=bands['group']['shift_pp']
    omitted=f'{min(influence):+.3f} to {max(influence):+.3f}'
    m=100*(1-models['ec6x_bytes']/models['lm_bytes'])
    lines=[
        '# Does the source format change DuoRVQ’s advantage over the EnCodec LM?',
        '',
        'P2 · Exploratory paired follow-up to [P1](../results/REPORT.md). The inputs reuse the '
        '[plan](../../08_formatos/plan.md) of an earlier pilot, reported in '
        '[within-frame-context](https://github.com/BxBtec/within-frame-context).',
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
        '## Files and paired changes',
        '',
        'The panel comprises 20 three-minute stereo recordings from the 62 already measured in Pueblo Nuevo. '
        'Four primary editions were WAV. Sixteen were FLAC with a label WAV yielding exactly the same samples. '
        'Every MP3 was made from the WAV. Original bytes and file digests match the [main study](../../publicacion/resultados/ec6x/pairs.csv). '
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
        'and the choice of recordings or bitrate. The original sizes were known. '
        'The [plan](protocol.md) was fixed locally before measuring the EnCodec MP3 versions.',
        '',
        '## One line per recording',
        '',
        'Savings of DuoRVQ over the official EnCodec LM are percentages. The change is in percentage points.',
        '',
        '| ID | Primary | Original | After MP3 | Change |',
        '|---|---|---:|---:|---:|']
    for t in d['tracks']:
        lines.append(row([t['id'],t['primary'].upper()]+[
            f'{val:+.3f}' for val in (t['original_pct'],t['mp3_pct'],t['shift_pp'])]))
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
        f"({100*full['changed']/full['indices']:.2f}%). A change in the index sequence says nothing "
        'about audibility. These tests do not recommend lossy preprocessing or establish equal source quality.',
        '',
        '## Verification',
        '',
        'Run `make mp3-audit` for offline checks and `make mp3-stats` to reproduce the paired resampling '
        'and its independent cross-check. See the [replay instructions](../../REPRODUCE.md), '
        '[sealed plan](plan.json), [event records](files.csv), [paired sizes](paired.csv), [track estimates](tracks.csv), '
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
