# Reproducing DuoRVQ and the matched within-frame study

Private research review copy. Start with the [paper](publicacion/output/pdf/within-frame.pdf), [supplement](publicacion/output/pdf/supplement.pdf) and [data and model terms](publicacion/data-rights.md). The same text is available in [Markdown](publicacion/paper.md) and [supplementary Markdown](publicacion/supplement.md). All material stays local during analysis. No account, API key, upload or paid service is needed.

The unit of comparison is a complete archive of a fixed, already lossy representation. In the matched study (WF1), the two predictors have equal deployment size within a codec. Current (`now`) uses already read levels of the current frame. Past (`lag`) uses the same lower levels one frame earlier. The public names of the audio models do not imply endorsement.

**EC6X versus Meta.** The [separate system validation](publicacion/EC6X.md) follows up the original 14.46% file saving against the released EnCodec language model. It uses two fitted experts and a different coder policy. The [paired evidence](publicacion/resultados/ec6x/pairs.csv) and [three validation estimates plus historical reference](publicacion/resultados/ec6x/summary.csv) are separate from the WF1 decision. The [extension protocol](publicacion/protocolo/ec6x.md) was fixed after the matched study and before scoring the two systems on the remaining panels.

Run the commands from the repository root in a Unix shell. Use Make serially for the listed steps. Worker counts are controlled by `WJOBS`. The default output root is `salidas/pareto`. Keep installed environments, raw music, encoded indices, fitted predictors and private output directories out of redistribution.

## Which run do I want?

* To check the numbers and the portable HTML, run `make check`. This reads the shipped data with Python 3.12 and Make. It needs no network or ML framework.
* To test the two-predictor coding path, run `make smoke`. NumPy and a C++17 compiler are needed. Section 2 covers independent tests of the six matched routes.
* For an audio round trip with short training, see Section 3. This exercises the matched-study pipeline. It does not produce the predictor in Table 13.
* For the actual EC6X bundle, use Section 4 through `make make-indexes` followed by the [four-stage EC6X recipe](publicacion/EC6X.md). The [playback protocol](pareto/protocol.md) uses those same inputs. The two code paths share a synthesizer.
* To check the follow-up on all 366 tracks, see the [P1 report](pareto/results/REPORT.md) and run `make playback-stats`. The original 12-track CPU measurements in [Table S15](publicacion/supplement.md) and the WF1 reader timings are different experiments.
* For the 20 paired excerpts before and after MP3, see the [P2 report](pareto/mp3/REPORT.md) and Section 6. Run `make mp3-stats` to check both estimates and both sets of paired intervals.

## 1. Audit without recordings or model downloads

```sh
make check
make tables
```

* `check` combines the integrity and study audits, the P1 and P2 receipt checks including negative tests, and a byte comparison of [index.html](index.html) with a newly rendered copy. It verifies the nonrandom quantities in the tables and dashboard. Run `make playback-stats` and `make mp3-stats`, or `make tables`, to recalculate the intervals.
* `verify` uses Python 3.12 and the standard library to verify SHA-256 for each shipped file against `SHA256SUMS`. This detects changes relative to the manifest. It does not authenticate a sender.
* `audit` also verifies the local protocol locks, pair matching, crop and randomness traces, split identities, per-archive receipts, decision inputs and timing order. Expect 24 matching pairs, 20,544 archive records and 14,880 timed reads. It also checks 238 EC6X validation pairs and their 128 historical controls. A receipt comparison cannot independently decode files absent from this package.
* `tables` installs only the small analysis environment (pinned NumPy). It tests the estimator, recomputes the exploratory table, computes all eight WF1 statistical tables, compares their numeric fields to the supplied tables and repeats the primary calculations using direct resampled indexing. The EC6X tables and their separate decision are cross-checked by cluster multiplicities. The decisions and all cells must agree. The comparison tolerates tiny floating-point differences of 10⁻⁸ absolute or 10⁻¹⁰ relative. Results are under `salidas/pareto/within/recomputed`.
* `make paper` regenerates Markdown and the manuscript and supplement PDFs from the shipped statistical tables. Run this after verifying those tables. It requires pdfLaTeX with the packages in [layout.tex](publicacion/manuscrito/layout.tex), tested on TeX Live 2024. Markdown must match. A different TeX installation can produce different PDF bytes. Outputs go to `salidas/pareto/within/typeset`. No source observations are edited.
* `make journal` builds the [two-column article](publicacion/output/pdf/two-column.pdf) and [two-column supplement](publicacion/output/pdf/two-column-supplement.pdf) with IEEEtran using the same sources. In this layout, sections S12–S14 move to Appendices A–C and table numbering runs continuously across both PDFs. The author and affiliation fields remain unspecified.
* `make figures` uses the same TikZ code as the paper, the TeX preview package and Poppler's `pdftocairo` to export the five standalone [vector figures](publicacion/output/figures/). The PDFs embed the graphics directly. The Markdown links to the SVG copies.

