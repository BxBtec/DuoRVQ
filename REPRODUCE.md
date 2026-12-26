# Reproducing DuoRVQ

Run the commands from the repository root in a Unix shell, one Make target at a time. Output goes to `salidas/pareto`, which is ignored by Git. `PARETO_OUT` selects another folder. No account, key or upload is needed.

In code and data, DuoRVQ is called EC6X, the official model LM, the storage study EC6X, the timing study P1 and the MP3 check P2.

| I want to | Command | Needs |
|---|---|---|
| Check the records and the published numbers | `make check` | Python 3.12 |
| Recompute estimates and intervals | `make tables` | NumPy, installed by the command |
| Test the reader without audio or weights | `make smoke` | NumPy and a C++17 compiler |
| Compress my own audio | `make setup weights`, then `make compress` | Downloads EnCodec and the DuoRVQ weights |
| Repeat the study | Sections 4 to 6 | The original recordings and many hours |

## 1. Check without audio

`make check` compares every file with `SHA256SUMS`, then audits the plans, the 366 file pairs, the 462 timed pairs, the 40 conditions of the MP3 check, the reports, [index.html](index.html) and the tables of the preprint. It includes negative tests on altered copies. It reads the records in the repository and cannot decode files that are not included.

`make tables` recomputes the intervals of the three studies with pinned NumPy. Each has a second implementation.

`make preprint` rebuilds both PDFs from [preprint.md](preprint/preprint.md) and [supplement.md](preprint/supplement.md) with pdfLaTeX. `make figures` redraws the figure and also needs Poppler. Another TeX installation can produce different bytes.

## 2. Test the reader

`make smoke` builds a synthetic bundle with two networks and the mixing scheme, mode and grouping of DuoRVQ. It checks the fast and scalar libraries, the standalone writer and reader, state reset, a pinned output digest and the rejection of corrupted streams. The weights are artificial and give no compression score. `make vectors` runs further synthetic examples through a separate NumPy decoder.

## 3. Use it on a recording

```sh
make setup
make weights
make compress AUDIO=song.flac OUT=song.duorvq
make restore FILE=song.duorvq OUT=song.wav
make compare-audio AUDIO=song.flac
```

* `setup` installs the pinned Python environment, compiles the reader and downloads the two published EnCodec checkpoints from Meta. `weights` downloads [the DuoRVQ predictor](WEIGHTS.md) from the release, checks its SHA-256 and leaves it in `salidas/pareto/models/`. It stops if a different file is already there.
* `compress` takes a stereo WAV or FLAC of any length from one second, resamples it to 48 kHz, encodes it with EnCodec at 6 kb/s and recodes it. `restore` writes the EnCodec output as float32 WAV. Neither overwrites an existing file. `OUT` is optional.
* `compare-audio` follows the study instead: up to 180 central seconds, the same level cap and 16-bit conversion. It encodes with both systems, compares sizes and requires identical indices, scales and waveforms. Without `AUDIO` it uses 18 seconds of generated tones and noise. It adds no measurements to the study.
* `make mp3-own AUDIO=...` repeats that comparison before and after a 320 kb/s MP3 pass. It needs FFmpeg with libmp3lame.

Everything was verified on Apple silicon. On other systems the reader needs the OpenSSL headers, and we have not tested the full environment.

## 4. File sizes with the original recordings

Check the [terms and credits](publicacion/data-rights.md) before obtaining any recording. Budget tens of GB and many hours. If a provider no longer serves a matching file, an exact rerun may be blocked. Do not replace a recording to obtain a passing check.

```sh
make setup
make prepare-corpus
make make-indexes WJOBS=2
make ec6x-lm WJOBS=2
make weights
make ec6x-archives WJOBS=2
make ec6x-status
```

