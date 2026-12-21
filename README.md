# DuoRVQ

**An exact entropy recoder for EnCodec 48 kHz stereo.** DuoRVQ is the project name for the two-predictor profile **EC6X** in *When does within-frame context save bits in neural audio recoding?* The reference is Meta’s released EnCodec 0.1.1 language model with entropy coding enabled. Both systems deliver the same EnCodec indices, scales and reconstructed float32 samples. The base codec is lossy relative to the source recording.

[Paired MP3 test](pareto/mp3/REPORT.md) · [Playback results](pareto/results/REPORT.md) · [Paper · §§ 9–11](publicacion/paper.md) · [PDF](publicacion/output/pdf/within-frame.pdf) · [Supplement · S11–S15](publicacion/supplement.md) · [Reproduction guide](REPRODUCE.md) · [Terms and credits](publicacion/data-rights.md)

## Explore the comparison

Open [index.html](index.html) **locally** in a browser. The self-contained report works offline, switches between Spanish and English, and exports per-track CSVs. GitHub’s source view displays the HTML as code. Alternatively, run `make serve` and open [the local preview](http://127.0.0.1:8764). Only the report and its linked documents are served.

### Three costs at identical EnCodec reconstruction

Across **238 validation tracks**, the measured reductions were **12.58% in file bytes**, **49.29% in CPU time** and **42.84% in installed predictor bytes**. EC6X produced a smaller file and needed less CPU on 238 of 238 tracks. All three validation collections passed the joint rule.

| Collection | Tracks | File totals, LM → EC6X (B) | File saving | CPU saving | Elapsed saving |
|---|---:|---:|---:|---:|---:|
| Original Jamendo, historical | 128 | 12,038,414 → 10,297,737 | 14.46% | 50.29% | 50.29% |
| Reserved Jamendo | 127 | 12,150,750 → 10,508,315 | 13.52% | 49.25% | 49.21% |
| Pueblo Nuevo | 62 | 5,910,374 → 5,169,984 | 12.53% | 49.34% | 49.31% |
| blocSonic | 49 | 5,040,721 → 4,516,512 | 10.40% | 49.33% | 49.31% |
| **Three validation sets** | **238** | **23,101,845 → 20,194,811** | **12.58%** | **49.29%** | **49.25%** |

All excerpts last 180 seconds. On Apple M5 Max, mean validation decoding time through synthesis was **42.99 → 21.80 CPU seconds** and **43.08 → 21.86 elapsed seconds** per excerpt. Files and models were in memory, with one CPU thread. Totals exclude original Jamendo and repeats. The [P1 report](pareto/results/REPORT.md) gives intervals, order checks and repeated reads. The file-size results in [Table 13](publicacion/paper.md) predate this timing follow-up.

| Predictor accounting | Official LM | EC6X |
|---|---:|---:|
| Installed predictor file | 35,981,157 B | 20,568,304 B |
| With the same EnCodec checkpoint | 112,318,246 B | 96,905,393 B |
| Learned scalar parameters | 8,986,584 | 19,901,816 |

**The comparison depends on what ships.** EC6X uses two networks with quantized matrices and more parameters. The published LM includes 16 levels. Counting only the transformer and the four levels used at 6 kb/s gives **16,226,784 B** of FP32 tensors, less than EC6X. That estimate is hypothetical. The [inventory](pareto/results/models.json) records all tensor shapes.

**This is a pairwise result.** The EC6X reader uses C++ and the reference uses Python/PyTorch. On the [earlier 12-track subset](publicacion/supplement.md#s11-earlier-controls-and-system-validation), a local integer port had a lower CPU median than EC6X (12.51 vs 21.34 s) and smaller weights, with larger files on average. The evidence cannot establish a global Pareto frontier or isolate the effect of within-frame context. The primary matched study, **WF1**, tests that mechanism separately across EnCodec, SpectroStream and MOSS Nano.

## Same music before and after MP3

**Exploratory, 20 of the 62 Pueblo Nuevo recordings.** The excerpts are reused. They do not add to the 238 validation tracks. The WF1 predictors were fitted on Jamendo MP3 at 320 kb/s. The DuoRVQ comparison includes all 20. The SpectroStream highlight is limited to the 14 that initially lost.

| Complete-file saving | Original | After MP3 | Change |
|---|---:|---:|---:|
| DuoRVQ vs released EnCodec LM (20) | +12.28% | +12.26% | -0.021 pp |
| SpectroStream, initial losses (14) | -8.45% | +4.87% | +13.32 pp |

DuoRVQ produced smaller files on **20/20 originals and 20/20 MP3 versions**. Its advantage grew on 8 tracks and fell on 12. The paired 95% interval for its change was **[-0.051, +0.008] pp** across 18 performer groups. Mean CPU time through synthesis was **51.21% lower** on originals and **50.74% lower** after MP3 than with the released LM, averaging two passes. The installed files were unchanged.

In **SpectroStream**, all 14 tracks on which Current initially lost to Past changed sign. Their pooled saving went from **-8.45% to +4.87%**. This [subgroup](08_formatos/resultados/by_initial_sign.csv) was defined after seeing the results. Each row in the table has its own reference.

MP3 changes the signal. Exact reconstruction holds within each input condition. The pilot did not include blocSonic. Its results cannot be extended to the full catalogues.

![One line per excerpt before and after MP3. The left panel compares DuoRVQ with Meta. The right panel shows only the 14 initial SpectroStream losses.](publicacion/output/figures/source.svg)

Each line follows one recording. Copper marks a loss on the original. Both vertical axes show percent saved.

[Results and timings](pareto/mp3/REPORT.md) · [Plan](pareto/mp3/protocol.md) · [Per track](pareto/mp3/paired.csv) · [SpectroStream pilot](08_formatos/README.md)

## Start here

```sh
make check      # Offline integrity, study evidence and dashboard. Python 3.12 and Make.
make playback-stats  # Recompute 50,000 paired bootstrap draws per panel and cross-check P1.
make mp3-stats       # Recompute the source-format comparison with the original pilot data.
make smoke      # Two synthetic experts, scalar and optimized C++17 readers, NumPy.
make tables     # Repeat the numerical analyses with pinned NumPy.
```

The [reproduction guide](REPRODUCE.md) covers setup, statistical checks, paper builds, training and full evaluation. `make quickstart` downloads the base codecs and runs the short matched-study test. `make compare-audio` checks a single input with an authorized or rebuilt EC6X bundle. Follow the [EC6X recipe](publicacion/EC6X.md) for the four original training stages, archive reconstruction and the official baseline. Exact retraining depends on the pinned numerical environment.

* [pareto/](pareto/) contains the portable report, model accounting, two-expert smoke test and follow-up playback tools.
* [publicacion/](publicacion/) contains the paper, supplement, fixed plans, source manifests and observations. [laboratorio/pareto/](laboratorio/pareto/) contains codec, export and training code. [06_pareto/](06_pareto/) preserves the initial partitions.
* [SHA256SUMS](SHA256SUMS) fixes the supplied file contents. All generated work stays under the ignored `salidas/` directory by default.

Private research companion. The paper is a working draft with an AI-assistance disclosure. No music, learned weights, authentication material or music-derived bitstreams are included. The code has no project-wide open-source licence assigned. See [rights and attribution](NOTICE.md) before reuse or redistribution.