Supply `PYTHON=/absolute/path/to/python3.12` as a Make variable if that executable has another name. Use a native interpreter. With an existing Python 3.12 and NumPy 2.3.5 installation the following is an alternative analysis route without any installer or network call.

```sh
python3.12 publicacion/codigo/stats_test.py
python3.12 publicacion/codigo/prior_wf.py
python3.12 publicacion/codigo/analysis.py --output salidas/pareto/within/recomputed
python3.12 publicacion/codigo/integrity.py tables
python3.12 publicacion/codigo/independent_stats.py --tables salidas/pareto/within/recomputed
python3.12 publicacion/codigo/ec6x_stats.py
python3.12 publicacion/codigo/ec6x_crosscheck.py
python3.12 pareto/study.py stats
python3.12 pareto/crosscheck.py
```

The [P1 analysis](pareto/study.py) sums integer nanoseconds before converting to seconds. Its bootstrap uses paired indexing. The [second implementation](pareto/crosscheck.py) builds cluster-frequency matrices and interpolates the sorted resamples independently. They check 67 estimates including linked performers, decoder order, repeat sensitivities and a strict positivity check on each adjusted lower limit. A tie in any of the six totals or a zero lower limit fails the joint rule.

## 2. Test the coder independently of music

```sh
make smoke
```

The test builds a synthetic RVQ1 bundle with two distinct prediction networks, the same mixing scheme (2), mode (4519) and stream grouping (0) as EC6X. It checks fast and scalar native libraries, the standalone writer and reader, state reset, a pinned output digest and rejection of corrupted and truncated streams. The weights and indices are artificial. This is a functional test with no empirical compression score. After installing NumPy 2.3.5 it runs without a network.

Then test the matched branches separately.

```sh
make vectors
```

This builds the standalone C++17 reader and two library variants, generates deterministic synthetic tensors and tests six artificial examples. Check the 7,976 symbol distributions against [the vector manifest](publicacion/protocolo/test-vectors.json). The NumPy reference decoder uses its own parser, arithmetic decoder, integer kernels and history. It needs no ML framework. An additional `make dentro-x86` checks a scalar x86-64 standalone build on an Apple silicon Mac with Rosetta and a suitable SDK, after `make vectors`.

## 3. Run a short end-to-end experiment from scratch

Use Python 3.12, Make, a C++17 compiler, curl, an internet connection and enough space for the Python environments. `uv` is optional. On macOS install the Command Line Tools before compiling. Other systems need OpenSSL development headers for the native executable. All reported validations used Apple silicon. The analysis and reference implementation are portable Python. Installation of the full codec stack on a different OS or architecture has not been verified.

```sh
make quickstart
```

This sets up isolated environments, downloads the pinned public codec artifacts from their providers, checks every byte count and hash, constructs the codebook dictionaries and runs a paired check on deterministic tones and noise. The three representations use separate codec calls. The six small fits use PyTorch on CPU. Each trains for 16 updates, exports an integer predictor, writes an archive and recovers all bytes of its held segment with the standalone and independent readers. The checks include wrong weights and truncation.

For your own audio, provide a non-silent stereo PCM WAV or FLAC with at least six seconds and three distinct consecutive portions. The input is read locally and is left unchanged. A single command also works from a fresh extraction.

```sh
make quickstart AUDIO="$PWD/example.flac"
```

