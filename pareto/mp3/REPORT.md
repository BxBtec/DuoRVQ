# Does the source format change DuoRVQ’s advantage over the EnCodec LM?

P2 · Exploratory paired follow-up to [P1](../results/REPORT.md) and the [SpectroStream pilot](../../08_formatos/README.md).

**DuoRVQ saved 12.28% on the original excerpts and 12.26% after one 320 kb/s MP3 round trip.** The change was **-0.021 percentage points** (paired performer-group 95% interval [-0.051, +0.008] pp). Its relative advantage increased on 8, stayed equal on 0 and decreased on 12 recordings. Median track change -0.011 pp.

DuoRVQ produced smaller files on 20/20 originals and 20/20 conversions. The MP3 step added 1,249 B to the LM total and 1,486 B to DuoRVQ. The paired interval includes zero. The data do not support a larger advantage after MP3. No equivalence margin was specified.

The earlier SpectroStream pilot on these excerpts compared Current with Past. Its change was **+10.28 pp**. The denominators, codec representations and model contrasts differ. These numbers cannot be pooled or subtracted to isolate a mechanism.

## Files and paired changes

The panel comprises 20 three-minute stereo recordings from the 62 already measured in Pueblo Nuevo. Four primary editions were WAV. Sixteen were FLAC with a label WAV yielding exactly the same samples. Every MP3 was made from the WAV. Original bytes and file digests match [Table 13](../../publicacion/paper.md). No recording was added to the validation totals.

| Panel | Input | Tracks | LM bytes | DuoRVQ bytes | Saved | Smaller / tied / larger |
|---|---|---:|---:|---:|---:|---:|
| All 20 | Original | 20 | 1,885,215 | 1,653,637 | +12.28% | 20 / 0 / 0 |
| All 20 | After MP3 | 20 | 1,886,464 | 1,655,123 | +12.26% | 20 / 0 / 0 |
| Primary WAV | Original | 4 | 361,754 | 319,636 | +11.64% | 4 / 0 / 0 |
| Primary WAV | After MP3 | 4 | 362,385 | 320,141 | +11.66% | 4 / 0 / 0 |
| FLAC with matching WAV | Original | 16 | 1,523,461 | 1,334,001 | +12.44% | 16 / 0 / 0 |
| FLAC with matching WAV | After MP3 | 16 | 1,524,079 | 1,334,982 | +12.41% | 16 / 0 / 0 |

Each saving is 100 × (1 − total DuoRVQ bytes / total LM bytes). The change subtracts the original saving from the MP3 saving. A positive value means a larger relative advantage after MP3. Each system’s own reduction uses its own original total as the denominator. All sizes include headers. The intermediate MP3 is excluded.

| Panel | Change in saving | Up / tied / down | LM own reduction | DuoRVQ own reduction |
|---|---:|---:|---:|---:|
| All 20 | -0.021 pp | 8 / 0 / 12 | -0.07% | -0.09% |
| Primary WAV | +0.014 pp | 2 / 0 / 2 | -0.17% | -0.16% |
| FLAC with matching WAV | -0.029 pp | 6 / 0 / 10 | -0.04% | -0.07% |

### Uncertainty in pooled savings

| Resampling unit | Original (%), 95% | After MP3 (%), 95% | Difference (pp), 95% |
|---|---:|---:|---:|
| 18 performer groups | [+10.78, +14.21] | [+10.76, +14.18] | [-0.051, +0.008] |
| 20 recording IDs | [+10.74, +14.14] | [+10.73, +14.10] | [-0.052, +0.007] |

All four byte counts move together in each of 50,000 draws. Seed 20261221, percentile intervals with linear interpolation. The change ranged from -0.027 to -0.012 pp when omitting one performer group at a time. The intervals describe variation within this selected panel. They exclude training, model selection and the choice of recordings or bitrate. The earlier pilot and original sizes were known. The [plan](protocol.md) was fixed locally before measuring the EnCodec MP3 versions.

## One line per recording

The first two savings columns compare DuoRVQ with the official EnCodec LM. The other pair compares Current with Past in SpectroStream, pooling eight paired seeds per recording. All savings are percentages. Both changes are in percentage points.

