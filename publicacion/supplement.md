# Supplementary material

When does within-frame context save bits in neural audio recoding?

## S1. Scope and record of decisions

For level $j$ the auxiliary head receives embeddings of levels $i<j$ from the same frame (Current, now in the files) or one frame earlier (Past, lag). The temporal network always receives the past. Only the three Pueblo Nuevo contrasts enter the joint decision. Reserved Jamendo and blocSonic are secondary. Original Jamendo was already exposed.

### Order of operations

After the exploratory work, we fixed the recipes and eight-seed schedule on 20 December 2026 UTC before fitting. We fixed the analysis and acquisition rules during fitting, before scoring any test recording under the paired design. We retained the previously reserved Jamendo roster and dropped its earlier optimization targets.

Release decisions preceded music retrieval for each label. After reviewing Pueblo Nuevo’s coverage and provenance, we added a secondary replication at blocSonic. We fixed its credits and genre tags before obtaining its music. This left the primary sample and decision rule intact. No recording or label was added in response to a score.

**Table S1. Local identity of the plans and inventory**

| Record | File in publicacion/protocolo | SHA-256 prefix |
| --- | --- | --- |
| Fitting lock | training-lock.json | 76ca1f8d11f61edda947 |
| Primary plans | plan.sha256 | 8d205b4c892c8474e786 |
| Primary releases | releases.sha256 | d4d36f83bf2731c1259a |
| Additional plans | transfer-plan.sha256 | 55949820b29ad14446ed |
| Additional releases | transfer-releases.sha256 | f3fe4fbc522e73bbda77 |
| Evaluation | evaluation.json | 2359ab692e04acebe789 |

Twenty hexadecimal characters are shown for identification. SHA256SUMS in the review package lists the full file digests.

At 2026-12-20 16:45:55 UTC we sealed the comparisons, final models, inputs, code and reader binaries before scoring. Local digests detect changes to this record. They provide neither an independent timestamp nor public preregistration.

### Reading the evidence

Tables S2–S4 cover data, recipes and checks. Tables S5–S15 give coverage and outcomes. EC, SS and MN denote EnCodec, SpectroStream and MOSS Nano. Positive savings favor Current. Positive switch penalties mean larger files after replacement. Ratios above one mean longer reads with Current.

## S2. Recordings and exclusions

### Jamendo

We used the first 768 numeric Jamendo MP3 entries in the central directory of the pinned ManyMusic ZIP. Ranking artist IDs by a fixed salted digest yielded the historical split. Within each test and development artist, an analogous ranking selected one recording. The original 692-entry manifest therefore comprises 532 training candidates, 32 development and 128 test recordings. Removal of exact duplicates and mono files left 526, 32 and 128. The later quarantine of track 0114924 removed the training counterpart of historical track 0121123. We retained the historical test recording and also report the subset omitting it and dual-mono track 0167505.

For the reserved replication we scanned from zero-based position 890, after a disjoint earlier screen, retaining the first eligible recording per act, with checks on artist, album, normalized name, duration and source digest. Of 128 planned recordings, track 0170949 had one channel. The 63 prior short recordings used for overlap detection never enter the results.

### Two external labels

Among 131 in-scope Pueblo Nuevo listings, 27 had unclear rights, 12 lacked a specific mastering credit, two were designated remixes or remasters, one lacked an original edition and 24 represented previously selected acts. Of 65 candidates, pn0251 failed the format rule, pn245 the channel rule and pn225 the duration rule. For blocSonic we removed 45 of 156 listings on rights, 53 on repeated act, five on release type and one on prior overlap. All tracks in or017, or018 and or104 were too short. We made no replacements.

**Table S2. Primary format and sampling rate before excerpt conversion**

| Label | Acts | FLAC | 24 bit | 44.1 kHz | 48 kHz | 96 kHz | Max. r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pueblo Nuevo | 62 | 58 | 2 | 47 | 13 | 2 | 0.7989 |
| blocSonic | 49 | 49 | 0 | 49 | 0 | 0 | 0.6300 |

Other selected files are PCM WAV or 16-bit audio in their respective columns. Max. r is the largest refined spectral correlation over qualifying overlaps. The labels received 930 and 735 queries, respectively.

For each label we verified ZIP metadata and the member's CRC, then hashed the selected file, full native decoded PCM, transformed clip and each codec stream. For 22 Pueblo Nuevo companion editions we compared the same track, with integer samples aligned to 32 bits. Sixteen matched exactly. For the five nonidentical pairs the RMS difference was −114.76 to −98.47 dBFS. One companion was floating-point WAV. Release selection did not depend on agreement.

### Duplicate detection

Each query used 11 log-energy bands against a one-second reference hop. The best external candidate was realigned at 250 ms resolution. We required spectral correlation above 0.80 with overlap of at least 20 seconds. Pueblo Nuevo was checked against 749 earlier recordings, the 127 new Jamendo controls and itself. blocSonic also included Pueblo Nuevo as a reference. The search can miss edits, short quotations or nonleading candidates. The descriptive sample-level check in S12 did not change membership.

## S3. Training details

### Codebook geometry and temporal state

For each codebook, center its matrix $E$ of 1,024 vectors and diagonalize $E^\top E/1024$. Keep the first $m$ eigenvectors in decreasing eigenvalue order, with $m$ the smaller of codebook dimension and model width $d$. Divide each projected coordinate by $(\max(\lambda_i,10^{-5})+0.005\lambda_{\max})^{1/4}$. Normalize the matrix to unit root mean square, rotate into width $d$ using an orthonormal Gaussian QR draw and multiply by $\sqrt{d/m}$. The result initializes both the embedding table and output map, with factors of 0.20 and $0.7/\sqrt{d}$. Both are trainable and untied.

Each temporal residual layer concatenates RMS-normalized input with a lagged copy padded by zeros. An affine expansion, SiLU activation and reduction give a residual update. Attention heads have width 32. Each head subtracts the time gap multiplied by $2^{-b}$, with $b$ from equally spaced values between 1 and 8 rounded to the nearest integer. The mask is causal and bounded per layer. The stack's effective history can be longer than a single attention window. Each prediction head adds two affine outputs before its residual blocks.