Once the environments and dictionaries exist, `make own AUDIO="$PWD/example.flac"` avoids repeating setup. The last line prints a unique trial directory. The trial contains copies of transformed audio, predictors and reconstructed indices. It is private. Substituting the printed directory in the commands below repeats the reader check and then tests the study's measurement and analysis workflow on artificial indices.

```sh
make check-audio TRIAL="/absolute/path/to/trial"
make pipeline-check TRIAL="/absolute/path/to/trial" WJOBS=2
```

The workflow test deliberately reuses the same short weights for mock seed slots. It exercises four simulated panels and malformed records, including missing observations, skewed timing order, a changed score and a mismatched restoration digest. Results from this check must never be treated as an additional experiment. The small adjacent-segment fit does not estimate generalization to artists.

### Check EC6X on a single input

This path needs either an authorized copy of the exact EC6X bundle or the matching rebuild described in Section 4. Without this bundle use `make smoke` for an artificial two-expert test or `make quickstart` for the short WF1 experiment.

```sh
make compare-env
make ec6x-weights
make compare-audio
make compare-audio AUDIO="/absolute/path/to/stereo.wav"
```

`compare-env` sets up the pinned EnCodec environment. `ec6x-weights` retrieves the two published EnCodec checkpoints. It does not download EC6X. The check verifies the complete expected SHA-256 of `salidas/pareto/models/final_pair320.rvq` against [plan.json](pareto/plan.json). It never substitutes a newly trained model with different bytes.

With no input the program generates 18 seconds of tones and filtered noise. With a stereo WAV or FLAC it uses the central whole seconds up to 180 s, resampled to 48 kHz with the study's level cap and PCM conversion. It compares both complete files, the recovered fixed container, the indices and scales passed to synthesis, and the float32 output digest. The [program](pareto/compare_audio.py) keeps the archives in memory and adds no measurements to P1.

## 4. Full, expensive reproduction

Before retrieving any recordings, check the [terms, credits and access notes](publicacion/data-rights.md). This route needs the original sources, the pinned version stack and an Apple silicon machine with MLX and Metal for the paired training. The short CPU trainer is a separate implementation used in section 3. It is not a replacement for the full schedule. Budget tens of GB of disk space, substantial memory per concurrent encoder and many hours on the reference workstation. Large ZIPs are accessed by verified ranges where available. If a provider no longer serves a matching object, an exact rerun may be blocked. Do not change the manifest or replace a recording to obtain a passing check.

```sh
make audit
make quickstart
make rerun-tree
make prepare-corpus
make make-indexes WJOBS=2
make fit-models
make compare-run
make validate-models WJOBS=2
make run-archives WJOBS=4
make measure-cpu
make results
```

Each step uses the same output root. The reproduction working copy is under `salidas/pareto/within/rerun`. The wrapper verifies the supplied inputs each time. It omits the original evaluation seal, fit records, measured files, processor data and outcome tables from the working copy. The new run writes its own records there, including a new local seal. Check `salidas/pareto/within/rerun/publicacion/resultados/tables` for its results. `make verify` in the original extraction must still pass. Do not manually point the low-level study targets at the supplied evidence.

* `prepare-corpus` reconstructs the Jamendo partition, checks earlier data for overlap, reads the reserved files, selects label tracks using the fixed release decisions, verifies both formats when possible and repeats the overlap checks. The prior 63 screening excerpts have no scientific outcomes in this study. The label metadata snapshots and manual credit decisions are supplied. An update to a live catalogue is not used to select a different roster.
* `make-indexes` regenerates all three target representations for every eligible training, development and evaluation recording. The code checks the corresponding hashes. Even the same model with a different numerical runtime can produce different indices. A mismatch is reported. Diagnose the environment and source before proceeding.
* `fit-models` verifies the sealed recipes and fits 48 networks. Each completed fit has a digest-checked `done.json`. An interrupted, incomplete fit restarts at its original seed and preserves the partial directory. `validate-models` runs causal, scalar, standalone, NumPy and MLX/PyTorch graph checks before measurement.
* `run-archives` seals the local deployments, individually reads every archive and audits the saved receipts. `measure-cpu` runs one process at a time with warm resident weights. Keep this machine free of competing jobs during that step. The clock excludes synthesis and disk reads. Individual files and timed pairs resume from separate validated receipts. Use `make status` to check for active locks before retrying a step.
* `results` recomputes the complete paired estimates, intervals, decision, subset, depth, switch and CPU analyses for this new run. Compare with the original in `publicacion/resultados/tables`. Timing is inherently machine-dependent. Terminal tensor and deployed-model digests can be compared in the two `training.csv` files. A fresh evaluation hash also reflects local binary identity, fitted metadata, elapsed times and timestamp.

