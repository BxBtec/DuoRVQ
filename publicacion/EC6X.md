# Validating EC6X against the official EnCodec language model

The question is how much space a listener would save by storing a fixed EnCodec representation with EC6X. The unit is the whole three-minute file. Both readers must deliver the same representation to EnCodec's synthesizer. The original music has already undergone lossy coding.

Read Section 9 and Table 13 of the [article](paper.md) and Section S11 of the [supplement](supplement.md). The [extension plan](protocolo/ec6x.md) and its [input hashes](protocolo/ec6x.json) are later than the results of WF1. We selected EC6X for this validation after seeing its performance on the first Jamendo sample. The original primary profile was EC6P. EnCodec's official LM is the denominator for both system comparisons. The past-only control in WF1 addresses a different question.

## What transferred

EC6X produced a smaller file for each of the 238 validation tracks. Together they occupied 20,194,811 bytes, down from 23,101,845 with the official LM. The 12.58% saving excludes the 128 original tracks and the installed predictors. The [panel estimates](resultados/ec6x/summary.csv) were 13.52% on reserved Jamendo, 12.53% on Pueblo Nuevo and 10.40% on blocSonic. The three adjusted intervals excluded zero. Only the first included the original 14.46% point estimate. The interval comparison treats that estimate as fixed. Table S16 separately shows differences that account for artist sampling in both panels. Neither calculation corrects for selecting EC6X after the first study.

## Source format and playback

Table 13 covers the original input versions. The later P1 timing study covers the same 366 recordings. In P2 we reused a subset of 20 Pueblo Nuevo recordings and added a 320 kb/s MP3 rendition of each excerpt. DuoRVQ produced smaller archives than the LM for every original and every converted version. Its pooled saving went from 12.28% to 12.26%. The paired 95% interval for the change included zero. See Section 10 and Tables 14–15 in the [paper](paper.md) and Sections S12–S15 of the [supplement](supplement.md). The separate SpectroStream pilot involved equal-size predictors with different input histories.

## What is frozen

* The [original selection record](resultados/ec6x/provenance.json) is an extract with verified recipes, hashes and file counts. The four fits shared the 525 training and 32 development inputs in the [EnCodec manifest](resultados/cohorts/fit-ec.csv). The 366 evaluation inputs are disjoint by fixed container hash. This cannot exclude overlap in pretraining of the public models.
* EC6X combines a 320-wide predictor with a second expert initialized from the released EnCodec LM. The first used seven attention blocks, a 192-frame training context and 74,000 updates, then 12,500 further updates with 384 frames. The second used a 128-wide correction learned for 30,000 updates on cached LM states. We then optimized the temporal network and correction together for 15,000 updates over two 150-frame cycles. Each stage kept its best development checkpoint. See the [fit recipes](resultados/ec6x/provenance.json), [wide predictor](../laboratorio/pareto/train.py), [cached states](../laboratorio/pareto/teacher.py), [correction](../laboratorio/pareto/correct.py), [joint training](../laboratorio/pareto/joint.py), [export](../laboratorio/pareto/export.py) and [bundle](../laboratorio/pareto/pooling.py).
* The reader interpolates logits. Each level starts with equal expert weights. An online update uses the logit difference for the just-observed symbol, its predicted mean and a running curvature term. Scheme 2 decays the curvature by one part in 1,024 per observation. The mixing coefficient stays in [0,1]. The integer implementation is in [predict.hpp](codigo/native/predict.hpp). The fixed RVQ1 policy 4519 activates compact side coding, frequency calibration, an adaptive log-linear filter and repetition votes. See [memory.hpp](codigo/native/memory.hpp) and [adapt.hpp](codigo/native/adapt.hpp). All per-track state is reconstructed by the reader. Group 0 gives one arithmetic stream for the track.
* The reference uses the released EnCodec 0.1.1 compression and decompression routines, the checkpoint for 48 kHz stereo and the official LM. The [engine manifest](resultados/ec6x/engines.json) includes the package versions, hashes of the installed Python sources, inference drivers and model identities. Both readers use four levels and 27,272 index rows per track. The official coder starts a new stream for every EnCodec segment. That framing difference contributes to the system contrast.
* Predictor sizes here are bytes in the actual installed bundle and in the published checkpoint. They include different serialization formats and numerical precision. The comparison excludes shared synthesis, runtime code and memory. The early CPU measurements in Table S15 used a 12-act subset. The later P1 and P2 measurements used serial playback through synthesis. Concurrent encoding jobs supplied no benchmark timings.