**Table S3. Configuration shared by the members of a training pair**

| Parameter | EnCodec | SpectroStream | MOSS Nano |
| --- | ---: | ---: | ---: |
| Training frames available | 14,317,800 | 2,362,500 | 1,181,250 |
| Crop length and context | 128 | 96 | 96 |
| Temporal layer lags | 1 | 1 | 1, 2 |
| Attention heads per layer | 4 | 4 | 3 |
| Input / residual dropout | 0.08 / 0.015 | 0.15 / 0.04 | 0.14 / 0.035 |
| Peak learning rate | 0.0022 | 0.002 | 0.002 |
| Weight decay | 0.04 | 0.05 | 0.045 |
| Validation batches / update interval | 24 / 1000 | 28 / 500 | 20 / 500 |
| Sampled rows per fit | 81,920,000 | 25,344,000 | 20,736,000 |

Rows can be sampled repeatedly. The trained width, parameter count, depth, batch size and updates appear in Table 1 of the paper.

### Crops, updates and model selection

Draw uniformly with replacement from all valid crop starts within training excerpts. Draw the fixed validation batches once with seed 3377. A pair shares initialization, minibatch offsets, probe arrays, dropout call shapes and the sequence of recorded random states. Each crop starts with a reset. The objective averages negative log probability in bits over every level and time step. We apply one update per minibatch with AdamW, moments 0.90 and 0.97, and global gradient norm capped at one. The rate rises from 7% of its peak over 200 updates, then follows cosine decay toward 8%.

We used all updates for every model and no criterion to select a better intermediate score. The exporter expects the filename best.npz. In this experiment it always contains the terminal step. The 48 fits cover 1,280,000 updates. We checked 2,064 monitoring records. Logged fitting time summed to 3.63 hours. Wall times include validation and scheduling overhead. They do not define the matched budget and are separate from the reader timings.

## S4. Exact recoding and side information

### Frozen inputs

EnCodec 0.1.1 operates at 48 kHz stereo, nominal 6 kb/s, without its optional language model. One-second packets start 47,520 samples apart. The reference is the original ECDC v0 byte sequence, including the JSON header and raw floating-point scale words. The entropy model runs continuously over packet boundaries. SpectroStream runs one continuous encoder call, followed by independent quantizer calls of at most 250 rows with 12 active stages. MOSS Nano runs the pinned ONNX encoder on groups of 100 rows with up to 25 preceding rows as context. We discard the repeated leading rows. Different source segmentation could give different codes.

Each local SS10 or MS10 reference begins with four magic bytes, a little-endian 32-bit row count and a 16-bit level count. Indices follow in row-major order, 10 bits apiece, high bit first. Byte identity here includes the local wrapper. The base codecs use lossy transformations before this step.

### Deployed model

RVQP version 1 stores an architecture tag, tensor dimensions, lag and attention settings, integer matrices and scales. Tags 20, 21 and 22 select Current for EC, SS and MN. Tags 23, 24 and 25 select Past. Quantization uses a per-row maximum absolute value divided by 127 with a floor of $10^{-7}$. Values are rounded to signed 8 bits. Matrix scales have 28 fractional bits, embedding scales 24 and biases 14. The inference kernels use integer accumulators and bounded intermediate states. Local attention stores keys and values in a rolling buffer.

For a level, logits are converted to positive weights by an integer exponential lookup applied to the distance from the maximum logit. A common shift controls the frequency sum. Adding one to each bin preserves positive support. A 32-bit inclusive arithmetic interval with underflow handling consumes the resulting 1,025 cumulative endpoints. Termination rounds the stream up to whole bytes. Reported ideal lengths use the actual integer frequencies, including their nonzero floor.

### Archive

The RVQ1 envelope has four magic bytes, 12 bytes of the installed predictor's SHA-256, two bytes for group size, two for mode and four for the reference CRC-32. An outer CRC-32 adds four bytes. The identifier selects one resident model. CRCs detect accidental damage and are not an authenticity guarantee. Group zero and mode 256 specify one segment with compact side data. SS and MN carry three bytes for row count. EC stores sample count and a reversible representation of scale words with a bounded Rice code or raw fallback. File sizes include the actual choice. Mean framing costs on Pueblo Nuevo were 564.53, 31.00, 31.00 bytes for EC, SS and MN, respectively.

The fixed-weight intervention edits only the route byte of each model, then recomputes its identifier for the corresponding archive. Both trained and switched forms go through the ordinary writer and standalone reader.

## S5. Checking the two implementations

### Routing and causal tests

We compared optimized and scalar integer predictions on 250 development frames for each trained predictor. We changed each level at frames 0, 1 and 7 in a 12-frame probe. Earlier distributions and that symbol's own distribution had to remain unchanged. Later levels of the same frame could respond only to Current after frame 0. Predictions for the next frame had to respond in both arms. Replaying the original input checked state reset. A fixed-weight switch had to leave level 1 and the initial frame unchanged.

We compared three writers and tested rejection of wrong weights, truncation and a single flipped bit. For every archive in the experiment, a separate reader process took one model, one file and a fresh output path. The result was compared byte by byte and by digest. The independent Python decoder implements the mode-specific file parser, quantized network and arithmetic reader from scratch. It verifies complete cumulative distributions on short development inputs in both route settings. It does not rescore every test recording.

**Table S4. Development checks across all eight paired seeds**

| Codec | Changes | Rejects | CDFs | Logits | CPU error | GPU gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EnCodec | 192 | 48 | 32,000 | 16,777,216 | 0.0000105 | 0.04806 |
| SpectroStream | 576 | 48 | 96,000 | 37,748,736 | 0.0000134 | 0.02544 |
| MOSS Nano | 768 | 48 | 128,000 | 50,331,648 | 0.0000086 | 0.04771 |