If the default Python package installer cannot retrieve a version-pinned dependency, keep the exact error and environment. A nearby release is a protocol change. The default reader configuration uses C++17, disabled floating-point contraction and a common reader interface. The [original runtime inventory](publicacion/resultados/environment.json), [pinned model files](publicacion/protocolo/frozen-codecs.json) and [Python locks](laboratorio/pareto/locks/) identify the study machine and stack.

After `fit-models`, `make compare-run` reads the regenerated containers and exported predictors. It checks source rosters, 2,769 fixed representations, all training conditions and the 48 deployed file digests against the new run's records. It then reports how many final tensors and deployments match the original, plus the largest absolute change in terminal development loss. This check uses no test scores. The report is `salidas/pareto/within/comparison.json`. Timing differences are expected. If the training conditions differ, the check fails. If only terminal parameters differ, the report preserves those differences. Do not choose a run by its effect size.

The [EC6X replay instructions](publicacion/EC6X.md) describe a distinct branch from the same `make make-indexes` step. They also specify which checks are available without any private weights.

## 5. Playback on the four collections

After the [EC6X archive replay](publicacion/EC6X.md), run the commands below on the same workstation, using the same output root. Keep competing workloads off the machine. Both programs start from complete resident files. Both include waveform synthesis. Model initialization, loading and external validation are outside the timers.

```sh
make playback-prepare
make playback-preflight
make playback-measure
make playback-status
make playback-export
make playback-analyze
```

The first command reconstructs the historical LM archives and the development warm-up on authorized inputs if absent. It can take hours. Preflight requires 732 matching files plus the pinned weights and reference source. Measurement runs one paired process at a time. It saves a receipt after each pair, checks existing receipts, and warms both routes again on a restart. Resume with the same measurement command. A different machine or executable requires a fresh working directory. On a restricted Mac, `CPU_LABEL` can supply the verified chip name when the OS query is unavailable. Changing the protocol or benchmark invalidates the plan hash.

Expect 366 first-pass pairs and 96 repeated pairs. Export writes to `salidas/pareto/within/pareto3/export`, separate from the shipped observations. `playback-analyze` builds new summaries, an independent check, a local `REPORT.md` and a separate `index.html` there. The portable local page uses that run's measurements. The local report links back to the checked-out plans, manifests and instructions using relative paths.

For a clean replay, use the source preparation and archive steps in Section 4. An isolated analysis of the shipped [timings](pareto/results/timings.csv) only needs `make playback-stats`. No command can recover the underlying audio from these timing rows. See the [fixed schedule and decision rules](pareto/protocol.md) and [implementation](pareto/benchmark.py).

## 6. Paired source conversion

P2 reuses 20 of the 62 Pueblo Nuevo excerpts. It holds the two EnCodec systems fixed and varies their input before neural encoding. The [earlier SpectroStream pilot](08_formatos/README.md) uses the same paired inputs and a separate matched-predictor comparison. No blocSonic or Jamendo track was converted in P2. Do not add P2 to the validation totals.

### Without music or weights

```sh
make mp3-audit
make mp3-stats
```

The first command requires only Python 3.12. It checks the [plan](pareto/mp3/plan.json), source manifest, 40 source conditions, hash links to Table 13, playback order, clock receipts, 160 timed reconstructions, summary and manuscript inputs. It checks the [earlier 1,360 pilot events](08_formatos/resultados/archivos.csv), the paired seeds and the 49 combinations in its summaries. The tests alter temporary copies to check that the audit rejects missing, mismatched or reordered readings. Hash comparisons cannot regenerate absent audio.

