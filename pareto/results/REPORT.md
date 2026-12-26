# DuoRVQ versus the released EnCodec language model

**P1 · Playback through synthesis and installed model size**

The three validation collections met the joint criterion. On 238 validation tracks (11.9 hours), relative reductions were **12.58% in complete file bytes**, **49.29% in process CPU time** and **42.84% in installed predictor bytes**. A negative reduction means a higher cost. Both the file and CPU time were strictly smaller on 238 of 238 tracks. All 924 waveform hashes across first and repeated passes matched the fixed reference.

The comparison is between the EC6X implementation and the official EnCodec 0.1.1 LM path for 48 kHz stereo at nominal 6 kb/s on Apple M5 Max. Both reconstruct the same EnCodec audio. The original EnCodec encoding is lossy. Pairwise dominance here cannot establish a global Pareto frontier.

## One pass per recording

Arrows run from the official LM to EC6X. Each track is 180 s. Reductions are 100 × (LM − EC6X) / LM using totals. The last row counts the three validation collections once and excludes original Jamendo.

| Collection | Tracks | File bytes | Saved | Process CPU seconds | Saved | Smaller and faster |
|---|---:|---:|---:|---:|---:|---:|
| Original Jamendo | 128 | 12,038,414 → 10,297,737 | 14.46% | 5,504.03 → 2,736.08 | 50.29% | 128 |
| Reserved Jamendo | 127 | 12,150,750 → 10,508,315 | 13.52% | 5,453.99 → 2,767.73 | 49.25% | 127 |
| Pueblo Nuevo | 62 | 5,910,374 → 5,169,984 | 12.53% | 2,665.65 → 1,350.39 | 49.34% | 62 |
| blocSonic | 49 | 5,040,721 → 4,516,512 | 10.40% | 2,112.03 → 1,070.13 | 49.33% | 49 |
| Three validation sets | 238 | 23,101,845 → 20,194,811 | 12.58% | 10,231.67 → 5,188.25 | 49.29% | 238 |

The mean CPU cost per three-minute validation track was 42.99 s versus 21.80 s (1.97× throughput ratio). Elapsed time averaged 43.08 s versus 21.86 s. Throughput is the amount of audio processed per unit of time. Neither metric measures time to first audio.

| Collection | CPU median (s) | CPU throughput (×) | Elapsed total (s) | Elapsed median (s) | Elapsed throughput (×) | Elapsed saved |
|---|---:|---:|---:|---:|---:|---:|
| Original Jamendo | 43.01 → 21.39 | 4.19 → 8.42 | 5,509.44 → 2,738.85 | 43.06 → 21.41 | 4.18 → 8.41 | 50.29% |
| Reserved Jamendo | 41.88 → 21.40 | 4.19 → 8.26 | 5,465.93 → 2,776.26 | 41.97 → 21.43 | 4.18 → 8.23 | 49.21% |
| Pueblo Nuevo | 41.90 → 21.40 | 4.19 → 8.26 | 2,671.11 → 1,353.97 | 41.95 → 21.43 | 4.18 → 8.24 | 49.31% |
| blocSonic | 41.99 → 21.41 | 4.18 → 8.24 | 2,117.05 → 1,073.22 | 42.05 → 21.45 | 4.17 → 8.22 | 49.31% |
| Three validation sets | 41.93 → 21.41 | 4.19 → 8.26 | 10,254.08 → 5,203.44 | 42.03 → 21.43 | 4.18 → 8.23 | 49.25% |

## Uncertainty and paired counts

All limits below are percentage reductions. W/T/L counts individual recordings with a smaller, tied or larger EC6X cost. The joint rule uses the six adjusted file and CPU intervals across the three validation collections. Every lower limit must exceed zero, all six point savings must be positive, and the installed predictor file must be smaller. Elapsed time and original Jamendo are descriptive.