Changes count perturbed inputs. Rejects count invalid reads. CDFs count whole distributions tested by two integer implementations. The final columns are maximum absolute logit differences for CPU cross-framework and MLX GPU versus CPU.

### Floating-point diagnostics and a disclosed correction

An initial diagnostic applied a $10^{-3}$ absolute logit tolerance to a comparison involving GPU and CPU arithmetic. It failed on a development probe. We separated numerical backend sensitivity from graph agreement before test scoring. We compare MLX CPU to PyTorch CPU at the original tolerance, load the same terminal weights into both, and report MLX GPU versus CPU separately. Both use two fixed development crops per model. We did not alter a fit, the deployed integer code or any sample to address this discrepancy.

Each trainable tensor must have a finite, nonzero gradient somewhere in the probe. Each level's auxiliary matrix must have moved from initialization. These are activity diagnostics. They cannot show that every scalar matters equally or that the two function classes have the same statistical complexity.

Across 104,857,600 logits, the largest absolute CPU-to-CPU difference was 0.00001335. The largest GPU-to-CPU difference was 0.048063. The largest absolute change in mean cost was 0.0008545 bits per index.

The distribution hashes test the actual probability tables for the selected probes. Matching restored files alone would be insufficient to detect the same error shared by the writer and reader. Portable synthetic vectors also exercise both branches without any music, third-party checkpoint or training environment.

## S6. Uncertainty and paired denominators

A single row of an artist-by-seed matrix contains eight observations from the same recording. A single column shares one fitted model across all recordings in that panel. Treating the cells as independent would ignore both dependencies. We estimated the ratio of totals, preserving pairing at each draw. For $N$ artists and $S=8$ seeds, let $w$ and $v$ be independent multinomial frequency vectors from $N$ uniform draws over artists and $S$ uniform draws over seeds. Each crossed replicate is

$$
G^*=100\left(1-\frac{\sum_{a=1}^{N}\sum_{s=1}^{S}w_a v_s B_{asC}}{\sum_{a=1}^{N}\sum_{s=1}^{S}w_a v_s B_{asP}}\right).
$$

Artist-only intervals set every $v_s$ to one. We reset NumPy PCG64 to 20261220 for each panel. We draw a $50{,}000 \times N$ array of artist indices followed by a $50{,}000 \times 8$ array of seed indices, both in 32-bit integers. All codecs within a panel use those draws. Quantiles interpolate linearly. The two-sided pointwise endpoints are 0.025 and 0.975. For each primary contrast we additionally take $1/120$ and $119/120$, corresponding to a Bonferroni family of three tests at nominal 5%.

**Table S5. Required distinct observations and timing workload**

| Panel | Acts | Pairs / codec | Matched files | Switch files | Timed reads |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pueblo Nuevo | 62 | 496 | 2,976 | 2,976 | 4,128 |
| Jamendo reserved | 127 | 1,016 | 6,096 | 0 | 7,248 |
| blocSonic | 49 | 392 | 2,352 | 0 | 3,504 |
| Jamendo original | 128 | 1,024 | 6,144 | 0 | 0 |

Matched and switch files count both routes over all codecs. Timed reads include the repeated subset. An archive may have a timed read in addition to its separate standalone verification.

The main computation multiplies by draw counts. A second program indexes the original observations explicitly in batches. It checks the means, ratios and resampling results separately. Agreement checks computational consistency. Both programs use the same observations.

### Decision

The all-three claim requires at least 24 primary acts, all prescribed pairs, identical parameter and deployed byte counts within a pair, exact standalone restoration and a strictly positive adjusted lower bound for every codec. The stronger claim requires all three lower limits above 1%. An adjusted upper limit below zero supports a reversal. An interval spanning zero leaves that representation unresolved. Secondary panels, swaps and subsets cannot rescue a failed primary test.

All three adjusted 98⅓% intervals excluded zero. The reversal for SpectroStream contradicted the prediction of savings for all three codecs.

The intervals describe variability under empirical resampling of artists and fitted seeds. They do not address dependence between credited acts with shared musicians, choice of catalogue, codec pretraining or earlier design choices. The crossed bootstrap can overstate variation from interactions. With only eight seeds the tails are especially uncertain.

## S7. Complete estimates and influence checks

The tables use PN for Pueblo Nuevo, JR for Jamendo reserved, BS for blocSonic and JO for Jamendo original.

**Table S6. Rates in bits per second and percentage savings by sample**

| Panel | Codec | Past | Current | G (%) | Artist 95% | Crossed 95% | 98⅓% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PN | EC | 4,318.6 | 4,097.6 | 5.12 | [4.51, 5.78] | [4.50, 5.79] | [4.36, 5.95] |
| PN | SS | 2,624.4 | 2,825.6 | −7.67 | [−9.87, −5.57] | [−9.87, −5.57] | [−10.39, −5.10] |
| PN | MN | 1,900.4 | 1,752.0 | 7.81 | [7.35, 8.28] | [7.34, 8.28] | [7.24, 8.38] |
| JR | EC | 4,290.1 | 4,059.9 | 5.36 | [4.96, 5.79] | [4.95, 5.81] | [4.86, 5.91] |
| JR | SS | 2,451.0 | 2,326.1 | 5.10 | [4.90, 5.31] | [4.89, 5.31] | [4.85, 5.36] |
| JR | MN | 1,890.4 | 1,739.0 | 8.01 | [7.68, 8.34] | [7.68, 8.35] | [7.60, 8.42] |
| BS | EC | 4,599.3 | 4,425.6 | 3.78 | [3.40, 4.17] | [3.39, 4.18] | [3.31, 4.28] |
| BS | SS | 2,675.7 | 2,901.0 | −8.42 | [−10.74, −6.03] | [−10.75, −6.04] | [−11.25, −5.49] |
| BS | MN | 1,910.8 | 1,778.4 | 6.93 | [6.39, 7.46] | [6.39, 7.46] | [6.26, 7.58] |
| JO | EC | 4,218.8 | 3,970.8 | 5.88 | [5.45, 6.34] | [5.43, 6.36] | [5.34, 6.47] |
| JO | SS | 2,441.2 | 2,309.3 | 5.40 | [5.19, 5.64] | [5.18, 5.64] | [5.14, 5.69] |
| JO | MN | 1,881.3 | 1,726.0 | 8.26 | [7.90, 8.61] | [7.90, 8.62] | [7.81, 8.69] |