The second command uses the pinned NumPy environment. It recomputes 50,000 paired draws on the 18 linked performer groups and separately the 20 recording IDs. The [independent implementation](pareto/mp3_crosscheck.py) uses group multiplicities, its own quantile interpolation and exact rational arithmetic for point estimates. See [protocol.md](pareto/mp3/protocol.md) for the estimator and timing order. Differences use full precision.

Run `make mp3-rebuild` to write the reference tables, manuscript input, report and README excerpt to `salidas/pareto/within/mp3-duo/recomputed` from the raw observations. The output copies use publication-relative links. `make mp3-audit` compares the shipped files and verifies the [generated manuscript data](publicacion/resultados/formats/paired.json) against those records. [paired.csv](pareto/mp3/paired.csv) contains both comparisons side by side. SpectroStream columns marked `mean_bytes` average the eight archive sizes per track. DuoRVQ files use one frozen bundle.

### Try it on a local recording

The input-only check needs the EnCodec Python environment and FFmpeg with libmp3lame. It does not need any weights. Use at least six seconds of stereo WAV or FLAC at 44.1 or 48 kHz. Without an input the check uses 18 seconds of deterministic tones and filtered noise. Source files remain unchanged.

```sh
make compare-env
make mp3-input
make mp3-lossless-check
make mp3-input AUDIO="/absolute/path/to/stereo.flac"
# After obtaining the exact weights as described in Sections 3 and 4
make mp3-own
make mp3-own AUDIO="/absolute/path/to/stereo.wav"
```

`mp3-lossless-check` generates WAV and FLAC fixtures from the same integer samples at both rates. It verifies their equality before and after the MP3 path, with no network or learned predictors. When making your own control, quantize to a common integer signal once. Independently writing floating point to two 16-bit files can introduce different rounding.

`mp3-input` and `mp3-own` keep up to 180 central whole seconds, use a single MP3 conversion at 320 kb/s and check duration, alignment, gain and both PCM hashes. A silent or atypical source can fail the alignment threshold. The full `mp3-own` command additionally runs both systems in a new worker for each version and checks the fixed file, indices, scale words and synthesized output. It reports a descriptive change in percentage points, with no timing claim or contribution to the study.

### With authorized sources and the frozen predictors

Work from the main checkout using the same output root as Section 4. Retain both original editions where supplied. The required material includes 20 primary excerpts and the 16 matching secondary WAVs in `$PARETO_OUT/within/source`, the warm-up development recording or its stored archives, the original EnCodec code and weights, the frozen EC6X bundle and C++17 reader. Use a clean work directory for a new replay. Machine, library and executable digests are checked on resume. For the exact [reference stack](pareto/mp3/environment.json) we used FFmpeg 9.1 with libmp3lame, libsndfile 1.2.2, SoundFile 0.14.0 and PyTorch 2.10.0. Other builds can change encoded MP3 metadata or PCM, upstream indices or synthesis. A hash mismatch stops the replay. Do not replace a failed example.

```sh
make mp3-sources                  # Reconstruct both inputs and check all pilot hashes
make mp3-measure WJOBS=2         # Build archives on each input and verify exact decoding
make mp3-status                   # Check progress without starting or replacing work
make mp3-export
make mp3-clock                    # Two serial passes. Avoid concurrent inference or benchmarks.
make mp3-clock-export
make mp3-analyze
```

Both measurement commands verify existing receipts and resume interrupted work. The clock includes synthesis, with both predictors and the shared model resident. Input transcoding, file I/O, weight loading and waveform checks are outside the clock. Exports go to `salidas/pareto/within/mp3-duo/export` by default. The working directory, encoded streams and receipts stay separate from [the shipped evidence](pareto/mp3/). Only the complete reports and allowed measurements belong in a research copy.

With all 923 original sources from the four collections, `make mp3-probe` reruns FFprobe and SHA-256 over every distinct cohort entry and checks the [distribution manifest](08_formatos/resultados/delivered.csv). It cannot infer upstream mixing or encoding history. With the original two WF1 environments, frozen models, source editions and token streams, `make ss-format` replays the [earlier pilot](08_formatos/README.md), including its small training experiment, in its own work area. Neither step is necessary for statistical replication. Review the [terms and credits](publicacion/data-rights.md) before obtaining recordings. No command publishes data.

