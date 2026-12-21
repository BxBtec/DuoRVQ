# When does within-frame context save bits in neural audio recoding?

Research manuscript for private review · December 2026

## Abstract

Can previously decoded indices in a frame reduce storage at fixed model capacity? We trained eight predictor pairs for each of three frozen stereo codecs on Jamendo MP3 at 320 kb/s. One branch used lower levels of the current frame, the other the same levels one frame earlier. All 20,544 archives restored the indices and side data. For 62 Pueblo Nuevo recordings delivered as FLAC or WAV, files using the current frame were 5.12% smaller for EnCodec, 7.67% larger for SpectroStream and 7.81% smaller for MOSS Nano. All three adjusted 98⅓% intervals excluded zero. The reversal for SpectroStream contradicted the prediction of savings for all three codecs. SpectroStream files were 5.10% smaller on 127 reserved Jamendo MP3s and 8.42% larger on 49 blocSonic FLACs. After a 320 kb/s MP3 round trip on 20 Pueblo Nuevo recordings, SpectroStream savings moved from −5.07% to +5.22% at fixed weights. In 14,880 timed reads, first-pass ratios of processor time ranged from 0.9976 to 1.0022. Each 95% interval from resampling artists and seeds included one. Separately, DuoRVQ (EC6X) saved 14.46% against Meta’s EnCodec language model on original Jamendo and 12.58% over 238 validation files with identical EnCodec output. On the same 20 paired excerpts, its saving changed from 12.28% to 12.26% after MP3 (−0.021 percentage points, paired 95% interval [−0.051, +0.008]).

**Figure 1. Complete-file savings by collection and codec**

![Complete-file savings by collection and codec](output/figures/main.svg)

Tables 4 and 6 provide the estimates and intervals. Each sample is analyzed separately.

Each row uses the same eight seed pairs per codec. Positive values mean smaller files with Current. Whiskers show pointwise 95% intervals resampling acts and seeds. Only Pueblo Nuevo determines the primary decision, with adjusted intervals in Table 4. Original Jamendo is exploratory.

## What is gained by reading in order?