Rates use every stored byte. The first intervals resample acts alone. The next two cross artists with seeds. Only the three PN rows have a confirmatory interpretation.

**Table S7. Artist variation, individual reversals and leave-one-out ranges**

| Panel | Codec | Min. | Median | Max. | Larger | Tied | Omit artist | Omit seed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PN | EC | 1.57 | 4.78 | 15.14 | 0 | 0 | [5.00, 5.19] | [5.09, 5.15] |
| PN | SS | −34.58 | −6.31 | 9.81 | 392 | 0 | [−7.93, −7.19] | [−7.70, −7.64] |
| PN | MN | 3.50 | 7.79 | 11.44 | 0 | 0 | [7.75, 7.88] | [7.79, 7.82] |
| JR | EC | 1.65 | 4.93 | 15.24 | 0 | 0 | [5.30, 5.40] | [5.32, 5.41] |
| JR | SS | 2.13 | 5.07 | 11.14 | 0 | 0 | [5.05, 5.12] | [5.09, 5.10] |
| JR | MN | 3.92 | 7.84 | 13.08 | 0 | 0 | [7.97, 8.04] | [8.00, 8.02] |
| BS | EC | 1.34 | 3.63 | 7.39 | 0 | 0 | [3.71, 3.84] | [3.75, 3.81] |
| BS | SS | −23.97 | −8.32 | 5.72 | 304 | 0 | [−8.69, −8.08] | [−8.44, −8.38] |
| BS | MN | 1.72 | 6.82 | 10.49 | 0 | 0 | [6.86, 7.04] | [6.92, 6.94] |
| JO | EC | 2.46 | 5.49 | 20.33 | 0 | 0 | [5.80, 5.91] | [5.84, 5.93] |
| JO | SS | 3.07 | 5.34 | 10.51 | 0 | 0 | [5.37, 5.42] | [5.40, 5.42] |
| JO | MN | 1.20 | 8.35 | 13.46 | 0 | 0 | [8.22, 8.31] | [8.25, 8.26] |

Min., Median and Max. summarize artist-level savings in percent after summing seeds. Larger and Tied count paired cells in which Current grew or tied. All remaining cells saved bytes.

Full unrounded observation records are in each panel's files.csv. The paired artist and seed summaries retain more precision than these printed estimates.

## S8. Individual training seeds

Each seed initializes one pair per codec. Crops, weights and masks can vary across seeds. Tables S8 and S9 show percentage savings on the same recordings before counting the predictor.

**Table S8. Pueblo Nuevo and Jamendo reserved**

| Seed | PN · EC | PN · SS | PN · MN | JR · EC | JR · SS | JR · MN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 202701 | 5.215 | −7.478 | 7.829 | 5.455 | 5.065 | 7.993 |
| 202702 | 4.980 | −7.905 | 7.767 | 5.298 | 5.082 | 7.961 |
| 202703 | 5.200 | −7.848 | 7.856 | 5.390 | 5.114 | 8.091 |
| 202704 | 4.887 | −7.715 | 7.769 | 5.041 | 5.045 | 8.017 |
| 202705 | 5.328 | −7.632 | 7.756 | 5.656 | 5.081 | 7.967 |
| 202706 | 5.118 | −7.567 | 7.738 | 5.405 | 5.156 | 7.971 |
| 202707 | 5.197 | −7.582 | 7.822 | 5.452 | 5.174 | 7.982 |
| 202708 | 5.004 | −7.625 | 7.941 | 5.222 | 5.061 | 8.091 |
| Mean | 5.116 | −7.669 | 7.810 | 5.365 | 5.097 | 8.009 |
| SD | 0.147 | 0.145 | 0.067 | 0.182 | 0.047 | 0.054 |

Each column summarizes all eligible acts of one sample and codec for each fitted pair.

**Table S9. blocSonic and Jamendo original**

| Seed | BS · EC | BS · SS | BS · MN | JO · EC | JO · SS | JO · MN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 202701 | 3.898 | −8.324 | 6.937 | 5.979 | 5.375 | 8.249 |
| 202702 | 3.672 | −8.698 | 6.887 | 5.831 | 5.392 | 8.211 |
| 202703 | 3.894 | −8.475 | 7.007 | 5.898 | 5.432 | 8.314 |
| 202704 | 3.525 | −8.457 | 6.943 | 5.531 | 5.309 | 8.262 |
| 202705 | 3.950 | −8.293 | 6.872 | 6.159 | 5.423 | 8.244 |
| 202706 | 3.796 | −8.305 | 6.894 | 5.910 | 5.462 | 8.218 |
| 202707 | 3.827 | −8.345 | 6.907 | 5.980 | 5.458 | 8.230 |
| 202708 | 3.662 | −8.462 | 6.978 | 5.744 | 5.386 | 8.322 |
| Mean | 3.778 | −8.420 | 6.928 | 5.879 | 5.405 | 8.256 |
| SD | 0.146 | 0.135 | 0.047 | 0.186 | 0.050 | 0.042 |

Each column summarizes all eligible acts of one sample and codec for each fitted pair.

The mean in these tables gives each seed equal weight. The main ratio weights seed gains by Past bytes. SD uses divisor seven. Leave-one-seed-out ranges omit one full column at a time.

To count a predictor of size $M$ once per deployment, take the ratio of mean library sizes over $S$ seeds.

$$
G_{\mathrm{install}}=100\left(1-\frac{S M+\sum_{a,s} B_{asC}}{S M+\sum_{a,s} B_{asP}}\right).
$$

