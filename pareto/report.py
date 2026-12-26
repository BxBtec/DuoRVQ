"""Narrative and tables derived from the complete P1 receipts."""
from evidence import NAMES, ORDER, gain


def bounds(v):
    return f'[{v[0]:.2f}, {v[1]:.2f}]'


def pair(m, stem, fmt=',.2f'):
    return f"{m['lm_'+stem]:{fmt}} → {m['ec6x_'+stem]:{fmt}}"


def counts(m):
    return f"{m['wins']}/{m['ties']}/{m['losses']}"


def markdown(data):
    main, extra = data['summary'], data['sensitivity']
    d, m, chip = data['decision'], data['models'], data['chip']
    panels = (*ORDER, 'validation')
    v = main['validation']
    cpu, wall, files = v['cpu'], v['wall'], v['bytes']
    n = cpu['n']
    delta = gain(m['lm_bytes'], m['ec6x_bytes'])
    desc = ('The three validation collections met the joint criterion.'
            if d['supported'] else 'The joint criterion was not met on all three validation collections.')
    lines = [
        '# DuoRVQ versus the released EnCodec language model',
        '',
        '**P1 · Playback through synthesis and installed model size**',
        '',
        f'{desc} On {n} validation tracks ({n*180/3600:.1f} hours), relative reductions were '
        f"**{files['gain']:.2f}% in complete file bytes**, **{cpu['gain']:.2f}% in process CPU time** "
        f'and **{delta:.2f}% in installed predictor bytes**. A negative reduction means a higher cost. '
        f"Both the file and CPU time were strictly smaller on {cpu['joint_wins']} of {n} tracks. "
        f"All {d['verified_outputs']} waveform hashes across first and repeated passes matched the fixed reference.",
        '',
        'The comparison is between the EC6X implementation and the official EnCodec 0.1.1 LM path for '
        f'48 kHz stereo at nominal 6 kb/s on {chip}. Both reconstruct the same EnCodec audio. '
        'The original EnCodec encoding is lossy. Pairwise dominance here cannot establish a global Pareto frontier.',
        '',
        '## One pass per recording',
        '',
        'Arrows run from the official LM to EC6X. Each track is 180 s. Reductions are 100 × (LM − EC6X) / LM '
        'using totals. The last row counts the three validation collections once and excludes original Jamendo.',
        '',
        '| Collection | Tracks | File bytes | Saved | Process CPU seconds | Saved | Smaller and faster |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for k in panels:
        f, c = main[k]['bytes'], main[k]['cpu']
        lines.append(f"| {NAMES[k]} | {f['n']} | {pair(f,'sum',',d')} | {f['gain']:.2f}% "
                     f"| {pair(c,'sum')} | {c['gain']:.2f}% | {c['joint_wins']} |")
    lines += [
        '',
        f"The mean CPU cost per three-minute validation track was {cpu['lm_sum']/n:.2f} s versus "
        f"{cpu['ec6x_sum']/n:.2f} s ({cpu['lm_sum']/cpu['ec6x_sum']:.2f}× throughput ratio). "
        f"Elapsed time averaged {wall['lm_sum']/n:.2f} s versus {wall['ec6x_sum']/n:.2f} s. "
        'Throughput is the amount of audio processed per unit of time. Neither metric measures time to first audio.',
        '',
        '| Collection | CPU median (s) | CPU throughput (×) | Elapsed total (s) | Elapsed median (s) | Elapsed throughput (×) | Elapsed saved |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for k in panels:
        c, w = main[k]['cpu'], main[k]['wall']
        lines.append(f"| {NAMES[k]} | {pair(c,'median')} | {pair(c,'speed')} | {pair(w,'sum')} "
                     f"| {pair(w,'median')} | {pair(w,'speed')} | {w['gain']:.2f}% |")
    lines += [
        '',
        '## Uncertainty and paired counts',
        '',
        'All limits below are percentage reductions. W/T/L counts individual recordings with a smaller, tied '
        'or larger EC6X cost. The joint rule uses the six adjusted file and CPU intervals across the three '
        'validation collections. Every lower limit must exceed zero, all six point savings must be positive, '
        'and the installed predictor file must be smaller. Elapsed time and original Jamendo are descriptive.',
        '',
        '| Collection | Cost | W/T/L | 95% artist interval | Adjusted interval | Linked groups | 95% group interval |',
        '|---|---|---:|---:|---:|---:|---:|']
    names = {'bytes':'Bytes', 'cpu':'CPU', 'wall':'Elapsed'}
    for k in ORDER:
        for metric, label in names.items():
            p, g = main[k][metric], extra[k]['group'][metric]
            adjust = bounds(p['adjusted']) if 'adjusted' in p else '—'
            lines.append(f"| {NAMES[k]} | {label} | {counts(p)} | {bounds(p['ci'])} | {adjust} "
                         f"| {g['units']} | {bounds(g['ci'])} |")
    lines += [
        '',
        'We drew 50,000 paired artist bootstrap samples per collection, sorting identifiers and using '
        'NumPy default_rng(20261221) with linear quantiles. Bonferroni intervals use tails 1/240 and 239/240 '
        '(99.1667% per interval for a 95% family). Linked-performer sensitivity resamples the summed costs '
        'per group. These intervals capture between-recording variation under resampling within each panel. '
        'They do not describe run-to-run or cross-device variability. The pooled library is a descriptive '
        'sum with no population interval.',
        '',
        '## Playback order and repeated measurements',
        '',
        'The first two columns split the full first pass by the decoder run first. The last two use the same '
        '12 prespecified recordings per collection. For each recording we take the median separately by system '
        'over three passes, then sum across recordings. Percentages are reductions in total time.',
        '',
        '| Collection | Clock | LM first | EC6X first | Repeated subset, first pass | Repeated subset, medians |',
        '|---|---|---:|---:|---:|---:|']
    for k in panels:
        for metric in ('cpu','wall'):
            cells = [extra[k][key][metric] for key in ('first_lm','first_ec6x','repeat_first','repeat_median')]
            lines.append(f'| {NAMES[k]} | {names[metric]} | ' +
                         ' | '.join(f"{p['gain']:.2f}% (n={p['n']})" for p in cells)+' |')
    shared = m['shared_bytes']
    old = data['historical']['cpu']
    port = data['historical']['controls']['meta8']
    original = main['historical']['bytes']
    lines += [
        '',
        '## What counts as model size?',
        '',
        '| Accounting | Official LM | EC6X | Relative reduction |',
        '|---|---:|---:|---:|']
    for title, lm, ours in [
        ('Installed predictor, B', m['lm_bytes'], m['ec6x_bytes']),
        ('With shared EnCodec, B', shared+m['lm_bytes'], shared+m['ec6x_bytes']),
        ('Learned scalars', m['lm_parameters'], m['ec6x_parameters']),
        ('Four-level FP32 estimate vs installed EC6X, B', m['lm_four_fp32_bytes'], m['ec6x_bytes'])]:
        lines.append(f'| {title} | {lm:,} | {ours:,} | {gain(lm, ours):.2f}% |')
    lines += [
        '',
        f"The released predictor contains {m['lm_heads']} levels. Only {m['used_heads']} are called here. "
        f"The transformer and active embedding and output layers contain {m['lm_four_parameters']:,} "
        'FP32 scalars. Their combined tensor payload is smaller than the installed two-expert EC6X file. '
        'This estimate excludes packaging. No trimmed LM was installed or timed. EC6X has more learned '
        'parameters and uses quantized matrices. The installed-size advantage therefore depends on the '
        'distribution format and precision. The totals exclude the runtime, native code, temporary memory '
        'and caches. The predictor is installed once per system.',
        '',
        '## Scope and provenance',
        '',
        f"* We used a single serial process on {chip} with one PyTorch thread and resident models. "
        'The official Python/PyTorch path reads an LM-compressed EnCodec file. The C++ EC6X reader first '
        'reconstructs the fixed EnCodec file. Both then complete waveform synthesis. Timers include parsing '
        'and decoding, excluding file I/O, loading models, output hashing and the playback device. '
        'A different runtime, numerical precision or processor could change the result.',
        f"* The earlier 12-track benchmark in Section S5 of the [supplement](../../preprint/supplement.md) had CPU medians of {pair(old,'median')} s. "
        'It is separate from these first-pass totals. No historical timing was pooled into the new estimates.',
        f"* As a counterexample, the local integer port in Table S3 used {port['predictor_bytes']:,} B and "
        f"had a {port['median_s']:.2f} s median on those same 12 tracks. It was faster and smaller than EC6X, "
        f"but its files averaged {port['mean_bytes']:,.2f} B versus "
        f"{original['ec6x_sum']/original['n']:,.2f} B across the original 128. "
        'This port is a separate implementation and was outside the two-arm P1 study.',
        '* The timing plan followed the EC6X file-size study. Original Jamendo was visible during system '
        'selection. The 14.46% observation concerns the secondary EC6X profile. The primary EC6P result on '
        'the same material was 12.66%. P1 reuses the files of the storage study (Table 1 of the [preprint](../../preprint/preprint.md)). The six-contrast calculation is '
        'retrospective for bytes and leaves the original three-contrast analysis intact. '
        'The original three-contrast intervals included 14.46% only for reserved Jamendo. '
        'The wider P1 intervals also include it for Pueblo Nuevo. All three new file-saving estimates '
        'are below the historical point. The joint test asks whether both savings are positive.',
        '* Changes in model architecture, precision, mixing, file framing and code all contribute to this '
        'system comparison. A [companion study](https://github.com/BxBtec/within-frame-context) isolates '
        'within-frame conditioning with predictors of equal size. '
        'P1 compares different recordings from each collection. The [P2 follow-up](../mp3/REPORT.md) '
        'holds the recording fixed and measures the effect of a 320 kb/s MP3 round trip on 20 Pueblo Nuevo '
        'excerpts.',
        f"* First pair started {d['start']}. Last pair ended {d['end']}. The local timestamps are unauthenticated. "
        f"The [plan](../plan.json) has SHA-256 `{d['plan']}`.",
        '',
        '## Reproduce the tables',
        '',
        'From the repository root, run `make check` for the standard-library audit and `make playback-stats` '
        'to regenerate all intervals and cross-check the numbers with a second implementation. '
        'See the [protocol](../protocol.md) and [reproduction guide](../../REPRODUCE.md) for full decoding.',
        '',
        '* [Raw paired readings](timings.csv) use integer nanoseconds and zero-based pass indices. Join on '
        'panel and id to [file sizes and reference digests](../../publicacion/resultados/ec6x/pairs.csv).',
        '* [First-pass estimates](summary.csv) and [sensitivity estimates](robustness.csv) use seconds or bytes. '
        'Gain, min, median, max and interval columns are percentages. The min, median and max summarize '
        'individual reductions. Columns ending in speed give audio seconds per measured second. '
        'Joint wins require a smaller file and a lower cost in that row. For bytes alone this equals wins.',
        '* [Decision](decision.json), [device](device.json), [tensor inventory](models.json) and [warm-up](warmup.json).',
        '']
    return '\n'.join(lines)


def readme(data):
    """Blocks of the README that must follow the measurements."""
    main, m = data['summary'], data['models']
    port = data['historical']['controls']['meta8']
    old = data['historical']['cpu']
    table = ['| Collection | Tracks | Official LM (B) | DuoRVQ (B) | Bytes saved | Smaller files |',
             '|---|---:|---:|---:|---:|---:|']
    for k in ('replica','external','transfer','validation','historical'):
        f = main[k]['bytes']
        cells = [{'validation':'Validation, all three','historical':'Original Jamendo, used in development'}.get(k,NAMES[k]),
                 str(f['n']), f"{f['lm_sum']:,}", f"{f['ec6x_sum']:,}", f"{f['gain']:.2f}%", f"{f['wins']}/{f['n']}"]
        if k=='validation':
            cells = [f'**{u}**' for u in cells]
        table.append('| '+' | '.join(cells)+' |')
    c = main['validation']['cpu']
    size = (f"**More parameters, smaller file.** DuoRVQ has {m['ec6x_parameters']:,} parameters and the official LM "
            f"{m['lm_parameters']:,}. The installed file is smaller ({m['ec6x_bytes']:,} against {m['lm_bytes']:,} B) because "
            f"its matrices are quantized and the LM ships 16 levels in float32. Counting only the four levels used here, "
            f"the LM would take {m['lm_four_fp32_bytes']:,} B, less than DuoRVQ.")
    clock = (f"**CPU time is not a method comparison.** On one {data['chip']} thread, decoding through synthesis took "
             f"{c['ec6x_sum']/c['n']:.2f} s of CPU per three-minute track against {c['lm_sum']/c['n']:.2f} s for the reference. "
             f"DuoRVQ's reader is C++ and the reference is Python/PyTorch, so this does not show that the method is faster. "
             f"A local integer port of the LM was faster than DuoRVQ on a 12-track subset ({port['median_s']:.2f} against "
             f"{old['ec6x_median']:.2f} s), with larger files.")
    return ['\n'.join(table), size, clock]
