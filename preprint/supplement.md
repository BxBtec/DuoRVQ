# Supplement

**Preprint supplement** · Lautaro Barceló ([github.com/lauutt](https://github.com/lauutt)) · December 2026 · Not peer reviewed

Methods and complete tables for [DuoRVQ: an exact entropy recoder for EnCodec at 48 kHz](preprint.md).

## S1. Order of work

The first results came from 128 Jamendo recordings, here called Jamendo original. The primary profile of that study, EC6P, saved 12.66% against the official LM. A secondary profile, EC6X, saved 14.46%. We chose EC6X after seeing that figure, and it is the system this preprint calls DuoRVQ. None of the intervals corrects for that choice.

We then fixed the [storage protocol](../publicacion/protocolo/ec6x.md) before scoring either system on the three validation collections. The [timing protocol](../pareto/protocol.md) (P1) came after the file sizes were known. The [MP3 protocol](../pareto/mp3/protocol.md) (P2) came after both, before measuring any MP3 version in EnCodec. The plans have local hashes. They have no independent timestamp and are not a public preregistration.

## S2. The two systems

**Reference.** The unmodified `encodec` 0.1.1 package, its 48 kHz checkpoint and its official LM, on CPU. The package sources match the hashes in [engines.json](../publicacion/resultados/ec6x/engines.json). The LM has 16 levels. At 6 kb/s it uses four. Its coder starts a new arithmetic stream in every EnCodec segment.

**DuoRVQ.** One bundle with two predictors, `final_pair320.rvq`, used with mode 4519 and group 0 for every file. Mode 4519 activates compact side coding, frequency calibration, the adaptive log-linear filter and the repetition memory. Group 0 writes one stream per track.

**Table S1. Training stages of the two predictors**

| Predictor | Stage | Updates | Detail |
| --- | --- | ---: | --- |
| Width 320 | From scratch | 74,000 | 7 attention blocks, 192-frame context |
| Width 320 | Continued | 12,500 | 384-frame context |
| From Meta's LM | Correction | 30,000 | Width 128, on cached LM states |
| From Meta's LM | Joint fine-tuning | 15,000 | LM and correction, 150-frame cycles |

*Each stage kept its best checkpoint on the development excerpts. Full recipes are in provenance.json.*

The width-320 predictor has 14,533,376 parameters and the one derived from Meta's LM 5,368,440. All stages used the same 525 training and 32 development excerpts. The [recipes and hashes](../publicacion/resultados/ec6x/provenance.json) identify every file.

**Mixing rule.** The mixing coefficient of each level starts at equal weights and stays in [0, 1]. After each symbol, an online update uses the difference between both logits for that symbol, its predicted mean and a running curvature term that decays by one part in 1,024 per observation. The implementation is in [predict.hpp](../publicacion/codigo/native/predict.hpp).

**Archive.** Each file has four magic bytes, 12 bytes of the predictor's SHA-256, group, mode and the CRC-32 of the reference, and a CRC-32 at the end. The identifier selects the installed predictor. The checksums detect accidental damage and are not an authenticity guarantee.

## S3. Recordings

Training used the Jamendo part of ManyMusic Stimuli. The four evaluation samples hold one recording per credited act, 180 central seconds, resampled to 48 kHz stereo, attenuated when the peak exceeded 0.88 and rounded to 16 bits. Training, development and evaluation files are disjoint by hash and by artist, and we screened the samples for acoustic overlap.

The training, development and Jamendo samples arrived as 320 kb/s MP3. Pueblo Nuevo supplied 58 FLAC and 4 WAV files, and blocSonic 49 FLAC files. Processing before release is unknown. The selection and exclusions are the same as in the companion study, [within-frame-context](https://github.com/BxBtec/within-frame-context), whose supplement gives the full accounting. The [cohort files](../publicacion/resultados/cohorts/) list every recording.

## S4. File sizes

**Table S2. Complete totals and difference from Jamendo original**

| Collection | LM (B) | DuoRVQ (B) | Median (%) | Omit one (%) | Δ (pp) and 95% |
| --- | ---: | ---: | ---: | ---: | ---: |
| Jamendo original | 12,038,414 | 10,297,737 | 13.42 | [14.14, 14.53] | – |
| Jamendo reserved | 12,150,750 | 10,508,315 | 12.11 | [13.39, 13.58] | −0.94 [−2.31, 0.35] |
| Pueblo Nuevo | 5,910,374 | 5,169,984 | 11.79 | [12.13, 12.67] | −1.93 [−3.62, −0.16] |
| blocSonic | 5,040,721 | 4,516,512 | 9.68 | [10.22, 10.53] | −4.06 [−5.44, −2.73] |

*Median is per track. Omit one drops each act in turn. Δ subtracts the saving on Jamendo original, in percentage points, with uncertainty on both sides.*

For Δ, the draws for Jamendo original (seed 20261220) are independent of those for each validation sample (20261219). One reserved Jamendo recording was flagged by the overlap screen. Without it, 126 artists give 13.55%. Some acts share performers. Resampling 54 and 36 linked groups gave 95% intervals of [11.19, 14.11]% for Pueblo Nuevo and [9.38, 11.55]% for blocSonic.

We reproduced the hashes of the 128 earlier DuoRVQ files and one LM control. For each new pair we verified the fixed encoding, all indices and scales before synthesis, and the equality of the float32 waveform. A separate process restored the entire fixed file from DuoRVQ.

## S5. Earlier profiles and timings

**Table S3. Systems measured on Jamendo original**

| System | All 128, mean bytes | Predictor bytes | Timed acts | Median CPU (s) |
| --- | ---: | ---: | ---: | ---: |
| Official LM | 94,050.11 | 35,981,157 | 12 | 37.28 |
| Local integer port | 93,781.29 | 4,297,982 | 12 | 12.51 |
| EC6P | 82,138.96 | 9,264,154 | 12 | 15.45 |
| DuoRVQ | 80,451.07 | 20,568,304 | 12 | 21.34 |

*An earlier warm, one-thread benchmark through waveform synthesis on the same 12 acts. The shared EnCodec model is excluded from predictor bytes.*

The local integer port is our own reimplementation of the official LM with integer arithmetic. It was the fastest and smallest on this subset, with files slightly smaller than those of the official LM and larger than those of DuoRVQ. It was not part of the validation.

## S6. Decoding time

We timed both systems from the file in memory to the waveform, on one Apple M5 Max thread. Loading, disk reads and output checks are excluded. DuoRVQ's reader is C++ and the reference is Python and PyTorch, so these tables describe two programs.

**Table S4. Reductions against the official LM in the first pass (P1)**

| Collection | n | File (%) | Adjusted (%) | CPU (%) | Adjusted (%) | Elapsed (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jamendo original | 128 | 14.46 | – | 50.29 | – | 50.29 |
| Jamendo reserved | 127 | 13.52 | [12.46, 14.68] | 49.25 | [48.79, 49.83] | 49.21 |
| Pueblo Nuevo | 62 | 12.53 | [10.84, 14.58] | 49.34 | [48.74, 50.05] | 49.31 |
| blocSonic | 49 | 10.40 | [9.27, 11.62] | 49.33 | [48.67, 50.20] | 49.31 |

*Each interval follows its estimate. The six adjusted intervals cover two costs in three validation samples, with 50,000 paired resamples of artists.*

Over the 238 validation tracks the CPU reduction was 49.29%, and mean elapsed time went from 43.08 to 21.86 s per track. DuoRVQ took less CPU time on every one. The protocol asked for smaller files, less CPU time and a smaller installed predictor at once, and that rule was met. We repeated 12 tracks per collection twice. All 924 timed outputs matched the reference waveform. The [full report](../pareto/results/REPORT.md) includes the order checks and the repeated readings.

## S7. The MP3 check

We used all 20 Pueblo Nuevo recordings with a WAV edition and a lossless control: 4 released as WAV and 16 with identical WAV and FLAC editions. The central 180 seconds went through FFmpeg with libmp3lame at 320 kb/s, stereo and native sampling rate, and were decoded with libsndfile. We required equal length, zero lag and normalized correlations above 0.95. Gain, resampling and predictors stayed fixed. All 20 recordings were already in the validation, so they add nothing to its totals.

**Table S5. Savings before and after MP3**

| Subset | Original (%) | After MP3 (%) | Change (pp) | Smaller |
| --- | ---: | ---: | ---: | ---: |
| All 20 | +12.28 | +12.26 | −0.021 | 20 to 20 |
| 4 WAV | +11.64 | +11.66 | +0.014 | 4 to 4 |
| 16 pairs | +12.44 | +12.41 | −0.029 | 16 to 16 |

*Savings of DuoRVQ against the official LM. Smaller counts the tracks on which DuoRVQ produced the smaller file, before and after.*

The saving grew on 8 recordings and fell on 12. Both totals grew slightly after MP3, by 0.07% for the LM and 0.09% for DuoRVQ. The MP3 step changed 294,300 of 2,181,760 index positions (13.49%). That does not quantify perceived quality.

**Table S6. Paired 95% intervals**

| Resampling unit | Original (%) | After MP3 (%) | Change (pp) |
| --- | ---: | ---: | ---: |
| 18 performer groups | [+10.78, +14.21] | [+10.76, +14.18] | [−0.051, +0.008] |
| 20 recording IDs | [+10.74, +14.14] | [+10.73, +14.10] | [−0.052, +0.007] |

*50,000 resamples, seed 20261221. Each draw keeps both versions and both systems together.*

Omitting each performer group in turn gave changes of −0.027 to −0.012 points. The interval includes zero. We set no equivalence margin.

**Table S7. Savings by recording**

| ID | Released as | Original (%) | After MP3 (%) | Change (pp) |
| --- | --- | ---: | ---: | ---: |
| pn250 | WAV | +8.34 | +8.34 | −0.007 |
| pn249 | WAV | +9.49 | +9.54 | +0.053 |
| pn241 | FLAC | +21.75 | +21.68 | −0.068 |
| pn239 | WAV | +11.16 | +11.19 | +0.027 |
| pn237 | FLAC | +8.46 | +8.35 | −0.110 |
| pn235 | FLAC | +8.21 | +8.25 | +0.040 |
| pn234 | FLAC | +13.66 | +13.64 | −0.021 |
| pn230 | FLAC | +23.69 | +23.47 | −0.220 |
| pn228 | WAV | +18.92 | +18.87 | −0.046 |
| pn224 | FLAC | +14.51 | +14.54 | +0.028 |
| pn222 | FLAC | +15.02 | +14.92 | −0.096 |
| pn221 | FLAC | +9.88 | +9.91 | +0.035 |
| pn218 | FLAC | +8.29 | +8.22 | −0.063 |
| pn210 | FLAC | +11.82 | +11.83 | +0.006 |
| pn209 | FLAC | +10.67 | +10.67 | −0.010 |
| pn202 | FLAC | +12.05 | +12.15 | +0.100 |
| pn194 | FLAC | +10.61 | +10.63 | +0.024 |
| pn188 | FLAC | +13.85 | +13.77 | −0.079 |
| pn187 | FLAC | +11.47 | +11.46 | −0.012 |
| pn169 | FLAC | +10.48 | +10.45 | −0.038 |

*Percent saved by DuoRVQ against the official LM.*

**Table S8. Decoding time on both versions (P2)**

| Input | Clock | Pass | LM (s) | DuoRVQ (s) | Saved (%) | Faster |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original | CPU | 1 | 43.991 | 21.851 | 50.33 | 20 |
| Original | CPU | 2 | 46.854 | 22.470 | 52.04 | 20 |
| Original | CPU | Both | 45.423 | 22.160 | 51.21 | 20 |
| Original | Elapsed | 1 | 44.128 | 21.945 | 50.27 | 20 |
| Original | Elapsed | 2 | 46.977 | 22.564 | 51.97 | 20 |
| Original | Elapsed | Both | 45.552 | 22.254 | 51.15 | 20 |
| MP3 | CPU | 1 | 44.254 | 21.961 | 50.38 | 20 |
| MP3 | CPU | 2 | 46.029 | 22.513 | 51.09 | 20 |
| MP3 | CPU | Both | 45.141 | 22.237 | 50.74 | 20 |
| MP3 | Elapsed | 1 | 44.381 | 22.058 | 50.30 | 20 |
| MP3 | Elapsed | 2 | 46.145 | 22.612 | 51.00 | 20 |
| MP3 | Elapsed | Both | 45.263 | 22.335 | 50.66 | 20 |

*Mean seconds per 180 s, from memory through synthesis on one thread. Savings use sums of unrounded times. Faster counts tracks with less time for DuoRVQ.*

All 160 timed outputs matched the reference waveform of their version.

## S8. Predictor sizes

The [tensor inventory](../pareto/results/models.json) counts 8,986,584 parameters in the official LM and 19,901,816 in DuoRVQ. The installed files occupy 35,981,157 and 20,568,304 bytes, a difference of 42.84%. Adding the EnCodec checkpoint that both need gives 112,318,246 and 96,905,393 bytes, a difference of 13.72%. The transformer and the four active levels of the LM would take 16,226,784 bytes in float32. We did not build or time that reduced LM.

## S9. Reproducing the evidence

`make check` verifies the files, the pairing, the plans and the tables with Python's standard library. `make tables` recomputes every estimate with NumPy, each with a second implementation. `make smoke` compiles the reader and tests it with synthetic predictors. None of them needs audio or weights.

`make weights` downloads the fitted predictor and checks its SHA-256. `make compress` and `make restore` then process a local recording, and `make compare-audio` compares it with the official LM.

The original workstation used an Apple M5 Max, 128 GiB RAM, macOS 26.6.2, Python 3.12.10, MLX 0.32.5 and PyTorch 2.10.0. Training uses MLX on Apple silicon. A different numerical stack may change the fitted weights, and the replay stops if a hash differs. We have not repeated the full training in a second environment. The [reproduction guide](../REPRODUCE.md) lists every step.