We charge the exported file size, excluding memory, shared assets and encoder dependencies. File seeds.csv lists both totals per seed. No run is selected by size.

## S9. Coded levels and routing switches

For a token $x$, let $F$ denote the actual integer cumulative frequency table with $F(0)=0$. Its ideal cost is $-\log_2((F(x+1)-F(x))/F(1024))$. We sum these costs along each level. We preserve the sign of every difference, including increases on the first level.

**Table S10. Pueblo Nuevo change in ideal bits per index by level**

| Level | EC | 95% | SS | 95% | MN | 95% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | +0.0155 | [−0.0001, 0.0312] | +0.3412 | [0.2715, 0.4208] | +0.1295 | [0.1037, 0.1541] |
| 2 | +0.4572 | [0.4153, 0.5001] | +0.0165 | [−0.1844, 0.1986] | +0.8806 | [0.8154, 0.9451] |
| 3 | +0.4886 | [0.4377, 0.5427] | −0.5628 | [−0.8479, −0.3021] | +0.9081 | [0.8504, 0.9654] |
| 4 | +0.4970 | [0.4400, 0.5576] | −0.5050 | [−0.7293, −0.2949] | +1.1086 | [1.0466, 1.1709] |
| 5 |  |  | −1.1586 | [−1.4953, −0.8465] | +0.9205 | [0.8669, 0.9730] |
| 6 |  |  | −1.0675 | [−1.3672, −0.7867] | +0.8547 | [0.8021, 0.9095] |
| 7 |  |  | −0.9740 | [−1.2216, −0.7398] | +0.7812 | [0.7268, 0.8375] |
| 8 |  |  | −0.8250 | [−1.0274, −0.6314] | +0.7000 | [0.6512, 0.7499] |
| 9 |  |  | −1.0730 | [−1.3161, −0.8408] | +0.7625 | [0.7152, 0.8123] |
| 10 |  |  | −0.4970 | [−0.6223, −0.3740] | +0.7055 | [0.6550, 0.7572] |
| 11 |  |  | −1.0749 | [−1.2914, −0.8667] | +0.7497 | [0.6978, 0.8033] |
| 12 |  |  | −0.6704 | [−0.8167, −0.5295] | +0.7015 | [0.6513, 0.7519] |
| 13 |  |  |  |  | +0.6482 | [0.5957, 0.7024] |
| 14 |  |  |  |  | +0.6819 | [0.6243, 0.7407] |
| 15 |  |  |  |  | +0.6539 | [0.6053, 0.7020] |
| 16 |  |  |  |  | +0.6872 | [0.6393, 0.7364] |

Past minus Current, with pointwise crossed intervals. Blank cells have no corresponding level. All four panels have raw level records and an analysis in depth.csv.

**Table S11. Pueblo Nuevo, use of a fixed network with the other route**

| Codec | Switch | Trained | Switched | Cost (%) | Crossed 95% | Later | Larger |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EC | P to C | 97,167.4 | 97,299.1 | +0.14 | [0.12, 0.15] | +0.0129 | 61 |
| EC | C to P | 92,196.2 | 103,817.1 | +12.60 | [11.14, 14.24] | +1.1363 | 62 |
| SS | P to C | 59,048.3 | 59,495.0 | +0.76 | [0.69, 0.82] | +0.0722 | 62 |
| SS | C to P | 63,576.6 | 68,117.9 | +7.14 | [6.43, 7.91] | +0.7339 | 62 |
| MN | P to C | 42,760.1 | 43,051.6 | +0.68 | [0.57, 0.79] | +0.0691 | 59 |
| MN | C to P | 39,420.7 | 47,349.9 | +20.11 | [18.90, 21.41] | +1.8795 | 62 |

File columns are mean bytes. Later shows additional bits per index for levels after the first. Larger counts acts where replacement increased total file bytes across seeds.

The switches need not be symmetric. Either change can alter the distribution at a prediction head. Neither involves adaptation or selection. We require unchanged level-1 costs on every full file at fixed weights. These intervals are diagnostic.

## S10. Resident reader timing

Before a timing block, both arms read their own 250-frame development archive twice. Within a panel, artist order is fixed by sorting the digest of the string wf1/cpu/ followed by the source ID. The parity of artist rank, seed index and repetition chooses which model reads first. We rotate codec order by seed and reverse the panel order on alternate seeds. Each paired trial has an independent receipt and includes a verification outside the timed interval.

**Table S12. First-pass CPU time, all eligible acts**

| Panel | Codec | Past | Current | Ratio | Artist 95% | Crossed 95% | SD | Wall |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PN | EC | 1.2462 | 1.2470 | 1.0015 | [1.0007, 1.0024] | [0.9968, 1.0063] | 0.0071 | 1.0017 |
| PN | SS | 0.3445 | 0.3453 | 1.0018 | [1.0005, 1.0032] | [0.9992, 1.0043] | 0.0026 | 1.0019 |
| PN | MN | 0.1554 | 0.1549 | 0.9980 | [0.9964, 0.9995] | [0.9942, 1.0024] | 0.0054 | 0.9984 |
| JR | EC | 1.2464 | 1.2504 | 1.0013 | [1.0006, 1.0021] | [0.9978, 1.0050] | 0.0053 | 1.0013 |
| JR | SS | 0.3437 | 0.3437 | 1.0001 | [0.9993, 1.0009] | [0.9983, 1.0021] | 0.0024 | 1.0004 |
| JR | MN | 0.1550 | 0.1542 | 0.9977 | [0.9965, 0.9990] | [0.9936, 1.0023] | 0.0062 | 0.9978 |
| BS | EC | 1.2456 | 1.2476 | 1.0017 | [1.0008, 1.0024] | [0.9974, 1.0061] | 0.0064 | 1.0018 |
| BS | SS | 0.3441 | 0.3449 | 1.0022 | [1.0011, 1.0034] | [0.9999, 1.0045] | 0.0023 | 1.0020 |
| BS | MN | 0.1547 | 0.1541 | 0.9976 | [0.9959, 0.9993] | [0.9929, 1.0026] | 0.0065 | 0.9979 |

