# SpectroStream source-format pilot

This directory preserves the [original Spanish plan](plan.md), scripts and numerical observations of an exploratory follow-up to WF1. It asks when a predictor using earlier levels of the same frame (**Current**) can beat an equal-size predictor using lower levels from the previous frame (**Past**). The later [DuoRVQ experiment](../pareto/mp3/REPORT.md) uses the **same excerpts** and a different comparison, the official EnCodec language model against the complete DuoRVQ system.

## Fixed predictors, changed input

WF1 fitted each of eight paired seeds on 525 Jamendo recordings delivered as MP3 at 320 kb/s. In the original study, SpectroStream Current needed 7.67% more bytes than Past on 62 Pueblo Nuevo lossless releases and 8.42% more on 49 blocSonic FLACs. On 127 reserved Jamendo MP3s it saved 5.10%. The [delivered-source audit](resultados/delivered.csv) matches the input hashes for all three frozen codecs. A file’s delivered representation cannot tell us what happened in production.

We kept all 20 Pueblo Nuevo recordings with a qualifying WAV and lossless control, including recordings on which Current already won. They are a subset of the 62 with 18 known performer groups. No blocSonic material was transcoded. Each 180 s excerpt was encoded with LAME at 320 kb/s and decoded before the neural codec. Both versions use the same gain. We measured complete files, pooling bytes over the same tracks and eight seed pairs before calculating 100 × (1 − Current / Past).

| Recordings | Original | After MP3 | Change |
|---|---:|---:|---:|
| All 20 | −5.07% | +5.22% | +10.28 pp |
| Four primary WAV | −9.32% | +5.97% | +15.30 pp |
| Sixteen matching WAV/FLAC editions | −4.01% | +5.03% | +9.04 pp |
| One per linked group, 18 | −5.43% | +5.14% | +10.57 pp |

Changes use unrounded ratios. The saving improved in all 20 recordings and all 160 recording–seed pairs. Fourteen recordings crossed from a loss to a saving. The 160 paired cells share recordings and fitted predictors. These results describe one intervention on selected material. They cannot isolate the cause of the difference between catalogues.

### Recordings that originally cost more

A [post-hoc tabulation](resultados/by_initial_sign.csv) groups the same 20 recordings by the sign of the original saving. On the 14 where Current originally cost more, savings moved from **−8.45% to +4.87%**. All 14 changed sign. On the other six, savings moved from **+3.41% to +6.04%**. This grouping uses the observed outcome. It supplies context and cannot independently validate the effect. The [calculation](../pareto/mp3_groups.py) checks that combining both groups recovers all four byte totals in the full pilot.

## Controls

* For the four primary WAVs we made a FLAC copy. Sixteen other tracks had two label editions with identical samples. Once we checked the hashes of the original and control PCM against WF1, we reused the exact original SS10 stream for both. A fresh inference on one recording in both input conditions checked the cache. Rewrapping either PCM as WAV or FLAC preserved the samples.
* MP3 changed 788,765 of 1,080,000 SpectroStream indices. Each archive reconstructs the fixed SS10 stream of its own condition. The music before and after MP3 differs. There was no listening test.
* A separate smaller training experiment used 10 fit, 2 development and 8 held-out recordings with no linked performer group crossing splits. We trained 12 models across three source formats, two branches and two paired seeds, using the last of 420 updates. With a fixed lossless test, training on WAV reduced Current’s mean bytes by 4.27% versus training on MP3. Current still cost 0.45% more than Past. This small training budget does not settle how retraining at the WF1 scale would behave.
* Four already measured reserved Jamendo MP3s served as an additional reference for the pilot. They were excluded from all 20-track estimates. We kept the WF1 decision, both original lossless results and every measured condition.

## Evidence and replay

Run from the repository root.

```sh
make -C 08_formatos verify    # No audio, network, ML or external packages
make mp3-audit                # Also verifies the downstream DuoRVQ report and paired event records
make mp3-stats                # Independent arithmetic and resampling with pinned NumPy
```

[fuentes.csv](resultados/fuentes.csv) binds the 20 excerpts, reference inputs, MP3 digests, alignment and index changes. [archivos.csv](resultados/archivos.csv) gives 1,360 complete archive events. [ajustes.csv](resultados/ajustes.csv) gives the 12 small fits. [control.csv](resultados/control.csv) records the rewrapping and fresh inference check. [resumen.csv](resultados/resumen.csv) and [por_tema.csv](resultados/por_tema.csv) give aggregate and track estimates. The [verification code](../pareto/mp3_pilot.py) checks the full grid and recomputes all 49 combinations. The later [FFprobe audit](../pareto/mp3_sources.py) records original files independently of the pilot.

With the authorized sources, models and original WF1 runtime described in the [reproduction guide](../REPRODUCE.md), `make ss-format` stages these scripts in `$PARETO_OUT/within/ss-format/08_formatos`. It writes new tables there. The historical scripts keep audio, weights, logs and intermediate files in the repository’s ignored `salidas/formatos`. Use a fresh working copy for a new pilot. The main archive and predictor hashes must match WF1. Training times and floating-point training results can vary. No audio, neural tokens or trained weights are shipped.

The original scripts and plan retain Spanish names. `wav` and `flac` denote lossless controls, `mp3` the new conversion, `jamendo` unmodified MP3s, `now` Current and `lag` Past. `prueba8` identifies the small held-out test. The 20-item panel is `pueblo20`. The [rights inventory](../publicacion/data-rights.md) applies here too.