| ID | Primary | Duo original | Duo MP3 | Change | SS original | SS MP3 | Change |
|---|---|---:|---:|---:|---:|---:|---:|
| pn250 | WAV | +8.344 | +8.336 | -0.007 | +5.101 | +6.491 | +1.390 |
| pn249 | WAV | +9.489 | +9.542 | +0.053 | -10.563 | +5.083 | +15.645 |
| pn241 | FLAC | +21.752 | +21.684 | -0.068 | +5.876 | +7.146 | +1.270 |
| pn239 | WAV | +11.160 | +11.186 | +0.027 | -7.310 | +5.195 | +12.505 |
| pn237 | FLAC | +8.458 | +8.348 | -0.110 | -4.310 | +5.467 | +9.777 |
| pn235 | FLAC | +8.214 | +8.254 | +0.040 | -1.413 | +4.350 | +5.764 |
| pn234 | FLAC | +13.658 | +13.637 | -0.021 | -9.875 | +4.758 | +14.633 |
| pn230 | FLAC | +23.691 | +23.470 | -0.220 | -3.176 | +8.203 | +11.378 |
| pn228 | WAV | +18.920 | +18.874 | -0.046 | -23.913 | +7.221 | +31.134 |
| pn224 | FLAC | +14.513 | +14.541 | +0.028 | -1.348 | +6.113 | +7.461 |
| pn222 | FLAC | +15.016 | +14.921 | -0.096 | +3.650 | +6.815 | +3.166 |
| pn221 | FLAC | +9.877 | +9.912 | +0.035 | -5.086 | +3.026 | +8.112 |
| pn218 | FLAC | +8.287 | +8.224 | -0.063 | -14.684 | +2.966 | +17.650 |
| pn210 | FLAC | +11.824 | +11.830 | +0.006 | -12.559 | +4.093 | +16.652 |
| pn209 | FLAC | +10.675 | +10.665 | -0.010 | +2.404 | +3.546 | +1.142 |
| pn202 | FLAC | +12.052 | +12.152 | +0.100 | -11.549 | +5.033 | +16.582 |
| pn194 | FLAC | +10.608 | +10.632 | +0.024 | +1.417 | +5.358 | +3.941 |
| pn188 | FLAC | +13.849 | +13.770 | -0.079 | +1.896 | +6.858 | +4.962 |
| pn187 | FLAC | +11.468 | +11.456 | -0.012 | -5.078 | +5.012 | +10.090 |
| pn169 | FLAC | +10.484 | +10.446 | -0.038 | -6.016 | +2.437 | +8.453 |

## EnCodec playback and installed files

One thread on Apple M5 Max, two serial passes, reversed decoder and source order within recording. Times are seconds per 180 s with models resident and inputs in memory. The timed path includes waveform synthesis. Loading, reads from disk, validation and MP3 preparation are outside the timer. Mean times across both passes give equal weight to each track. CPU measures process time. Elapsed time uses a monotonic clock. These are descriptive measurements on one implementation and device.

| Input | Clock | Pass | LM (s) | DuoRVQ (s) | Saved | Faster / 20 |
|---|---|---|---:|---:|---:|---:|
| Original | CPU | average | 45.423 | 22.160 | +51.21% | 20 |
| Original | CPU | first | 43.991 | 21.851 | +50.33% | 20 |
| Original | CPU | second | 46.854 | 22.470 | +52.04% | 20 |
| Original | Elapsed | average | 45.552 | 22.254 | +51.15% | 20 |
| Original | Elapsed | first | 44.128 | 21.945 | +50.27% | 20 |
| Original | Elapsed | second | 46.977 | 22.564 | +51.97% | 20 |
| After MP3 | CPU | average | 45.141 | 22.237 | +50.74% | 20 |
| After MP3 | CPU | first | 44.254 | 21.961 | +50.38% | 20 |
| After MP3 | CPU | second | 46.029 | 22.513 | +51.09% | 20 |
| After MP3 | Elapsed | average | 45.263 | 22.335 | +50.66% | 20 |
| After MP3 | Elapsed | first | 44.381 | 22.058 | +50.30% | 20 |
| After MP3 | Elapsed | second | 46.145 | 22.612 | +51.00% | 20 |