Past and Current are medians in seconds. CPU and wall ratios use separate sums. SD describes the eight seed-specific ratios.

**Table S13. Medians of three trials per cell on 12 acts per sample**

| Panel | Codec | Past | Current | Ratio | Artist 95% | Crossed 95% | SD | Wall |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PN | EC | 1.2481 | 1.2507 | 1.0006 | [0.9997, 1.0014] | [0.9972, 1.0044] | 0.0052 | 1.0004 |
| PN | SS | 0.3438 | 0.3447 | 1.0018 | [1.0005, 1.0031] | [0.9994, 1.0048] | 0.0031 | 1.0022 |
| PN | MN | 0.1559 | 0.1551 | 0.9975 | [0.9965, 0.9985] | [0.9935, 1.0018] | 0.0058 | 0.9975 |
| JR | EC | 1.2468 | 1.2480 | 0.9990 | [0.9976, 1.0004] | [0.9953, 1.0031] | 0.0053 | 0.9988 |
| JR | SS | 0.3442 | 0.3446 | 1.0000 | [0.9967, 1.0031] | [0.9949, 1.0041] | 0.0030 | 1.0005 |
| JR | MN | 0.1552 | 0.1545 | 0.9963 | [0.9946, 0.9979] | [0.9908, 1.0025] | 0.0081 | 0.9973 |
| BS | EC | 1.2453 | 1.2481 | 1.0023 | [1.0013, 1.0033] | [0.9985, 1.0061] | 0.0054 | 1.0029 |
| BS | SS | 0.3435 | 0.3444 | 1.0022 | [1.0008, 1.0035] | [0.9998, 1.0045] | 0.0025 | 1.0026 |
| BS | MN | 0.1553 | 0.1544 | 0.9974 | [0.9966, 0.9982] | [0.9932, 1.0019] | 0.0063 | 0.9976 |

Past and Current are medians in seconds. CPU and wall ratios use separate sums. SD describes the eight seed-specific ratios.

We sampled process time in nanoseconds around one unpack call and used a surrounding monotonic clock for wall time. Resident parsing, output allocation, checksums and restoration are inside. Warm-up, opening the file, reading weights, final comparison and synthesis are outside. The reader is single-threaded. The measurements describe this machine and software and may reflect heterogeneous core scheduling. We did not set a CPU noninferiority margin. An interval spanning one is not a test of equivalence.

## S11. Earlier controls and system validation

The earlier comparison used seed 8128, unequal capacity and development-selected checkpoints on 128 artists. We verified all 768 archive reads. Intervals use 20,000 paired artist draws.

**Table S14. Exploratory results with unmatched capacity on historical Jamendo**

| Codec | Extra scalars | Extra bytes | Time-only | Prefix | Wins | Net bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EnCodec | 66,048 | 69,632 | 12,150,754 | 11,421,379 | 128 | 659,743 |
| SpectroStream | 198,144 | 208,896 | 7,078,974 | 6,657,918 | 128 | 212,160 |
| MOSS Nano | 148,992 | 159,744 | 5,394,508 | 4,969,752 | 128 | 265,012 |

Time-only and Prefix are sums of whole file bytes. Net bytes is the reduction after counting the extra predictor cost once. Each row comprises 128 artists.

The official LM used 12,038,414 bytes and EC6P used 10,513,787, a saving of 12.66% over 128 recordings. The secondary profile EC6X saved 14.46% on the same files. Both profiles recovered every fixed ECDC file.

**Table S15. Historical system results and playback through synthesis**

| System | All 128, mean bytes | Predictor bytes | Timed acts | Median CPU (s) |
| --- | ---: | ---: | ---: | ---: |
| Official LM | 94,050.11 | 35,981,157 | 12 | 37.28 |
| Local integer port | 93,781.29 | 4,297,982 | 12 | 12.51 |
| EC6P | 82,138.96 | 9,264,154 | 12 | 15.45 |
| EC6X | 80,451.07 | 20,568,304 | 12 | 21.34 |

The earlier warm, one-thread benchmark measured through waveform synthesis on the same subset of 12 acts. All systems share the base synthesizer, excluded from predictor bytes.

The local integer port was fastest on this subset. The original validation measured storage. The main paper reports the later playback runs alongside file sizes. Section S14 gives the paired timings.

### Checking the EC6X comparison

We reproduced the hashes of 128 historical EC6X files and one LM control. For each new pair we verified the fixed encoding, all indices and scales before synthesis, and float32 waveform equality. A separate process restored the entire fixed file from EC6X.

**Table S16. Complete system totals and differences from original Jamendo**

| Set | LM (B) | EC6X (B) | Median (%) | Omit one (%) | Δ (pp) and 95% |
| --- | ---: | ---: | ---: | ---: | ---: |
| JO | 12,038,414 | 10,297,737 | 13.42 | [14.14, 14.53] | – |
| JR | 12,150,750 | 10,508,315 | 12.11 | [13.39, 13.58] | −0.94 [−2.31, 0.35] |
| PN | 5,910,374 | 5,169,984 | 11.79 | [12.13, 12.67] | −1.93 [−3.62, −0.16] |
| BS | 5,040,721 | 4,516,512 | 9.68 | [10.22, 10.53] | −4.06 [−5.44, −2.73] |

Median is per track. Omit one drops each act in turn. Δ subtracts the historical saving in percentage points.

For Δ, draws for original Jamendo (seed 20261220) are independent of each validation sample (20261219). Intervals omit profile selection. Excluding the flagged recording left 126 Jamendo artists and 13.55% savings. Resampling 54 and 36 linked performer groups gave 95% intervals of [11.19, 14.11]% for Pueblo Nuevo and [9.38, 11.55]% for blocSonic.

## S12. Changing the test audio or the training source