* `prepare-corpus` and `make-indexes` work in a copy under `salidas/pareto/within/rerun`. They rebuild the Jamendo partition, fetch the selected label editions, repeat the overlap checks and generate the EnCodec files. Every step is compared with the published hashes. The selection itself is documented in [within-frame-context](https://github.com/BxBtec/within-frame-context), which shares these recordings.
* `ec6x-lm` measures the official LM on the 238 validation tracks. `ec6x-archives` measures DuoRVQ on all 366. Both compare hashes and sizes with the published records and resume if interrupted. `OPTS=--check` only verifies existing results.

**Training.** Instead of `make weights`, `make ec6x-fit` repeats the four training stages with MLX on Apple silicon, from the recipes in [provenance.json](publicacion/resultados/ec6x/provenance.json). `make ec6x-recipes` prints them. It stops if the result differs from the published file. Floating-point training can depend on the hardware, and we have not repeated it in a second environment.

## 5. Decoding time

On the same workstation, after Section 4 and with nothing else running:

```sh
make playback-prepare
make playback-preflight
make playback-measure
make playback-status
make playback-export
make playback-analyze
```

Both programs start from files and models in memory and end with the waveform. There are 366 first-pass pairs and 96 repeated pairs. Each pair saves a receipt, so the measurement can resume. The export goes to `salidas/pareto/within/pareto3/export`, apart from the published observations. See the [protocol](pareto/protocol.md).

## 6. The MP3 check

With the Pueblo Nuevo editions of Section 4 and FFmpeg:

```sh
make mp3-sources
make mp3-measure WJOBS=2
make mp3-status
make mp3-export
make mp3-clock
make mp3-clock-export
make mp3-analyze
```

The first step rebuilds both inputs and checks their hashes. The [environment record](pareto/mp3/environment.json) lists the original versions. Other builds can change the MP3 or the PCM, and a mismatch stops the replay. See the [protocol](pareto/mp3/protocol.md).

## 7. Map of the evidence

| Question | Files |
|---|---|
| What was fixed beforehand? | [Storage](publicacion/protocolo/ec6x.md), [timing](pareto/protocol.md) and [MP3](pareto/mp3/protocol.md) protocols, with their hashes in [ec6x.json](publicacion/protocolo/ec6x.json), [plan.json](pareto/plan.json) and [mp3/plan.json](pareto/mp3/plan.json) |
| How large is each file? | [All 366 pairs](publicacion/resultados/ec6x/pairs.csv), [estimates](publicacion/resultados/ec6x/summary.csv), [sensitivity](publicacion/resultados/ec6x/sensitivity.csv), [decision](publicacion/resultados/ec6x/decision.json) |
| How was the predictor trained? | [Recipes and hashes](publicacion/resultados/ec6x/provenance.json), [training files](publicacion/resultados/cohorts/fit-ec.csv), [code](laboratorio/pareto/) |
| How long does decoding take? | [Report](pareto/results/REPORT.md), [readings](pareto/results/timings.csv), [estimates](pareto/results/summary.csv), [checks](pareto/results/robustness.csv) |
| How large are the predictors? | [Tensor inventory](pareto/results/models.json) |
| What changed after MP3? | [Report](pareto/mp3/REPORT.md), [events](pareto/mp3/files.csv), [pairs](pareto/mp3/paired.csv), [intervals](pareto/mp3/estimates.json) |
| Which recordings? | [Cohorts](publicacion/resultados/cohorts/), [Pueblo Nuevo](publicacion/resultados/external/), [blocSonic](publicacion/resultados/transfer/) |
| How does the reader work? | [C++ kernels](publicacion/codigo/native/), [mixing](publicacion/codigo/native/predict.hpp), [NumPy decoder](publicacion/codigo/reference_wf.py) |

In `pairs.csv`, `reference` and `ec6x_restored` hash the original and recovered EnCodec files, and `lm_restored` the one rebuilt from the LM file. It is empty on 127 historical rows, where the check was waveform equality. `fixed_f32` and `lm_f32` hash the float32 waveforms. The estimate of a collection is one minus the ratio of the sums of `ec6x_bytes` and `lm_bytes`, not the mean of per-track percentages.

Some older plans mention local files that are not part of this repository. They are kept unchanged because their hashes are part of the record.