The installed predictors are identical across source conditions. The released LM is 35,981,157 B and DuoRVQ is 20,568,304 B (42.84% smaller). DuoRVQ has more parameters and uses quantized weights. Counting the transformer and only four active levels gives 16,226,784 B for the LM’s FP32 tensors, below DuoRVQ. The common EnCodec checkpoint is excluded. The native and Python/PyTorch implementations differ. This comparison cannot locate a global Pareto frontier.

### Integrity and signal changes

Both inputs reproduce the exact PCM digests from the pilot. We checked zero sample lag in three regions per recording, matched resampling and gain, length and absence of clipping. Both systems restored the fixed EnCodec indices and scales under each input. All 160 timed waveform digests also matched the corresponding reference. Across inputs, 294,300 of 2,181,760 EnCodec index positions changed (13.49%). The corresponding SpectroStream fraction was 73.03%. A change in the index sequence says nothing about audibility. These tests do not recommend lossy preprocessing or establish equal source quality.

## Context for the SpectroStream reversal

The [input audit](../../08_formatos/resultados/delivered.csv) covers 923 source files. The 525 fitting, 32 development, 128 original Jamendo and 127 reserved Jamendo inputs arrived as 320 kb/s MP3. Pueblo Nuevo supplied 58 FLAC and four WAV files. blocSonic supplied 49 FLAC files. Earlier processing is unknown. The 20-track pilot did not include blocSonic.

| SpectroStream, Current vs Past | Original | After MP3 | Change |
|---|---:|---:|---:|
| All 20 | -5.07% | +5.22% | +10.28 pp |
| Primary WAV | -9.32% | +5.97% | +15.30 pp |
| FLAC with matching WAV | -4.01% | +5.03% | +9.04 pp |
| One per linked group | -5.43% | +5.14% | +10.57 pp |

With the WF1 predictors frozen, the relative saving improved on 20/20 tracks, including 14 reversals from negative to positive. It improved in 160/160 paired track–seed cells. Repeated seeds do not increase the number of recordings. WAV and FLAC controls yielded identical input samples. Repacking an unchanged signal differs from applying a lossy MP3 encoder.

### The recordings where Current originally lost

The following [breakdown](../../08_formatos/resultados/by_initial_sign.csv) was defined after observing the original outcomes. It groups recordings by the sign of the original eight-seed contrast. It is descriptive and cannot serve as an independent test.

| Original result | Tracks | Original saving | After MP3 | Change |
|---|---:|---:|---:|---:|
| Current larger | 14 | -8.45% | +4.87% | +13.32 pp |
| Current smaller | 6 | +3.41% | +6.04% | +2.63 pp |

### A smaller experiment varied the fitting source

The same eight held-out lossless recordings were evaluated after training on 10 other recordings with two development examples, two paired seeds and 420 updates per fit. WAV and FLAC use the same PCM. Separate fits on them check run-to-run variation.

| Training input | Past mean (B) | Current mean (B) | Current saving |
|---|---:|---:|---:|
| WAV | 67,936.69 | 68,239.06 | -0.45% |
| FLAC | 67,936.44 | 68,238.94 | -0.45% |
| MP3 | 69,644.06 | 71,281.56 | -2.35% |

Switching the small fit from MP3 to WAV reduced Current’s mean size by 4.27% on lossless inputs. Past still used fewer bytes in the aggregate. The training budget and repertoire differ from WF1. This does not establish why the original catalogues differed.

## Verification

Run `make mp3-audit` for offline checks and `make mp3-stats` to reproduce the paired resampling and its independent cross-check. See the [replay instructions](../../REPRODUCE.md), [sealed plan](plan.json), [event records](files.csv), [both comparisons](paired.csv), [track estimates](tracks.csv), [raw timing](clocks.csv), [timing summary](timing.csv), [estimates](estimates.json), [environment](environment.json) and [timer identity](clock.json). No audio or weights are included.