FFprobe and SHA-256 checks covered 923 delivered files. The 525 fitting, 32 development, 128 original test and 127 reserved Jamendo recordings were 320 kb/s MP3. Pueblo Nuevo supplied 4 WAV and 58 FLAC files. All 49 blocSonic files were FLAC. We cannot infer processing before release.

### Frozen SpectroStream predictors

The pilot kept all eight WF1 pairs fixed on 20 tracks from 18 performer groups. We report savings relative to Past.

**Table S17. Frozen SpectroStream predictors on matched inputs**

| Subset | Input | Past (B) | Current (B) | Saved (%) | Seed range (%) | Wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| All 20 | Original | 57,876.60 | 60,810.03 | −5.07 | −5.23 to −4.95 | 6 |
| All 20 | MP3 | 54,107.71 | 51,285.22 | +5.22 | +5.05 to +5.34 | 20 |
| 4 WAV | Original | 57,694.34 | 63,071.72 | −9.32 | −9.81 to −8.91 | 1 |
| 4 WAV | MP3 | 53,460.53 | 50,266.41 | +5.97 | +5.78 to +6.24 | 4 |
| 16 pairs | Original | 57,922.16 | 60,244.61 | −4.01 | −4.23 to −3.85 | 5 |
| 16 pairs | MP3 | 54,269.51 | 51,539.93 | +5.03 | +4.82 to +5.15 | 16 |
| 18 groups | Original | 58,092.28 | 61,249.40 | −5.43 | −5.60 to −5.32 | 5 |
| 18 groups | MP3 | 54,230.09 | 51,443.31 | +5.14 | +4.99 to +5.25 | 18 |

Means pool eight seeds. Wins count tracks favoring Current. The last pair keeps one recording per performer group.

Savings grew in all 160 recording–seed pairs, with 20 distinct recordings. For the four primary WAVs, the gain moved from −9.32% to +5.97% (+15.30 points). Grouping by the observed original sign gave −8.45% to +4.87% on 14 losses and +3.41% to +6.04% on 6 wins. This split is post hoc.

### Training on matched sources

We sorted the 16 matched recordings by a hash of their IDs with a fixed prefix. We used 10 for fitting, two for development and the remaining four with the four primary WAVs for testing. No performer group crossed splits. We retained the final step of 420 updates for two seeds per source. The two lossless fits check repeatability.

**Table S18. Changing the training source on a smaller SpectroStream split**