Suppose a music library already stores the indices produced by a neural codec. A better probability model can shrink the files while preserving every index the audio decoder will receive. One source of predictability is the order of indices within a frame. A model that predicts all indices in parallel from earlier frames forgoes this information [[1](https://arxiv.org/abs/2210.13438)]. Using it requires the reader to wait for earlier indices in each frame.

We compare the ordered prefix with a past-only shortcut at equal capacity in the same serial reader (Figure 1). We also test a complete EnCodec storage system against the published implementation. Its total saving cannot identify the contribution of any one component.

## 1. What an ordered prefix can tell us

### The closest precedents

In residual vector quantization, successive codebooks refine a latent vector [[2](https://arxiv.org/abs/2107.03312)]. The residual can depend on earlier choices. EnCodec sums the previous frame's embeddings and predicts all current levels in parallel for speed (Sec. 3.3 in [[1](https://arxiv.org/abs/2210.13438)], implementation in [[3](https://pypi.org/project/encodec/0.1.1/)]).

LMCodec already entropy-codes coarse SoundStream tokens using earlier levels of the current frame and the past (Eq. 1 in [[4](https://arxiv.org/pdf/2303.12984#page=2)]). Its receiver generates the fine tokens. SoundSpring couples coding to packet-loss recovery [[5](https://arxiv.org/pdf/2501.12696#page=5)]. It entropy-models only fine tokens, conditioning on coarse tokens and, for some slices, on key slices. Tokens in one slice are modeled in parallel. Here we entropy-code every selected level and require exact recovery of the complete sequence.

Hemimy exploits predictable continuations of repeated scalar grids, stores exceptions, and selects a coding mode per file [[6](https://arxiv.org/abs/2610.20471)]. That study measures complete files, including gains from changing the temporal context for first indices. We compare fixed routing rules in vector quantizers without file-wise selection. BAMU and UniAdapt allocate a variable prefix of refinements under a bit budget [[7](https://arxiv.org/abs/2608.08432), [8](https://arxiv.org/abs/2609.34337)]. Our question holds the depth and every index fixed.

Related architectures appear in generation. The RQ-Transformer builds a depth input from the sum of preceding code embeddings at one image location [[9](https://openaccess.thecvf.com/content/CVPR2022/papers/Lee_Autoregressive_Image_Generation_Using_Residual_Quantization_CVPR_2022_paper.pdf#page=5)]. MusicGen explores schedules for generating codebooks [[10](https://arxiv.org/abs/2306.05284)]. Moshi separates a temporal network from a smaller depth transformer [[11](https://arxiv.org/pdf/2410.00037#page=13)]. We study a level-specific affine projection of the sum. Our contribution is a controlled measurement across three representations with a matched temporal branch, multiple seeds and complete-file verification.

### What is identifiable

Let $X=(X_1,\ldots,X_K)$ denote a frame and $H$ its past. Use Shannon entropies and mutual information with logarithms to base two. A predictor that treats the levels as conditionally independent given $H$ and an ordered chain predictor can have different ideal limits. Their difference, in bits, is conditional total correlation [[12](https://doi.org/10.1147/rd.41.0066)].

$$
\mathcal{T}(X\mid H)=\sum_{j=1}^K H_2(X_j\mid H)-H_2(X\mid H)
=\sum_{j=2}^K I_2(X_j;X_{<j}\mid H).
$$

For actual coding distributions let $L_P,L_C$ be expected negative log probabilities for the past and current branches. Let $D_P$ sum the expected conditional divergences from the true marginal given $H$ to each past prediction. Define $D_C$ similarly using the true conditionals given $(H,X_{<j})$. The cross-entropy identity gives

$$
L_P-L_C=\mathcal{T}(X\mid H)+D_P-D_C.
$$

A compressed summary of a prefix can lose information. Approximation and optimization error can enlarge, erase or reverse the advantage. The measured difference also includes finite-precision coding, termination and padding. Even a consistent saving therefore cannot identify the amount of conditional information in the source.

Our primary comparison measures the difference in bytes after retraining with the same budget. A second test switches the input at fixed weights to check whether each predictor uses its trained route.

## 2. Two matched branches

At each frame $t$, both models sum learned embeddings $e_i(x_{t-1,i})$ of all levels of the preceding frame. A causal temporal network processes that input once, with a learned start vector at the first frame. A separate projection in each level's head supplies a second input. Only its time index changes across arms (Figure 2).

**Figure 2. Predicting the third index of a four-level frame**

![Predicting the third index of a four-level frame](output/figures/routing.svg)

For level 3, P uses levels 1 and 2 of frame t − 1. C uses levels 1 and 2 of frame t. Both use the same temporal architecture.

Colored cells enter the auxiliary projection. All four previous indices feed the temporal path in both arms. The target and unread symbols cannot affect the prediction.

For one-based level $j>1$ after the initial frame, the past (P) and current (C) inputs to the auxiliary projection are

$$
u^P_{t,j}=\sum_{i<j} e_i(x_{t-1,i}),\qquad
u^C_{t,j}=\sum_{i<j} e_i(x_{t,i}).
$$

At level 1 both receive the undropped sum of the entire previous frame, keeping that projection active. At the first frame all auxiliary inputs are zero. Each head adds its projected input to an affine map of the temporal state, applies level-specific residual blocks and predicts 1,024 logits. The two branches use the same reader, which updates prefix buffers after each symbol. The control can exploit level order in the past, including a shortcut around the temporal network.

**Table 1. Model size and training budget per arm and seed**

| Codec | Width | Attn. | Depth | Batch × length | Updates | Parameters | Bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EnCodec | 128 | 5 | 2 | 16 × 128 | 40,000 | 2,635,264 | 2,747,926 |
| SpectroStream | 128 | 5 | 1 | 12 × 96 | 22,000 | 5,268,480 | 5,496,342 |
| MOSS Nano | 96 | 4 | 1 | 12 × 96 | 18,000 | 4,537,504 | 4,797,334 |

Attn. counts temporal attention blocks. Depth counts residual blocks per level. Bytes cover one installed predictor, including its header and scales. Each row applies to both routes.

### Matching the optimization

We initialized embeddings and output weights from a common projection of each codec's codebooks. A temporal residual stack precedes causal attention with linear distance biases [[13](https://arxiv.org/abs/2108.12409)]. Within each row of Table 1, both arms use the same dropout, context, training crops and optimizer schedule. We minimized mean cross-entropy over all levels with AdamW [[14](https://arxiv.org/abs/1711.05101)] and gradient clipping. We reset state at training crop boundaries and once per archive at evaluation.

Within each of eight seed pairs per codec, we checked hashes of the initial tensors, crop offsets, validation probes and random states at monitoring steps. We rotated codec order and alternated branch order. Each run supplied its terminal weights regardless of validation performance. Each trained predictor can change its use of the backbone. In particular, the level-1 distributions may differ after retraining even though their inputs obey the same rule.

## 3. Music, exclusions and independence

### Fitting and development

We used the Jamendo portion of ManyMusic Stimuli with MTG-Jamendo identifiers and file hashes [[15](https://github.com/MTG/mtg-jamendo-dataset), [16](https://zenodo.org/records/17425915)]. In a pre-existing split of 525 artist IDs, artist hashes assigned 128 to an exploratory test and 32 to development. Among 532 candidate training recordings, three exact duplicate files and three single-channel files were removed. An acoustic audit also identified the same performance under two names. We quarantined the training copy. The final fit used 525 MP3 excerpts by 362 artists (26.25 hours) and 32 separate development excerpts, all at 320 kb/s. No new evaluation recording entered fitting or stopping.

**Table 2. Four distinct evaluations with one recording per credited act**

| Sample | Role | Distribution | Acts | Hours |
| --- | --- | --- | ---: | ---: |
| Pueblo Nuevo | Primary external | 58 FLAC, 4 WAV | 62 | 3.10 |
| Jamendo reserved | Reserved replication | MP3, 320 kb/s | 127 | 6.35 |
| blocSonic | Additional replication | 49 FLAC | 49 | 2.45 |
| Jamendo original | Exploratory bridge | MP3, 320 kb/s | 128 | 6.40 |

The new tests use disjoint artist keys. No cohort contributes any weight to another cohort’s estimate.

### Primary external sample

We screened the Pueblo Nuevo catalogue [[17](https://pueblonuevo.cl/catalogo/)]. Of 287 entries, 131 met the initial release, format and licence filters. We required a specific mastering credit, consistent CC BY-NC-SA terms and an original label-linked lossless edition. After checking credits and keeping the first eligible release per primary act, 65 remained. The first qualifying track in case-folded filename order had to be integer FLAC or PCM WAV at 16 bits or more, at least 44.1 kHz, with two nonidentical channels. Format, channel count and duration each eliminated one release.

Here a lossless master means a label-supplied lossless release with a documented mastering credit. Source sessions, lossy ingredients and processing history are unknown. Of 22 companion editions checked, 16 yielded identical full-track PCM, five differed and one had an ineligible floating-point format. We retained all primary recordings under the original rule.

### Replications and overlap

The reserved Jamendo sample used new artist IDs, recordings and albums from the same MP3 source. One of 128 candidates was mono. The additional label, blocSonic Originals [[18](https://blocsonic.com/releases/type/originals/1/)], yielded 52 candidates from 156 releases. Three had no track long enough. Only 28 of the 49 eligible FLAC releases had a specific mastering credit. This replication was added after the primary plan, before retrieving its audio or scoring any new panel.

We compared artist names and known aliases, source and clip digests and spectral profiles. Fifteen 12-second queries per excerpt screened for correlated passages with at least 20 seconds of overlap after alignment. Neither label crossed the exclusion threshold of 0.80. We retained one flagged Jamendo replication item under its prior rule and report a sensitivity without flagged or dual-mono recordings. Shared personnel, alternate versions and exposure during upstream codec training remain possible.

## 4. From indices to measured bytes

### Fixed representations

We took one central 180-second excerpt per act in Table 2, resampled to 48 kHz stereo, attenuated peaks above 0.88 by a constant factor and rounded to signed 16-bit samples. Each codec defined one fixed byte string per excerpt [[1](https://arxiv.org/abs/2210.13438), [19](https://arxiv.org/abs/2508.05207), [20](https://huggingface.co/google/magenta-realtime/tree/c05f8d6d608afd588469b7a8ef0929d5a1f8f6bb/savedmodels/ssv2_48k_stereo), [21](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/tree/ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae)]. Both arms and all seeds used that identical string (Table 3).

**Table 3. Reference containers for a three-minute excerpt**

| Codec | Format | Frames/s | Levels | Rows | Indices | Bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| EnCodec | ECDC v0 | 150 nominal | 4 | 27,272 | 109,088 | 137,156 |
| SpectroStream | SS10 | 25 | 12 | 4,500 | 54,000 | 67,510 |
| MOSS Nano | MS10 | 12.5 | 16 | 2,250 | 36,000 | 45,010 |

EnCodec uses overlapping one-second packets at a 47,520-sample stride. Its row count includes repeated coverage and the last partial packet. Bytes here precede entropy recoding.

We preserved EnCodec's packet boundaries and scale words. The other two streams use local fixed-width wrappers. Every alphabet has 1,024 symbols. Each predictor export stores signed 8-bit matrix and embedding entries with integer scales. A deterministic integer reader reproduces the writer's positive symbol frequencies. One arithmetic-coded segment spans the excerpt. Both arms use a common 28-byte envelope plus compact side information. We count those bytes, payload, termination and padding. We use no per-track fitting, model selection or adaptive policy.

### Verification and cost

Each archive must regenerate the entire reference byte string in a fresh command-line process supplied only the archive and its prescribed predictor. We compare both content and SHA-256. We also test corrupted and truncated archives, wrong predictors, causal perturbations, scalar and accelerated implementations, and an independent NumPy decoder on development inputs. The supplement records the checks and the distinction between floating-point training and integer deployment.

### Inference

Write $B_{asr}$ for complete bytes for artist $a$, seed $s$ and route $r$. For each codec we compare expected total bytes under a uniformly chosen seed. The relative saving is positive when Current uses fewer bytes than Past.

$$
G=100\left(1-\frac{\sum_{a,s}B_{asC}}{\sum_{a,s}B_{asP}}\right).
$$

We resampled artist rows and seed columns independently with replacement, retaining the full Cartesian product and pairing [[22](https://doi.org/10.1214/07-AOAS122), [23](https://doi.org/10.1214/12-AOAS547)]. We used the same 50,000 draws across codecs within a sample. We report percentile intervals with seeds fixed and with both axes resampled. Only Pueblo Nuevo determines the joint claim. It requires at least 24 acts, complete paired data, exact restoration, equal active parameter counts and equal installed sizes. Each two-sided 98⅓% crossed interval must lie above zero for a directional result and above one percentage point for the stronger claim. This Bonferroni rule addresses three primary contrasts. The intervals are approximate, especially with eight seeds and nonrandom catalogue coverage.

## 5. Complete-file results

### Primary external test

Across 496 paired observations per codec, three-minute files using Current were on average 4,971.2 bytes smaller for EnCodec, 4,528.3 bytes larger for SpectroStream and 3,339.4 bytes smaller for MOSS Nano. The ratio weights acts by their Past bytes. Artist counts give one vote per act.

**Table 4. Pueblo Nuevo, complete archive bytes and paired savings**

| Codec | Past | Current | Saved | G (%) | Artist 95% | Crossed 95% | Adjusted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EnCodec | 97,167.4 | 92,196.2 | 4,971.2 | 5.12 | [4.51, 5.78] | [4.50, 5.79] | [4.36, 5.95] |
| SpectroStream | 59,048.3 | 63,576.6 | −4,528.3 | −7.67 | [−9.87, −5.57] | [−9.87, −5.57] | [−10.39, −5.10] |
| MOSS Nano | 42,760.1 | 39,420.7 | 3,339.4 | 7.81 | [7.35, 8.28] | [7.34, 8.28] | [7.24, 8.38] |

Past and Current are means per excerpt. Saved is Past minus Current. All intervals are in percent. Adjusted intervals cross artists and seeds at 98⅓% for each of the three primary tests.

**Table 5. Consistency across the primary artists and training seeds**

| Codec | W / T / L | Seeds + | Seed SD | Seed range | Omit artist | Omit seed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EnCodec | 62 / 0 / 0 | 8 | 0.147 | [4.89, 5.33] | [5.00, 5.19] | [5.09, 5.15] |
| SpectroStream | 13 / 0 / 49 | 0 | 0.145 | [−7.90, −7.48] | [−7.93, −7.19] | [−7.70, −7.64] |
| MOSS Nano | 62 / 0 / 0 | 8 | 0.067 | [7.74, 7.94] | [7.75, 7.88] | [7.79, 7.82] |

W, T and L count smaller, tied and larger files by artist after summing over seeds. Seeds + counts positive contrasts out of eight. SD is in percentage points. Ranges are percentages.

All seeds agreed on direction. Current saved bytes for every act with EnCodec and MOSS Nano. With SpectroStream, 49 of 62 acts cost more. The adjusted interval for the aggregate increase was 5.10% to 10.39%. Table 5 gives ranges after omitting each act or seed in turn.

### Replications and the original comparison

**Table 6. Complete bytes and paired savings in the three secondary samples**

| Sample | Codec | Past | Current | G (%) | Crossed 95% | Seed SD | W / T / L |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jamendo reserved | EC | 96,527 | 91,349 | 5.36 | [4.95, 5.81] | 0.182 | 127 / 0 / 0 |
|  | SS | 55,148 | 52,337 | 5.10 | [4.89, 5.31] | 0.047 | 127 / 0 / 0 |
|  | MN | 42,535 | 39,128 | 8.01 | [7.68, 8.35] | 0.054 | 127 / 0 / 0 |
| blocSonic | EC | 103,485 | 99,575 | 3.78 | [3.39, 4.18] | 0.146 | 49 / 0 / 0 |
|  | SS | 60,204 | 65,273 | −8.42 | [−10.75, −6.04] | 0.135 | 11 / 0 / 38 |
|  | MN | 42,992 | 40,014 | 6.93 | [6.39, 7.46] | 0.047 | 49 / 0 / 0 |
| Jamendo original | EC | 94,922 | 89,342 | 5.88 | [5.43, 6.36] | 0.186 | 128 / 0 / 0 |
|  | SS | 54,927 | 51,958 | 5.40 | [5.18, 5.64] | 0.050 | 128 / 0 / 0 |
|  | MN | 42,329 | 38,834 | 8.26 | [7.90, 8.62] | 0.042 | 128 / 0 / 0 |

EC, SS and MN denote EnCodec, SpectroStream and MOSS Nano. Bytes are means. Artist-only intervals, all eight estimates and leave-one-out ranges are in the supplement.

The predictors trained on Jamendo MP3 saved bytes on all three codecs on reserved MP3s. SpectroStream reversed direction on both labels’ lossless releases. One MP3 pass changed SpectroStream savings from −5.07% to +5.22% on 20 Pueblo Nuevo tracks (Table 14). Among the 14 that initially cost more, savings moved from −8.45% to +4.87% (post hoc).

## 6. Which levels account for the difference?

We summed $-\log_2 p$ over observed symbols using the coder’s integer frequencies. Positive differences in Figure 3 and Table 7 favor Current. Even at level 1, where the prefix is empty, retraining can change predictions through the shared temporal network.

**Figure 3. Ideal bits saved per index by level on Pueblo Nuevo**

![Ideal bits saved per index by level on Pueblo Nuevo](output/figures/depth.svg)

Complete values and intervals for every level are in [depth.csv](resultados/tables/depth.csv).

Bars show Past minus Current for the matched models. Whiskers give pointwise 95% crossed intervals. The scale is shared across panels. Level 1 is the first symbol read in each frame.

**Table 7. Pueblo Nuevo, ideal and realized savings**

| Codec | First level | Later levels | Ideal bits/file | Stored bits/file | Residual |
| --- | ---: | ---: | ---: | ---: | ---: |
| EnCodec | +0.0155 | +0.4809 | 39,769.57 | 39,769.85 | +0.282 |
| SpectroStream | +0.3412 | −0.7629 | −36,226.54 | −36,226.48 | +0.059 |
| MOSS Nano | +0.1295 | +0.7829 | 26,715.41 | 26,715.45 | +0.044 |

First and later levels report bits saved per index. Later levels share one denominator. The residual is stored minus ideal savings in bits per file.

Point estimates favored Current throughout EnCodec and MOSS Nano. The level-1 EnCodec interval included zero. In SpectroStream, Current saved 0.341 bits per index at level 1. Level 2 was inconclusive. Levels 3–12 all cost more. At levels 9, 11 and 12 the mean cost exceeded 10 bits, the uniform code length. This reflects prediction error. Source entropy remains unknown. Framing cancels within pairs. Ideal and stored savings differed by less than 0.3 bits per file on average.

### Holding a fitted network fixed

On Pueblo Nuevo we switched each predictor’s input (Table 8). Only the route tag and predictor identifier changed in its export. The weights, indices, coder and cost at level 1 stayed fixed.

**Table 8. Replacing a branch input at fixed weights**

| Codec | P to C (%) | Crossed 95% | C to P (%) | Crossed 95% |
| --- | ---: | ---: | ---: | ---: |
| EnCodec | +0.14 | [0.12, 0.15] | +12.60 | [11.14, 14.24] |
| SpectroStream | +0.76 | [0.69, 0.82] | +7.14 | [6.43, 7.91] |
| MOSS Nano | +0.68 | [0.57, 0.79] | +20.11 | [18.90, 21.41] |

The denominator is the archive total with the trained route. Here a positive change means the replacement costs more bytes. These are diagnostic comparisons only.

Switching Current to past inputs at fixed weights increased total bytes for all three codecs. In SpectroStream the switch cost 7.14%, yet training Past directly yielded smaller files than training Current. A switch can take a model outside its training distribution. Table 4 gives the comparison after retraining.

## 7. What the reader and the installation cost

### One-thread decoding

After warmup on development data we timed the conversion of resident archives to reference containers, including parsing and integrity checks. Loading, disk access, external comparison and waveform synthesis were excluded. Each pair ran consecutively in rotated order on one Apple M5 Max. No other study job ran during timing.

**Table 9. Reading a three-minute file from memory, one thread**

| Sample | Codec | Past (s) | Current (s) | Ratio | Crossed 95% | Wall | Repeat |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pueblo Nuevo | EC | 1.246 | 1.247 | 1.0015 | [0.9968, 1.0063] | 1.0017 | 1.0006 |
|  | SS | 0.345 | 0.345 | 1.0018 | [0.9992, 1.0043] | 1.0019 | 1.0018 |
|  | MN | 0.155 | 0.155 | 0.9980 | [0.9942, 1.0024] | 0.9984 | 0.9975 |
| Jamendo reserved | EC | 1.246 | 1.250 | 1.0013 | [0.9978, 1.0050] | 1.0013 | 0.9990 |
|  | SS | 0.344 | 0.344 | 1.0001 | [0.9983, 1.0021] | 1.0004 | 1.0000 |
|  | MN | 0.155 | 0.154 | 0.9977 | [0.9936, 1.0023] | 0.9978 | 0.9963 |
| blocSonic | EC | 1.246 | 1.248 | 1.0017 | [0.9974, 1.0061] | 1.0018 | 1.0023 |
|  | SS | 0.344 | 0.345 | 1.0022 | [0.9999, 1.0045] | 1.0020 | 1.0022 |
|  | MN | 0.155 | 0.154 | 0.9976 | [0.9929, 1.0026] | 0.9979 | 0.9974 |

Seconds are median process CPU times. Ratio and Repeat refer to aggregate CPU time. Wall is the ratio of total elapsed times. All ratios divide Current by Past.

The first-pass medians in Table 9 describe a typical read. A ratio above one means more time for Current. Intervals use crossed resampling. Repeat uses the median of three reads per cell for 12 predetermined acts per sample.

On Pueblo Nuevo, the three intervals conditional on the fitted seeds excluded one. When we also resampled seeds, all nine first-pass intervals included one. These results establish neither equal speed nor strict Pareto dominance. Both routes use one serial implementation. Scheduling and caching matter for small differences. A parallel reader might exploit the independence of the temporal model’s heads.

### Counting the predictor once

**Table 10. One predictor plus all 62 primary recordings**

| Codec | Predictor (B) | Past + model | Current + model | Files (%) | Installed (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| EnCodec | 2,747,926 | 8,772,308 | 8,464,091 | 5.12 | 3.51 |
| SpectroStream | 5,496,342 | 9,157,337 | 9,438,092 | −7.67 | −3.07 |
| MOSS Nano | 4,797,334 | 7,448,461 | 7,241,416 | 7.81 | 2.78 |

Library sizes in bytes average eight installations, one for each seed. Files excludes the predictor. Installed includes it once for the complete primary library.

In Table 10, adding one equal-sized predictor per library preserves the absolute byte difference. The relative change depends on library size. Each seed represents a separate deployment with the same base codec already installed.

With one predictor installed, the reduction for this 62-track library was 3.51% for EnCodec and 2.78% for MOSS Nano. SpectroStream still cost 3.07% more.

## 8. Robustness and earlier results

### Alternative inclusion rules

The subsets in Table 11 use the same trained models. They are descriptive and cannot change the primary decision. For the energy screen we required the 17–20 kHz band to exceed −65 dB relative to 0.1–15 kHz in the native excerpt. Frequency content is an imperfect proxy for source history. Linked groups retain one act per set of identified performers.

**Table 11. Prespecified subsets and source checks, paired saving in percent**

| Sample | Restriction | Acts | EC | SS | MN |
| --- | --- | ---: | ---: | ---: | ---: |
| Pueblo Nuevo | Matching PCM, two editions | 16 | 5.57 | −4.01 | 8.04 |
|  | No additional act IDs | 47 | 5.75 | −7.69 | 7.98 |
|  | High-band screen | 55 | 5.10 | −8.85 | 7.66 |
|  | One act per group | 54 | 5.24 | −7.97 | 8.04 |
| Jamendo reserved | Unflagged, nonidentical channels | 126 | 5.38 | 5.11 | 8.02 |
| blocSonic | Named mastering credit | 28 | 3.54 | −10.23 | 6.73 |
|  | High-band screen | 48 | 3.79 | −8.67 | 6.94 |
|  | One act per group | 36 | 3.92 | −8.48 | 7.23 |
|  | Tagged hip-hop | 24 | 3.62 | −8.68 | 5.85 |
|  | Other tags | 25 | 3.94 | −8.17 | 7.98 |
| Jamendo original | Two prior concerns removed | 126 | 5.86 | 5.41 | 8.25 |

One linked-act sensitivity for Pueblo Nuevo was specified in the release notes. The blocSonic strata use release-level metadata. Each estimate includes all eight seed pairs for the specified acts.

The SpectroStream increase persisted in all four Pueblo Nuevo subsets. It was 4.01% for the 16 identical pairs of editions and 8.85% for the 55 recordings above the high-frequency threshold. Even identical distributed copies could descend from the same lossy source. Genre tags describe releases and cannot establish a cause.

### Why the earlier comparisons answer different questions

**Table 12. Earlier observations on 128 Jamendo artists**

| Contrast | Base (B) | Other (B) | G (%) | Artist 95% | Model change (B) |
| --- | ---: | ---: | ---: | ---: | ---: |
| EnCodec | 94,928 | 89,230 | 6.00 | [5.58, 6.48] | +69,632 |
| SpectroStream | 55,304 | 52,015 | 5.95 | [5.70, 6.21] | +208,896 |
| MOSS Nano | 42,145 | 38,826 | 7.87 | [7.53, 8.23] | +159,744 |
| LM vs. EC6P | 94,050 | 82,139 | 12.66 | [11.69, 13.78] | −26,717,003 |

Mean file sizes and total file savings. The model column gives the change in installed bytes. The last row compares whole systems. The earlier intervals resample artists only, with 20,000 draws.

The first three rows of Table 12 compare a temporal predictor with a larger one that adds a prefix projection. Each comparison used a single seed and changed capacity. The last row compares EnCodec’s official language model (LM) with EC6P, the primary profile chosen before historical scoring. It changes model width, weights, framing and online adaptation. All four rows use the same 128 Jamendo artists. None enters the matched decision. Table 13 follows up EC6X, a secondary profile.

## 9. DuoRVQ versus Meta’s EnCodec language model

We call the EC6X profile DuoRVQ. On original Jamendo it saved **14.46%** against the official LM in EnCodec 0.1.1 [[3](https://pypi.org/project/encodec/0.1.1/)]. We chose this two-predictor profile for validation after seeing that result and the matched study. We fixed a separate protocol before scoring either system on the three remaining samples. Both used the same four-level, 48 kHz stereo representation at a nominal 6 kb/s.

### What changed in EC6X

EC6X pairs a predictor of width 320 with a network initialized from Meta’s LM and fine-tuned jointly with a level-specific correction. It mixes their logits separately for each level, updating the mixing weight after each symbol. Frequency calibration and repetition handling also adapt within each recording. One arithmetic stream spans the track. The official coder restarts per segment.

**Table 13. EC6X against the official EnCodec LM at fixed reconstruction**

| Collection | Acts | LM (B) | EC6X (B) | Saved (%) | Artist 95% | Adjusted 98⅓% | S / T / L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Jamendo original | 128 | 94,050 | 80,451 | 14.46 | [13.49, 15.56] | – | 128 / 0 / 0 |
| Jamendo reserved | 127 | 95,675 | 82,743 | 13.52 | [12.71, 14.38] | [12.53, 14.57] | 127 / 0 / 0 |
| Pueblo Nuevo | 62 | 95,329 | 83,387 | 12.53 | [11.24, 14.01] | [10.99, 14.36] | 62 / 0 / 0 |
| blocSonic | 49 | 102,872 | 92,174 | 10.40 | [9.55, 11.30] | [9.36, 11.53] | 49 / 0 / 0 |

Mean bytes per 180 s. Savings use the sum of LM bytes as denominator. S, T and L count smaller, tied and larger EC6X files. Only the last three samples enter the validation rule.

EC6X produced smaller files on all 238 validation tracks (Figure 4). Savings fell by 0.94 percentage points on reserved Jamendo, 1.93 on Pueblo Nuevo and 4.06 on blocSonic. All three adjusted intervals excluded zero. Only the interval for reserved Jamendo included the original 14.46% estimate. We used 20,000 paired bootstrap resamples of artists per collection and a Bonferroni correction for the three validation contrasts. Overlap does not establish equality. Table S16 accounts for uncertainty on both sides.

**Figure 4. Track-level savings against Meta’s EnCodec LM**

![Track-level savings against Meta’s EnCodec LM](output/figures/ec6x.svg)

Median per-track savings were Jamendo original 13.42%, Jamendo reserved 12.11%, Pueblo Nuevo 11.79%, blocSonic 9.68%.

Each dot represents one track. Tracks run from smallest to largest saving within each panel. The dashed line marks the original 14.46% aggregate saving. All panels share one vertical scale.

### What a library stores

For 11.9 hours of validation audio, the files shrank from 23,101,845 to 20,194,811 bytes (12.58%). The LM checkpoint occupies 35,981,157 bytes and the EC6X bundle 20,568,304. Including one copy per library gives totals of 59,083,002 and 40,763,115 bytes, respectively. Weight formats and precision differ. Each validation pair recovered the same indices and scales and yielded identical float32 audio with the shared synthesizer. Because the predictors, adaptation and framing all changed, this contrast cannot isolate the effect of the prefix.

## 10. What changes after an MP3 round trip?

The fitting material and both Jamendo samples arrived as MP3 at 320 kb/s. The labels supplied WAV or FLAC. We used all 20 Pueblo Nuevo recordings with a WAV and a lossless control, irrespective of the original result. Four had primary WAVs and 16 had matching WAV and FLAC editions.

We compared each 180 s original with the same excerpt encoded once with LAME at 320 kb/s and decoded before the neural codec. Gain, alignment and predictors stayed fixed. Each saving is 100 times one minus the ratio of total file bytes to the corresponding reference total.

**Table 14. Savings on the same excerpts before and after MP3**

| Comparison | Subset | Original (%) | MP3 (%) | Change (pp) | Wins |
| --- | --- | ---: | ---: | ---: | ---: |
| DuoRVQ / LM | All 20 | +12.28 | +12.26 | −0.021 | 20 to 20 |
| DuoRVQ / LM | 4 WAV | +11.64 | +11.66 | +0.014 | 4 to 4 |
| DuoRVQ / LM | 16 pairs | +12.44 | +12.41 | −0.029 | 16 to 16 |
| Current / Past | All 20 | −5.07 | +5.22 | +10.28 | 6 to 20 |
| Current / Past | 4 WAV | −9.32 | +5.97 | +15.30 | 1 to 4 |
| Current / Past | 16 pairs | −4.01 | +5.03 | +9.04 | 5 to 16 |

DuoRVQ uses EnCodec. Current and Past use SpectroStream with eight paired seeds. The reference follows the slash. Wins count recordings with smaller files before and after conversion. The four primary WAVs and 16 matched editions partition the same 20 tracks.

### Two comparisons on the same recordings

With fixed SpectroStream predictors, the advantage of Current increased by 10.28 percentage points. It grew on all 20 recordings and changed from a loss to a saving on 14. DuoRVQ beat the LM on every track in both conditions. Savings moved from 12.28% to 12.26%, a change of −0.021 points (paired 95% interval [−0.051, +0.008] across 18 performer groups). It gained ground on 8 recordings and lost ground on 12. Both totals grew slightly after MP3, by 0.07% for the LM and 0.09% for DuoRVQ.

The paired interval includes zero. We found no evidence that MP3 widens DuoRVQ’s lead and did not test equivalence. The SpectroStream pilot preceded this follow-up (P2). Both reuse 20 tracks and leave the primary decision intact. We did not transcode blocSonic. The MP3 step changes the audio. Exactness refers to decoding the same neural representation within each input condition.

**Figure 5. Each recording before and after an MP3 round trip**

![Each recording before and after an MP3 round trip](output/figures/source.svg)

For DuoRVQ, the largest absolute shift was 0.220 percentage points. For SpectroStream, 14 of the 20 lines cross zero from below.

Each line joins the two savings for one recording. Copper marks an initial loss. Both plots use the same vertical scale. Some lines overlap. Table S19 lists all paired values.

## 11. Does DuoRVQ reduce all three costs?

The matched study held the reader fixed. We timed both systems through synthesis on one Apple M5 Max thread across four collections (P1) and in the paired MP3 trial (P2). Files and models were resident. We excluded loading, output checks and MP3 conversion.

**Table 15. DuoRVQ and the released EnCodec LM through waveform synthesis**

| Input | n | LM (B) | DuoRVQ (B) | LM (s) | DuoRVQ (s) | CPU saved (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P1 validation | 238 | 23,101,845 | 20,194,811 | 42.99 | 21.80 | 49.29 |
| P2 original | 20 | 1,885,215 | 1,653,637 | 45.42 | 22.16 | 51.21 |
| P2 MP3 | 20 | 1,886,464 | 1,655,123 | 45.14 | 22.24 | 50.74 |

Bytes are totals. Seconds are mean process CPU time per three-minute excerpt on one thread. P1 uses the first pass. P2 averages two passes on 20 of those recordings.

P1 measured a 49.29% CPU reduction across the 238 validation tracks. The quantized bundle occupied 42.84% fewer bytes than the released 16-level LM. Mean elapsed time fell from 43.08 to 21.86 s per validation track. In P2, DuoRVQ used 51.21% less CPU time on the originals and 50.74% less after MP3 (Table S21).

### Uncertainty across recordings

P1 measured 366 tracks and repeated 12 per collection twice. We used the first pass and 50,000 paired artist resamples per collection. Bonferroni intervals for the six validation estimates use quantiles 1/240 and 239/240. The joint rule also required a smaller installed predictor and exact decoding.

**Table 16. Reductions against the released EnCodec LM by collection**

| Collection | n | File (%) | Adjusted (%) | CPU (%) | Adjusted (%) | Elapsed (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jamendo original | 128 | 14.46 | – | 50.29 | – | 50.29 |
| Jamendo reserved | 127 | 13.52 | [12.46, 14.68] | 49.25 | [48.79, 49.83] | 49.21 |
| Pueblo Nuevo | 62 | 12.53 | [10.84, 14.58] | 49.34 | [48.74, 50.05] | 49.31 |
| blocSonic | 49 | 10.40 | [9.27, 11.62] | 49.33 | [48.67, 50.20] | 49.31 |

First-pass P1 estimates. Each interval follows its point estimate. The six adjusted intervals cover two costs in three validation samples. Original Jamendo and elapsed time are descriptive.

All six lower limits exceeded zero. DuoRVQ took fewer bytes and less CPU time on every one of the 238 validation tracks. The smaller installed predictor satisfied the third condition. All 924 timed outputs matched the fixed waveform in P1.

### What the comparison covers

Including the shared EnCodec checkpoint changes the installed totals to 112,318,246 and 96,905,393 bytes, a reduction of 13.72%. The LM transformer and four active levels use 16,226,784 bytes of FP32 tensors, less than DuoRVQ. We did not install or time a trimmed LM.

DuoRVQ has more parameters. It uses native integer code while the official LM runs through Python and PyTorch. A local integer port used less CPU on a 12-track subset with larger files on average (Table S15). Our comparison covers two implementations on this machine. It cannot establish a global Pareto frontier.

## 12. Interpretation and limits

A test confined to Jamendo would have favored Current for every codec and every seed. Both external catalogues overturned that recommendation for SpectroStream. Its later levels saved 0.443 bits per index on reserved Jamendo and cost an extra 0.763 on Pueblo Nuevo and 0.845 on blocSonic.

### Scope of generalization

The main sample uses one fixed excerpt per act. Our artist and signal checks may miss shared performers, samples and alternate versions. Repertoire, production and source format vary by catalogue.

### How much can input format explain?

Current beat Past on all 20 MP3 versions in SpectroStream. WAV and FLAC gave identical PCM in our controls. An MP3 pass changed the input to both codecs. It cannot tell us how a release was produced, why the full catalogues differed or whether listeners would hear the change.

In smaller fits, moving from MP3 to WAV training reduced Current bytes by 4.27% on eight lossless test recordings. Past still used fewer bytes (Table S18). The trial used fewer updates and much less music. Neither EnCodec system was retrained.

### Other limits

Eight seeds limit inference on training variability. Crossed intervals can be conservative and omit architecture search. Different baselines, level orders or budgets could change the result.

Three-minute excerpts amortize overhead. We did not test short files, random access, packet loss, live deadlines, parallel decoding or perceptual quality.

### Evidence and reproducibility

All 20,544 separate archive reads reproduced the reference containers. The independent decoder agreed on 256,000 full distributions on development excerpts. The review kit includes code, measurements, exclusions and versions. Its hashes lack an independent timestamp. Full reproduction requires authorized music and weights. The short test accepts generated or local audio.

### Conclusion

Current saved bytes on every panel with EnCodec and MOSS Nano. SpectroStream cost more on the original lossless releases from both labels. On 20 Pueblo Nuevo tracks the MP3 step reversed SpectroStream’s result (−5.07% to +5.22%). DuoRVQ’s advantage over Meta’s LM changed little (12.28% to 12.26%). EC6X saved 10.40% to 13.52% against the released EnCodec LM across the three validation samples. Its advantage combines several changes to the storage system.

### Acknowledgments

OpenAI ChatGPT contributed to the exploratory work. OpenAI Codex assisted with the study design, source review, implementation, execution and analysis, and drafted the text, figures and tables throughout this manuscript and supplement. This private draft awaits human review.

## References

1. Alexandre Défossez, Jade Copet, Gabriel Synnaeve and Yossi Adi (2022). [High Fidelity Neural Audio Compression.](https://arxiv.org/abs/2210.13438) arXiv:2210.13438.
2. Neil Zeghidour et al. (2021). [SoundStream: An End-to-End Neural Audio Codec.](https://arxiv.org/abs/2107.03312) arXiv:2107.03312.
3. Meta AI (2022). [EnCodec implementation, model and compression routines.](https://pypi.org/project/encodec/0.1.1/) Software, release 0.1.1.
4. Teerapat Jenrungrot et al. (2023). [LMCodec: A Low Bitrate Speech Codec With Causal Transformer Models.](https://arxiv.org/pdf/2303.12984#page=2) IEEE ICASSP, Sec. 2.2.1, Eq. 1.
5. Shengshi Yao et al. (2025). [SoundSpring: Loss-Resilient Audio Transceiver with Dual-Functional Masked Language Modeling.](https://arxiv.org/pdf/2501.12696#page=5) IEEE Journal on Selected Areas in Communications, preprint p. 5.
6. Youssef Hemimy (2026). [Quantizer Redundancy and Exact Index Recoding in a Frozen Neural Audio Codec.](https://arxiv.org/abs/2610.20471) arXiv:2610.20471.
7. Mingyu Zhao et al. (2026). [BAMU: Bitstream-Aware Marginal-Utility Allocation for Frozen Pretrained Neural Speech Codecs.](https://arxiv.org/abs/2608.08432) arXiv:2608.08432.
8. Mingyu Zhao, Jinchao Zhang and Zhiyong Wu (2026). [Audio Tokens as a Budgeted Resource: Marginal-Utility Allocation for Scalable Audio Representations.](https://arxiv.org/abs/2609.34337) arXiv:2609.34337.
9. Doyup Lee et al. (2022). [Autoregressive Image Generation Using Residual Quantization.](https://openaccess.thecvf.com/content/CVPR2022/papers/Lee_Autoregressive_Image_Generation_Using_Residual_Quantization_CVPR_2022_paper.pdf#page=5) IEEE/CVF Conference on Computer Vision and Pattern Recognition, Sec. 3.2.
10. Jade Copet et al. (2023). [Simple and Controllable Music Generation.](https://arxiv.org/abs/2306.05284) Advances in Neural Information Processing Systems.
11. Alexandre Défossez et al. (2024). [Moshi: a speech-text foundation model for real-time dialogue.](https://arxiv.org/pdf/2410.00037#page=13) arXiv:2410.00037, Sec. 3.4.
12. Satosi Watanabe (1960). [Information Theoretical Analysis of Multivariate Correlation.](https://doi.org/10.1147/rd.41.0066) IBM Journal of Research and Development 4(1), 66–82.
13. Ofir Press, Noah A. Smith and Mike Lewis (2022). [Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation.](https://arxiv.org/abs/2108.12409) arXiv:2108.12409v2.
14. Ilya Loshchilov and Frank Hutter (2019). [Decoupled Weight Decay Regularization.](https://arxiv.org/abs/1711.05101) International Conference on Learning Representations.
15. Dmitry Bogdanov et al. (2019). [The MTG-Jamendo Dataset for Automatic Music Tagging.](https://github.com/MTG/mtg-jamendo-dataset) Machine Learning for Music Discovery Workshop at ICML.
16. Seung-Goo Kim et al. (2025). [ManyMusic: An Open-access Music Audio Dataset for Human Experiments on Musical Emotions.](https://zenodo.org/records/17425915) HCMIR, stimuli at Zenodo 17425915.
17. Pueblo Nuevo Netlabel (2026). [Catálogo.](https://pueblonuevo.cl/catalogo/) Label catalogue, snapshot of 20 December.
18. blocSonic (2026). [Originals.](https://blocsonic.com/releases/type/originals/1/) Label catalogue, snapshot of 20 December.
19. Yunpeng Li et al. (2025). [SpectroStream: A Versatile Neural Codec for General Audio.](https://arxiv.org/abs/2508.05207) arXiv:2508.05207.
20. Google DeepMind (2025). [Magenta RealTime, stereo SpectroStream encoder and quantizer.](https://huggingface.co/google/magenta-realtime/tree/c05f8d6d608afd588469b7a8ef0929d5a1f8f6bb/savedmodels/ssv2_48k_stereo) Model card and weights, revision c05f8d6d.
21. OpenMOSS Team (2026). [MOSS Audio Tokenizer Nano, ONNX release.](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/tree/ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae) Model card and weights, revision ceff0d07.
22. Art B. Owen (2007). [The pigeonhole bootstrap.](https://doi.org/10.1214/07-AOAS122) The Annals of Applied Statistics.
23. Art B. Owen and Dean Eckles (2012). [Bootstrapping data arrays of arbitrary order.](https://doi.org/10.1214/12-AOAS547) The Annals of Applied Statistics.

