# DuoRVQ

**An exact entropy recoder for EnCodec 48 kHz stereo.** DuoRVQ is the project name for the two-predictor profile **EC6X** in *When does within-frame context save bits in neural audio recoding?* The reference is Meta’s released EnCodec 0.1.1 language model with entropy coding enabled. Both systems deliver the same EnCodec indices, scales and reconstructed float32 samples. The base codec is lossy relative to the source recording.

[Paper · § 9](publicacion/paper.md) · [PDF](publicacion/output/pdf/within-frame.pdf) · [Supplement · S11](publicacion/supplement.md) · [Reproduction guide](REPRODUCE.md) · [Terms and credits](publicacion/data-rights.md)

## Explore the comparison

Open [index.html](index.html) **locally** in a browser. The self-contained report works offline, switches between Spanish and English, and exports per-track CSVs. GitHub’s source view displays the HTML as code. Alternatively, run `make serve` and open [the local preview](http://127.0.0.1:8764). Only the report and its linked documents are served.

### File size at identical reconstruction

| Collection | Excerpts | Official LM · bytes | EC6X · bytes | Reduction |
|---|---:|---:|---:|---:|
| Original Jamendo, historical | 128 | 12,038,414 | 10,297,737 | 14.46% |
| Reserved Jamendo | 127 | 12,150,750 | 10,508,315 | 13.52% |
| Pueblo Nuevo | 62 | 5,910,374 | 5,169,984 | 12.53% |
| blocSonic | 49 | 5,040,721 | 4,516,512 | 10.40% |
| **Three validation collections** | **238** | **23,101,845** | **20,194,811** | **12.58%** |

Each file contains the central 180 seconds of one recording. EC6X used fewer bytes on all 238 validation tracks. The aggregate reduction is the difference in total bytes divided by the official LM total. Original Jamendo and model weights are excluded. The [paired rows](publicacion/resultados/ec6x/pairs.csv), [intervals](publicacion/resultados/ec6x/summary.csv) and [selection history](publicacion/EC6X.md) document the separate system comparison.

### Playback and weights

In the earlier [12-track playback benchmark](publicacion/supplement.md#s11-earlier-controls-and-system-validation), medians for a three-minute track were **37.28 s** of process CPU for the official LM and **21.34 s** for EC6X, down **42.75%**. This includes synthesis, with one thread, warm models and files already in memory. All 12 paired tracks were smaller and faster. The [full-panel follow-up](pareto/protocol.md) is separate from this historical result.

| Predictor accounting | Official LM | EC6X |
|---|---:|---:|
| Installed predictor file | 35,981,157 B | 20,568,304 B |
| Including the same EnCodec checkpoint | 112,318,246 B | 96,905,393 B |
| Learned scalar parameters | 8,986,584 | 19,901,816 |

EC6X uses **42.84% fewer installed predictor bytes**. Its two networks have more parameters, with quantized matrices. The published LM supports 16 levels. Counting only the transformer and four active heads at 6 kb/s gives a hypothetical FP32 tensor payload of **16,226,784 B**. That narrower budget is smaller than EC6X. The [inventory](pareto/results/models.json) lists all LM tensor shapes and both deployed experts.

These comparisons concern the released implementation and measured hardware. A native C++ reader and a Python/PyTorch reference have different implementation costs. A pairwise win neither establishes a global Pareto frontier nor isolates the benefit of current-frame conditioning. The primary matched study, **WF1**, separately tests that mechanism across EnCodec, SpectroStream and MOSS Nano.

## Start here

```sh
make check      # Offline integrity, study evidence and dashboard. Python 3.12 and Make.
make smoke      # Two synthetic experts, scalar and optimized C++17 readers, NumPy.
make tables     # Repeat the numerical analyses with pinned NumPy.
```

The [reproduction guide](REPRODUCE.md) covers setup, statistical checks, paper builds, training and full evaluation. `make quickstart` downloads the base codecs and runs the short matched-study test, **not** the EC6X fit. Follow the [EC6X recipe](publicacion/EC6X.md) for the four original training stages, archive reconstruction and the official baseline. Exact retraining depends on the pinned numerical environment.

* [pareto/](pareto/) contains the portable report, model accounting, two-expert smoke test and follow-up playback tools.
* [publicacion/](publicacion/) contains the paper, supplement, fixed plans, source manifests and observations. [laboratorio/pareto/](laboratorio/pareto/) contains codec, export and training code. [06_pareto/](06_pareto/) preserves the initial partitions.
* [SHA256SUMS](SHA256SUMS) fixes the supplied file contents. All generated work stays under the ignored `salidas/` directory by default.

Private research companion. The paper is a working draft with an AI-assistance disclosure. No music, learned weights, authentication material or music-derived bitstreams are included. The code has no project-wide open-source licence assigned. See [rights and attribution](NOTICE.md) before reuse or redistribution.