| Train | Test | Past (B) | Current (B) | Saved (%) | Low (%) | High (%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| MP3 | Original | 69,644.06 | 71,281.56 | −2.35 | −2.63 | −2.07 |
| MP3 | MP3 | 66,633.12 | 66,442.81 | +0.29 | +0.20 | +0.37 |
| WAV | Original | 67,936.69 | 68,239.06 | −0.45 | −0.53 | −0.36 |
| WAV | MP3 | 67,920.56 | 68,248.88 | −0.48 | −0.56 | −0.41 |
| FLAC | Original | 67,936.44 | 68,238.94 | −0.45 | −0.53 | −0.36 |
| FLAC | MP3 | 67,920.31 | 68,248.56 | −0.48 | −0.56 | −0.40 |

Mean bytes across eight held-out tracks and two seeds. Low and High give the individual seed estimates.

With lossless test inputs, training on WAV reduced mean Current bytes by 4.27% compared with training on MP3. The saving against Past changed from −2.35% to −0.45%. Both estimates still favor Past. This smaller fit cannot resolve how full-scale retraining would behave.

## S13. Reconstructing paired inputs

The same central 180 seconds went through FFmpeg with libmp3lame at 320 kb/s stereo and the native sampling rate. A seekable file with Xing metadata preserved delay and padding information. We decoded with libsndfile. For the four primary WAVs we made FLAC controls. The other 16 had matching label editions. All WAV and FLAC pairs gave identical PCM.

We required matching lengths and zero lag in a search over 4,096 samples in either direction at the loudest second of each third. All normalized correlations exceeded 0.95. We resampled to 48 kHz, applied the gain computed from the original to both versions and checked for clipping before rounding to signed 16-bit samples. P2 reproduced the pilot’s MP3 and PCM digests.

**Table S19. Changes by recording in the two comparisons**

| ID | Primary | Duo orig. | Duo MP3 | Δ Duo | SS orig. | SS MP3 | Δ SS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| pn250 | WAV | +8.34 | +8.34 | −0.007 | +5.10 | +6.49 | +1.39 |
| pn249 | WAV | +9.49 | +9.54 | +0.053 | −10.56 | +5.08 | +15.65 |
| pn241 | FLAC | +21.75 | +21.68 | −0.068 | +5.88 | +7.15 | +1.27 |
| pn239 | WAV | +11.16 | +11.19 | +0.027 | −7.31 | +5.20 | +12.50 |
| pn237 | FLAC | +8.46 | +8.35 | −0.110 | −4.31 | +5.47 | +9.78 |
| pn235 | FLAC | +8.21 | +8.25 | +0.040 | −1.41 | +4.35 | +5.76 |
| pn234 | FLAC | +13.66 | +13.64 | −0.021 | −9.88 | +4.76 | +14.63 |
| pn230 | FLAC | +23.69 | +23.47 | −0.220 | −3.18 | +8.20 | +11.38 |
| pn228 | WAV | +18.92 | +18.87 | −0.046 | −23.91 | +7.22 | +31.13 |
| pn224 | FLAC | +14.51 | +14.54 | +0.028 | −1.35 | +6.11 | +7.46 |
| pn222 | FLAC | +15.02 | +14.92 | −0.096 | +3.65 | +6.82 | +3.17 |
| pn221 | FLAC | +9.88 | +9.91 | +0.035 | −5.09 | +3.03 | +8.11 |
| pn218 | FLAC | +8.29 | +8.22 | −0.063 | −14.68 | +2.97 | +17.65 |
| pn210 | FLAC | +11.82 | +11.83 | +0.006 | −12.56 | +4.09 | +16.65 |
| pn209 | FLAC | +10.67 | +10.67 | −0.010 | +2.40 | +3.55 | +1.14 |
| pn202 | FLAC | +12.05 | +12.15 | +0.100 | −11.55 | +5.03 | +16.58 |
| pn194 | FLAC | +10.61 | +10.63 | +0.024 | +1.42 | +5.36 | +3.94 |
| pn188 | FLAC | +13.85 | +13.77 | −0.079 | +1.90 | +6.86 | +4.96 |
| pn187 | FLAC | +11.47 | +11.46 | −0.012 | −5.08 | +5.01 | +10.09 |
| pn169 | FLAC | +10.48 | +10.45 | −0.038 | −6.02 | +2.44 | +8.45 |

Duo gives percent saved by DuoRVQ over the official EnCodec LM. SS gives percent saved by Current over Past in SpectroStream, pooling the eight seeds. Each Δ subtracts the original saving from the MP3 saving in percentage points. Primary is the label edition used in the original study.

The MP3 step changed 294,300 of 2,181,760 EnCodec index positions (13.49%) and 788,765 of 1,080,000 SpectroStream positions (73.03%). Index changes do not quantify perceived quality.

### What exactness covers

Within each condition we checked the entire codec container after reading. We reused the original SpectroStream indices only after matching the PCM hashes and checked a fresh encode of both input versions for one control. For P2 we rebuilt both EnCodec versions. The original files matched Table 13 byte for byte. Both systems reproduced the indices, scales and waveform of the corresponding EnCodec version. Lossy conversion changes the signal before EnCodec.

## S14. Estimation and playback for DuoRVQ

We fixed P2 after seeing the pilot and original sizes, before measuring MP3 versions in EnCodec. The frozen pair used mode 4519 and group zero. Archive bytes exclude the intermediate MP3 and installed weights.

### Paired change in complete-file savings

We resampled the 18 groups, sorted by ID, with replacement 50,000 times. Each draw sums four byte counts per group. Both analyses initialize NumPy PCG64 with 20261221. Intervals interpolate the 2.5th and 97.5th percentiles and condition on these materials and models.

**Table S20. Paired 95% intervals for the DuoRVQ advantage over the LM**

| Resampling unit | Original (%) | After MP3 (%) | Change (pp) |
| --- | ---: | ---: | ---: |
| 18 performer groups | [+10.78, +14.21] | [+10.76, +14.18] | [−0.051, +0.008] |
| 20 recording IDs | [+10.74, +14.14] | [+10.73, +14.10] | [−0.052, +0.007] |

Each draw retains both input versions and both systems together. The change is recomputed in each draw. The recording analysis ignores known performer links.

Omitting each group in turn gave changes of −0.027 to −0.012 points. The median individual change was −0.011 points, with 8 increases, 0 ties and 12 decreases.

### Full playback from memory

We warmed both paths on a development recording. P2 balanced the first source and decoder by hashed rank, shifted the second pass by 11 places and reversed both orders for each recording. The clocks cover the resident reader through synthesis. File reads, model loading, output checks and source preparation are excluded.

**Table S21. Two counterbalanced passes on each source condition**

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

Mean seconds per 180 s. Savings use sums of unrounded times. Faster counts tracks with less time for DuoRVQ. Both uses the two-pass mean per track.

We used one thread on Apple M5 Max. All 160 timed outputs matched the reference float32 waveform for that version. The shared EnCodec synthesizer was resident throughout.

## S15. Reproducing the evidence

### EnCodec predictor inventory

The installed predictor files occupy 35,981,157 B for the LM and 20,568,304 B for DuoRVQ. They contain 8,986,584 and 19,901,816 parameters. Counting only active FP32 tensors gives 16,226,784 B for a hypothetical four-level LM. That smaller file was not benchmarked.

### Portable checks

Run **make check** to verify the manifest, plans, pairing, inputs and coverage with Python’s standard library. **make tables** uses NumPy to recalculate the matched and EC6X estimates from individual records. Each has a second statistical implementation. **make vectors** builds the reader and tests synthetic networks. **make paper** rebuilds Markdown and PDF from one source using Python and pdfLaTeX.

**make mp3-audit** checks the pilot, the delivered-format manifest, the P2 records and the paper inputs without audio. **make mp3-stats** independently recomputes the paired intervals. The reproduction guide lists the full replay commands.

**make quickstart** downloads pinned codecs and tests six CPU models on generated audio or a local stereo WAV or FLAC. It uses adjacent segments and 16 updates per model. It checks exact recovery and contributes no study observations.

### Full execution

The original workstation used an Apple M5 Max, 128 GiB RAM, macOS 26.6.2, Python 3.12.10, MLX 0.32.5, PyTorch 2.10.0, TensorFlow 2.19.1 and ONNX Runtime 1.32.0. The two model environments and the small analysis environment have separate version lists. The full fitting procedure uses MLX on Apple silicon. The CPU implementation also cross-checks the original terminal networks. A changed numerical stack may change the upstream tokens or fitted weights. The reproduction steps reject changes to frozen inputs. **make compare-run** checks regenerated indices, training conditions and final weights. The EC6X guide gives the separate recipe, hashes and replay commands.

On the same workstation, fresh working directories using cached source bytes and pinned codec files reproduced all 366 evaluation roster rows and all 1,671 training and development containers, byte for byte. A clean installation also passed six short reads on generated signals and another six on a local 24-bit, 44.1 kHz FLAC. We did not repeat all 48 fits in a second environment. Independent laboratory replication remains open.

### Additional diagnostics and deviations

After the spectral screen, we compared the strongest candidates at the sample level. We searched channel-wise absolute Pearson correlation within half a second of the coarse lag. The quarantined training copy and historical match yielded correlations above 0.99. The flagged reserved Jamendo pair had spectral correlation 0.8448 and peak waveform correlation 0.0250. We retained the flag and applied the original sensitivity rule.

The CPU and GPU check (S5), second label (S1) and linked-performer analysis did not change fitting or the primary decision rule. The review kit includes rights, credits, versions and a data dictionary.