| Collection | Cost | W/T/L | 95% artist interval | Adjusted interval | Linked groups | 95% group interval |
|---|---|---:|---:|---:|---:|---:|
| Original Jamendo | Bytes | 128/0/0 | [13.50, 15.56] | — | 128 | [13.49, 15.56] |
| Original Jamendo | CPU | 128/0/0 | [50.23, 50.35] | — | 128 | [50.23, 50.35] |
| Original Jamendo | Elapsed | 128/0/0 | [50.23, 50.35] | — | 128 | [50.23, 50.35] |
| Reserved Jamendo | Bytes | 127/0/0 | [12.72, 14.37] | [12.46, 14.68] | 127 | [12.72, 14.37] |
| Reserved Jamendo | CPU | 127/0/0 | [48.90, 49.67] | [48.79, 49.83] | 127 | [48.90, 49.67] |
| Reserved Jamendo | Elapsed | 127/0/0 | [48.86, 49.61] | — | 127 | [48.86, 49.61] |
| Pueblo Nuevo | Bytes | 62/0/0 | [11.24, 13.99] | [10.84, 14.58] | 54 | [11.17, 14.14] |
| Pueblo Nuevo | CPU | 62/0/0 | [48.87, 49.86] | [48.74, 50.05] | 54 | [48.89, 49.84] |
| Pueblo Nuevo | Elapsed | 62/0/0 | [48.84, 49.83] | — | 54 | [48.85, 49.81] |
| blocSonic | Bytes | 49/0/0 | [9.54, 11.30] | [9.27, 11.62] | 36 | [9.40, 11.56] |
| blocSonic | CPU | 49/0/0 | [48.81, 49.96] | [48.67, 50.20] | 36 | [48.81, 50.04] |
| blocSonic | Elapsed | 49/0/0 | [48.78, 49.93] | — | 36 | [48.78, 50.02] |

We drew 50,000 paired artist bootstrap samples per collection, sorting identifiers and using NumPy default_rng(20261221) with linear quantiles. Bonferroni intervals use tails 1/240 and 239/240 (99.1667% per interval for a 95% family). Linked-performer sensitivity resamples the summed costs per group. These intervals capture between-recording variation under resampling within each panel. They do not describe run-to-run or cross-device variability. The pooled library is a descriptive sum with no population interval.

## Playback order and repeated measurements

The first two columns split the full first pass by the decoder run first. The last two use the same 12 prespecified recordings per collection. For each recording we take the median separately by system over three passes, then sum across recordings. Percentages are reductions in total time.

| Collection | Clock | LM first | EC6X first | Repeated subset, first pass | Repeated subset, medians |
|---|---|---:|---:|---:|---:|
| Original Jamendo | CPU | 50.32% (n=64) | 50.26% (n=64) | 50.45% (n=12) | 50.62% (n=12) |
| Original Jamendo | Elapsed | 50.32% (n=64) | 50.26% (n=64) | 50.45% (n=12) | 50.61% (n=12) |
| Reserved Jamendo | CPU | 49.39% (n=64) | 49.11% (n=63) | 50.15% (n=12) | 50.41% (n=12) |
| Reserved Jamendo | Elapsed | 49.35% (n=64) | 49.06% (n=63) | 50.10% (n=12) | 50.42% (n=12) |
| Pueblo Nuevo | CPU | 49.28% (n=31) | 49.40% (n=31) | 49.77% (n=12) | 50.57% (n=12) |
| Pueblo Nuevo | Elapsed | 49.27% (n=31) | 49.35% (n=31) | 49.72% (n=12) | 50.57% (n=12) |
| blocSonic | CPU | 49.41% (n=25) | 49.25% (n=24) | 49.11% (n=12) | 50.55% (n=12) |
| blocSonic | Elapsed | 49.37% (n=25) | 49.24% (n=24) | 49.08% (n=12) | 50.55% (n=12) |
| Three validation sets | CPU | 49.37% (n=120) | 49.22% (n=118) | 49.68% (n=36) | 50.51% (n=36) |
| Three validation sets | Elapsed | 49.33% (n=120) | 49.17% (n=118) | 49.64% (n=36) | 50.51% (n=36) |

## What counts as model size?