## 7. Map of the evidence

| Question | Primary evidence |
|---|---|
| What was fixed? | [Analysis](publicacion/protocolo/analysis.md), [training](publicacion/protocolo/entrenamiento.md), [sampling](publicacion/protocolo/collection.md), [additional label](publicacion/protocolo/transfer.md), [final seal](publicacion/protocolo/evaluation.json) |
| Which files were eligible? | [Cohorts and fixed representation hashes](publicacion/resultados/cohorts/), [Pueblo Nuevo](publicacion/resultados/external/), [blocSonic](publicacion/resultados/transfer/) |
| Did the fits match? | [Recipes](publicacion/protocolo/ajuste/), [48 deployments](publicacion/resultados/training.csv), [monitoring](publicacion/resultados/history.csv), [graph checks](publicacion/resultados/graph.csv) |
| Were all codes read back? | [Development tests](publicacion/resultados/conformance.csv), [reference decoder checks](publicacion/resultados/independent.csv), [individual measurements](publicacion/resultados/primary/) |
| Can results be reconstructed? | [Main estimates](publicacion/resultados/tables/main.csv), [decision](publicacion/resultados/tables/decision.json), [direct verification](publicacion/resultados/direct-audit.json), [all tables](publicacion/resultados/tables/) |
| Does the EC6X saving transfer? | [Complete pairs](publicacion/resultados/ec6x/pairs.csv), [estimates](publicacion/resultados/ec6x/summary.csv), [sensitivity](publicacion/resultados/ec6x/sensitivity.csv), [separate decision](publicacion/resultados/ec6x/decision.json) and [fitting provenance](publicacion/resultados/ec6x/provenance.json) |
| How does the released LM compare on all three costs? | [P1 report](pareto/results/REPORT.md), [clock readings](pareto/results/timings.csv), [bounds](pareto/results/summary.csv), [checks](pareto/results/robustness.csv), [inventory](pareto/results/models.json) and [joint decision](pareto/results/decision.json) |
| Did MP3 change the advantage on the same excerpts? | [Plan](pareto/mp3/protocol.md), [events](pareto/mp3/files.csv), [side-by-side results](pareto/mp3/paired.csv), [DuoRVQ tracks](pareto/mp3/tracks.csv), [clocks](pareto/mp3/clocks.csv), [intervals](pareto/mp3/estimates.json) and [paper input](publicacion/resultados/formats/paired.json) |
| What happened in SpectroStream? | [Pilot and controls](08_formatos/README.md), [per-track contrasts](08_formatos/resultados/por_tema.csv), [post-hoc groups](08_formatos/resultados/by_initial_sign.csv), [small fits](08_formatos/resultados/ajustes.csv) and [all comparisons](08_formatos/resultados/resumen.csv) |
| Which comparison gave 12.66%? | [Earlier contrasts](publicacion/resultados/previo/contrasts.csv) and [different playback endpoint](publicacion/resultados/previo/playback.csv) |
| How does the reader work? | [Native kernels](publicacion/codigo/native/), [NumPy implementation](publicacion/codigo/reference_wf.py), [procedure](publicacion/codigo/evaluate.py) and [timing](publicacion/codigo/timing.py) |

In `primary` the folders `external`, `replica`, `transfer` and `historical` denote Pueblo Nuevo, reserved Jamendo, blocSonic and the original Jamendo sample. Join `files.csv` to `levels.csv` on cohort, codec, id, seed, train and route. Retain `train == route` for the primary estimand. The remaining Pueblo Nuevo rows are the switch experiment. The paired CPU logs use arm, artist ID, codec, seed and repetition (zero is the first pass). Omitted historical timings are by design.

The earlier reservation file in `06_pareto` is preserved byte-for-byte for its historical checksum. References there to unrelated exploratory projects, listening studies or prior targets are outside the paired study and some legacy links intentionally point outside this copy. The WF1 plans and the later EC6X validation protocol specify the comparisons performed here.