## Checking the paired evidence

From the unpacked review root, `make ec6x-audit` checks the pairing, the four fit partitions, the historical denominator, the released code identities and the recorded recovery hashes. It also runs negative tests. `make ec6x-tables` reproduces the estimates with NumPy and checks them using a second implementation based on cluster multiplicities. Both checks are also included in `make audit` and `make tables`. They use only the records plus the indicated software. They do not independently decode private archives.

| File | What can be checked |
|---|---|
| [Original 128 pairs](resultados/ec6x/history.csv) | Earlier file hashes, sizes and CPU readings on the common timed subset. |
| [All 366 pairs](resultados/ec6x/pairs.csv) | One row per act. The last 128 rows serve as historical evidence. Validation uses only the first three panels. |
| [Panel estimates](resultados/ec6x/summary.csv) | Exact byte denominators, rate in decimal kb/s, smaller, tied and larger counts, artist intervals, leave-one-out ranges and differences from the original estimate. |
| [Sensitivity checks](resultados/ec6x/sensitivity.csv) | Removal of flagged or dual-mono cases on reserved Jamendo and joint resampling of linked performers at both labels. |
| [Decision](resultados/ec6x/decision.json) | Direction, comparison with the fixed benchmark, historical playback median and the combined validation library. |
| [Calculator](codigo/ec6x_stats.py) and [second calculation](codigo/ec6x_crosscheck.py) | Artist indexing and independent checks of denominators, intervals, decisions and byte totals. |

For example, sum `lm_bytes` and `ec6x_bytes` separately over the rows with `panel=external`. Divide their difference by the LM sum and multiply by 100. The result is the Pueblo Nuevo estimate. An unweighted mean of per-track percentages answers another question. The combined validation estimate also uses the ratio of sums. It excludes original Jamendo.

On each new recording the [Meta driver](codigo/ec6x_meta.py) regenerated the fixed file from the hashed PCM before running the official LM encoder. It recorded the symbol and scale inputs to the unmodified synthesis operation for both decompressions. The comparison checked every byte of the recovered fixed file and of the finite float32 output. The [EC6X driver](codigo/ec6x_run.py) packed the fixed file, then ran a new process with only the archive and predictor as inputs. It compared the restored bytes directly. The subsequent [private audit](codigo/ec6x_evidence.py) checked both receipts against the stored files. These production scripts retain references to private historical records. The [review replay](codigo/ec6x_replay.py) uses the exported evidence instead.

In `pairs.csv`, `reference` and `ec6x_restored` hash the original and recovered fixed containers. `lm_restored` hashes the reconstructed fixed container entering synthesis on each new LM run. It is deliberately empty on 127 historical rows where the initial LM check was waveform equality. `lm_check` distinguishes those retained results from the fresh rerun of one original control and the 238 new cases. `fixed_f32` and `lm_f32` are hashes of channel-major float32 waveforms. Hash equality supports a consistency check without redistributing the underlying recordings.

## Full replay with authorized inputs

Run the commands from the project root. Complete Section 4 of the [reproduction guide](../REPRODUCE.md) through `make make-indexes`, using the same output root throughout. Then run the following.

```sh
make ec6x-recipes
make ec6x-weights
make ec6x-lm WJOBS=2
make ec6x-fit
make ec6x-archives WJOBS=2
make ec6x-status
```

The LM step is independent of the fitted EC6X weights. It checks all 238 validation pairs on the reference side. Reproduction of EC6X requires the actual private bundle or a matching rebuild. The fit command accepts an existing authorized `salidas/pareto/models/final_pair320.rvq` only if its entire digest matches. Otherwise it copies just the pinned fitting inputs and checkpoints into `salidas/pareto/within/ec6x/refit` and replays the four original stages on MLX. A changed initialization or a different final model hash stops exact reproduction. Floating-point training may be hardware dependent. The separate rehearsal of the fitting recipes is not evidence of a second full training run.

The archive step checks the 128 historical hashes and the 238 validation hashes. An interrupted command rechecks receipts and skips complete cases. For a read-only comparison of existing replay receipts, append `OPTS=--check` to either measurement command. A review replay does not need the private positive control. Its status counter for that single historical LM case may remain at zero. No timing replication or architecture search is part of these commands. The independent location of reviewer output preserves the supplied measurements. Consult the [data and model terms](data-rights.md) before acquiring or sharing any materials.