| Accounting | Official LM | EC6X | Relative reduction |
|---|---:|---:|---:|
| Installed predictor, B | 35,981,157 | 20,568,304 | 42.84% |
| With shared EnCodec, B | 112,318,246 | 96,905,393 | 13.72% |
| Learned scalars | 8,986,584 | 19,901,816 | -121.46% |
| Four-level FP32 estimate vs installed EC6X, B | 16,226,784 | 20,568,304 | -26.76% |

The released predictor contains 16 levels. Only 4 are called here. The transformer and active embedding and output layers contain 4,056,696 FP32 scalars. Their combined tensor payload is smaller than the installed two-expert EC6X file. This estimate excludes packaging. No trimmed LM was installed or timed. EC6X has more learned parameters and uses quantized matrices. The installed-size advantage therefore depends on the distribution format and precision. The totals exclude the runtime, native code, temporary memory and caches. The predictor is installed once per system.

## Scope and provenance

* We used a single serial process on Apple M5 Max with one PyTorch thread and resident models. The official Python/PyTorch path reads an LM-compressed EnCodec file. The C++ EC6X reader first reconstructs the fixed EnCodec file. Both then complete waveform synthesis. Timers include parsing and decoding, excluding file I/O, loading models, output hashing and the playback device. A different runtime, numerical precision or processor could change the result.
* The earlier 12-track benchmark in Section S5 of the [supplement](../../preprint/supplement.md) had CPU medians of 37.28 → 21.34 s. It is separate from these first-pass totals. No historical timing was pooled into the new estimates.
* As a counterexample, the local integer port in Table S3 used 4,297,982 B and had a 12.51 s median on those same 12 tracks. It was faster and smaller than EC6X, but its files averaged 93,781.29 B versus 80,451.07 B across the original 128. This port is a separate implementation and was outside the two-arm P1 study.
* The timing plan followed the EC6X file-size study. Original Jamendo was visible during system selection. The 14.46% observation concerns the secondary EC6X profile. The primary EC6P result on the same material was 12.66%. P1 reuses the files of the storage study (Table 1 of the [preprint](../../preprint/preprint.md)). The six-contrast calculation is retrospective for bytes and leaves the original three-contrast analysis intact. The original three-contrast intervals included 14.46% only for reserved Jamendo. The wider P1 intervals also include it for Pueblo Nuevo. All three new file-saving estimates are below the historical point. The joint test asks whether both savings are positive.
* Changes in model architecture, precision, mixing, file framing and code all contribute to this system comparison. A [companion study](https://github.com/BxBtec/within-frame-context) isolates within-frame conditioning with predictors of equal size. P1 compares different recordings from each collection. The [P2 follow-up](../mp3/REPORT.md) holds the recording fixed and measures the effect of a 320 kb/s MP3 round trip on 20 Pueblo Nuevo excerpts.
* First pair started 2026-12-21T02:53:38+00:00. Last pair ended 2026-12-21T11:13:57+00:00. The local timestamps are unauthenticated. The [plan](../plan.json) has SHA-256 `9239673de8aaba75c6afab5c39e18a59fee604d601baaeb7d351442e683f37a8`.

## Reproduce the tables

From the repository root, run `make check` for the standard-library audit and `make playback-stats` to regenerate all intervals and cross-check the numbers with a second implementation. See the [protocol](../protocol.md) and [reproduction guide](../../REPRODUCE.md) for full decoding.

* [Raw paired readings](timings.csv) use integer nanoseconds and zero-based pass indices. Join on panel and id to [file sizes and reference digests](../../publicacion/resultados/ec6x/pairs.csv).
* [First-pass estimates](summary.csv) and [sensitivity estimates](robustness.csv) use seconds or bytes. Gain, min, median, max and interval columns are percentages. The min, median and max summarize individual reductions. Columns ending in speed give audio seconds per measured second. Joint wins require a smaller file and a lower cost in that row. For bytes alone this equals wins.
* [Decision](decision.json), [device](device.json), [tensor inventory](models.json) and [warm-up](warmup.json).
