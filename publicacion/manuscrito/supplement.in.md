@page Study record

# Supplementary material

@byline

## S1. Scope and record of decisions

For level $j$ the auxiliary head receives embeddings of levels $i<j$ from the same frame (Current, now in the files) or one frame earlier (Past, lag). The temporal network always receives the past. Only the three Pueblo Nuevo contrasts enter the joint decision. Reserved Jamendo and blocSonic are secondary. Original Jamendo was already exposed.

### Order of operations

After the exploratory work, we fixed the recipes and eight-seed schedule on 20 December 2026 UTC before fitting. We fixed the analysis and acquisition rules during fitting, before scoring any test recording under the paired design. We retained the previously reserved Jamendo roster and dropped its earlier optimization targets.

Release decisions preceded music retrieval for each label. After reviewing Pueblo Nuevo’s coverage and provenance, we added a secondary replication at blocSonic. We fixed its credits and genre tags before obtaining its music. This left the primary sample and decision rule intact. No recording or label was added in response to a score.

@table seals

At {{stamp}} we sealed the comparisons, final models, inputs, code and reader binaries before scoring. Local digests detect changes to this record. They provide neither an independent timestamp nor public preregistration.

### Reading the evidence

Tables S2–S4 cover data, recipes and checks. Tables S5–S15 give coverage and outcomes. EC, SS and MN denote EnCodec, SpectroStream and MOSS Nano. Positive savings favor Current. Positive switch penalties mean larger files after replacement. Ratios above one mean longer reads with Current.

@page Music and source integrity

## S2. Recordings and exclusions

### Jamendo

We used the first 768 numeric Jamendo MP3 entries in the central directory of the pinned ManyMusic ZIP. Ranking artist IDs by a fixed salted digest yielded the historical split. Within each test and development artist, an analogous ranking selected one recording. The original 692-entry manifest therefore comprises 532 training candidates, 32 development and 128 test recordings. Removal of exact duplicates and mono files left 526, 32 and 128. The later quarantine of track 0114924 removed the training counterpart of historical track 0121123. We retained the historical test recording and also report the subset omitting it and dual-mono track 0167505.

For the reserved replication we scanned from zero-based position 890, after a disjoint earlier screen, retaining the first eligible recording per act, with checks on artist, album, normalized name, duration and source digest. Of 128 planned recordings, track 0170949 had one channel. The 63 prior short recordings used for overlap detection never enter the results.

### Two external labels

Among 131 in-scope Pueblo Nuevo listings, 27 had unclear rights, 12 lacked a specific mastering credit, two were designated remixes or remasters, one lacked an original edition and 24 represented previously selected acts. Of 65 candidates, pn0251 failed the format rule, pn245 the channel rule and pn225 the duration rule. For blocSonic we removed 45 of 156 listings on rights, 53 on repeated act, five on release type and one on prior overlap. All tracks in or017, or018 and or104 were too short. We made no replacements.

@table audio

For each label we verified ZIP metadata and the member's CRC, then hashed the selected file, full native decoded PCM, transformed clip and each codec stream. For 22 Pueblo Nuevo companion editions we compared the same track, with integer samples aligned to 32 bits. Sixteen matched exactly. For the five nonidentical pairs the RMS difference was {{edition_error}} dBFS. One companion was floating-point WAV. Release selection did not depend on agreement.

### Duplicate detection

Each query used 11 log-energy bands against a one-second reference hop. The best external candidate was realigned at 250 ms resolution. We required spectral correlation above 0.80 with overlap of at least 20 seconds. Pueblo Nuevo was checked against 749 earlier recordings, the 127 new Jamendo controls and itself. blocSonic also included Pueblo Nuevo as a reference. The search can miss edits, short quotations or nonleading candidates. The descriptive sample-level check in S12 did not change membership.

@page Fitting

## S3. Training details

### Codebook geometry and temporal state

For each codebook, center its matrix $E$ of 1,024 vectors and diagonalize $E^\top E/1024$. Keep the first $m$ eigenvectors in decreasing eigenvalue order, with $m$ the smaller of codebook dimension and model width $d$. Divide each projected coordinate by $(\max(\lambda_i,10^{-5})+0.005\lambda_{\max})^{1/4}$. Normalize the matrix to unit root mean square, rotate into width $d$ using an orthonormal Gaussian QR draw and multiply by $\sqrt{d/m}$. The result initializes both the embedding table and output map, with factors of 0.20 and $0.7/\sqrt{d}$. Both are trainable and untied.

Each temporal residual layer concatenates RMS-normalized input with a lagged copy padded by zeros. An affine expansion, SiLU activation and reduction give a residual update. Attention heads have width 32. Each head subtracts the time gap multiplied by $2^{-b}$, with $b$ from equally spaced values between 1 and 8 rounded to the nearest integer. The mask is causal and bounded per layer. The stack's effective history can be longer than a single attention window. Each prediction head adds two affine outputs before its residual blocks.

@table training

### Crops, updates and model selection

Draw uniformly with replacement from all valid crop starts within training excerpts. Draw the fixed validation batches once with seed 3377. A pair shares initialization, minibatch offsets, probe arrays, dropout call shapes and the sequence of recorded random states. Each crop starts with a reset. The objective averages negative log probability in bits over every level and time step. We apply one update per minibatch with AdamW, moments 0.90 and 0.97, and global gradient norm capped at one. The rate rises from 7% of its peak over 200 updates, then follows cosine decay toward 8%.

We used all updates for every model and no criterion to select a better intermediate score. The exporter expects the filename best.npz. In this experiment it always contains the terminal step. {{training_note}} Wall times include validation and scheduling overhead. They do not define the matched budget and are separate from the reader timings.

@page Serialization

## S4. Exact recoding and side information

### Frozen inputs

EnCodec 0.1.1 operates at 48 kHz stereo, nominal 6 kb/s, without its optional language model. One-second packets start 47,520 samples apart. The reference is the original ECDC v0 byte sequence, including the JSON header and raw floating-point scale words. The entropy model runs continuously over packet boundaries. SpectroStream runs one continuous encoder call, followed by independent quantizer calls of at most 250 rows with 12 active stages. MOSS Nano runs the pinned ONNX encoder on groups of 100 rows with up to 25 preceding rows as context. We discard the repeated leading rows. Different source segmentation could give different codes.

Each local SS10 or MS10 reference begins with four magic bytes, a little-endian 32-bit row count and a 16-bit level count. Indices follow in row-major order, 10 bits apiece, high bit first. Byte identity here includes the local wrapper. The base codecs use lossy transformations before this step.

### Deployed model

RVQP version 1 stores an architecture tag, tensor dimensions, lag and attention settings, integer matrices and scales. Tags 20, 21 and 22 select Current for EC, SS and MN. Tags 23, 24 and 25 select Past. Quantization uses a per-row maximum absolute value divided by 127 with a floor of $10^{-7}$. Values are rounded to signed 8 bits. Matrix scales have 28 fractional bits, embedding scales 24 and biases 14. The inference kernels use integer accumulators and bounded intermediate states. Local attention stores keys and values in a rolling buffer.

For a level, logits are converted to positive weights by an integer exponential lookup applied to the distance from the maximum logit. A common shift controls the frequency sum. Adding one to each bin preserves positive support. A 32-bit inclusive arithmetic interval with underflow handling consumes the resulting 1,025 cumulative endpoints. Termination rounds the stream up to whole bytes. Reported ideal lengths use the actual integer frequencies, including their nonzero floor.

### Archive

The RVQ1 envelope has four magic bytes, 12 bytes of the installed predictor's SHA-256, two bytes for group size, two for mode and four for the reference CRC-32. An outer CRC-32 adds four bytes. The identifier selects one resident model. CRCs detect accidental damage and are not an authenticity guarantee. Group zero and mode 256 specify one segment with compact side data. SS and MN carry three bytes for row count. EC stores sample count and a reversible representation of scale words with a bounded Rice code or raw fallback. File sizes include the actual choice. {{framing_note}}

The fixed-weight intervention edits only the route byte of each model, then recomputes its identifier for the corresponding archive. Both trained and switched forms go through the ordinary writer and standalone reader.

@page Implementation checks

## S5. Checking the two implementations

### Routing and causal tests

We compared optimized and scalar integer predictions on 250 development frames for each trained predictor. We changed each level at frames 0, 1 and 7 in a 12-frame probe. Earlier distributions and that symbol's own distribution had to remain unchanged. Later levels of the same frame could respond only to Current after frame 0. Predictions for the next frame had to respond in both arms. Replaying the original input checked state reset. A fixed-weight switch had to leave level 1 and the initial frame unchanged.

We compared three writers and tested rejection of wrong weights, truncation and a single flipped bit. For every archive in the experiment, a separate reader process took one model, one file and a fresh output path. The result was compared byte by byte and by digest. The independent Python decoder implements the mode-specific file parser, quantized network and arithmetic reader from scratch. It verifies complete cumulative distributions on short development inputs in both route settings. It does not rescore every test recording.

@table conformance

### Floating-point diagnostics and a disclosed correction

An initial diagnostic applied a $10^{-3}$ absolute logit tolerance to a comparison involving GPU and CPU arithmetic. It failed on a development probe. We separated numerical backend sensitivity from graph agreement before test scoring. We compare MLX CPU to PyTorch CPU at the original tolerance, load the same terminal weights into both, and report MLX GPU versus CPU separately. Both use two fixed development crops per model. We did not alter a fit, the deployed integer code or any sample to address this discrepancy.

Each trainable tensor must have a finite, nonzero gradient somewhere in the probe. Each level's auxiliary matrix must have moved from initialization. These are activity diagnostics. They cannot show that every scalar matters equally or that the two function classes have the same statistical complexity.

{{graph_note}}

The distribution hashes test the actual probability tables for the selected probes. Matching restored files alone would be insufficient to detect the same error shared by the writer and reader. Portable synthetic vectors also exercise both branches without any music, third-party checkpoint or training environment.

@page Inference

## S6. Uncertainty and paired denominators

A single row of an artist-by-seed matrix contains eight observations from the same recording. A single column shares one fitted model across all recordings in that panel. Treating the cells as independent would ignore both dependencies. We estimated the ratio of totals, preserving pairing at each draw. For $N$ artists and $S=8$ seeds, let $w$ and $v$ be independent multinomial frequency vectors from $N$ uniform draws over artists and $S$ uniform draws over seeds. Each crossed replicate is

$$
G^*=100\left(1-\frac{\sum_{a=1}^{N}\sum_{s=1}^{S}w_a v_s B_{asC}}{\sum_{a=1}^{N}\sum_{s=1}^{S}w_a v_s B_{asP}}\right).
$$

Artist-only intervals set every $v_s$ to one. We reset NumPy PCG64 to 20261220 for each panel. We draw a $50{,}000 \times N$ array of artist indices followed by a $50{,}000 \times 8$ array of seed indices, both in 32-bit integers. All codecs within a panel use those draws. Quantiles interpolate linearly. The two-sided pointwise endpoints are 0.025 and 0.975. For each primary contrast we additionally take $1/120$ and $119/120$, corresponding to a Bonferroni family of three tests at nominal 5%.

@table coverage

The main computation multiplies by draw counts. A second program indexes the original observations explicitly in batches. It checks the means, ratios and resampling results separately. Agreement checks computational consistency. Both programs use the same observations.

### Decision

The all-three claim requires at least 24 primary acts, all prescribed pairs, identical parameter and deployed byte counts within a pair, exact standalone restoration and a strictly positive adjusted lower bound for every codec. The stronger claim requires all three lower limits above 1%. An adjusted upper limit below zero supports a reversal. An interval spanning zero leaves that representation unresolved. Secondary panels, swaps and subsets cannot rescue a failed primary test.

{{decision_note}}

The intervals describe variability under empirical resampling of artists and fitted seeds. They do not address dependence between credited acts with shared musicians, choice of catalogue, codec pretraining or earlier design choices. The crossed bootstrap can overstate variation from interactions. With only eight seeds the tails are especially uncertain.

@page Estimates

## S7. Complete estimates and influence checks

The tables use PN for Pueblo Nuevo, JR for Jamendo reserved, BS for blocSonic and JO for Jamendo original.

@table savings

@table influence

Full unrounded observation records are in each panel's files.csv. The paired artist and seed summaries retain more precision than these printed estimates.

@page Training variability

## S8. Individual training seeds

Each seed initializes one pair per codec. Crops, weights and masks can vary across seeds. Tables S8 and S9 show percentage savings on the same recordings before counting the predictor.

@table seeds1

@table seeds2

The mean in these tables gives each seed equal weight. The main ratio weights seed gains by Past bytes. SD uses divisor seven. Leave-one-seed-out ranges omit one full column at a time.

To count a predictor of size $M$ once per deployment, take the ratio of mean library sizes over $S$ seeds.

$$
G_{\mathrm{install}}=100\left(1-\frac{S M+\sum_{a,s} B_{asC}}{S M+\sum_{a,s} B_{asP}}\right).
$$

We charge the exported file size, excluding memory, shared assets and encoder dependencies. File seeds.csv lists both totals per seed. No run is selected by size.

@page Per-level diagnostics

## S9. Coded levels and routing switches

For a token $x$, let $F$ denote the actual integer cumulative frequency table with $F(0)=0$. Its ideal cost is $-\log_2((F(x+1)-F(x))/F(1024))$. We sum these costs along each level. We preserve the sign of every difference, including increases on the first level.

@table levels

@table reroute

The switches need not be symmetric. Either change can alter the distribution at a prediction head. Neither involves adaptation or selection. We require unchanged level-1 costs on every full file at fixed weights. These intervals are diagnostic.

@page Reader time

## S10. Resident reader timing

Before a timing block, both arms read their own 250-frame development archive twice. Within a panel, artist order is fixed by sorting the digest of the string wf1/cpu/ followed by the source ID. The parity of artist rank, seed index and repetition chooses which model reads first. We rotate codec order by seed and reverse the panel order on alternate seeds. Each paired trial has an independent receipt and includes a verification outside the timed interval.

@table times

@table repeats

We sampled process time in nanoseconds around one unpack call and used a surrounding monotonic clock for wall time. Resident parsing, output allocation, checksums and restoration are inside. Warm-up, opening the file, reading weights, final comparison and synthesis are outside. The reader is single-threaded. The measurements describe this machine and software and may reflect heterogeneous core scheduling. We did not set a CPU noninferiority margin. An interval spanning one is not a test of equivalence.

@page Historical comparison

## S11. Earlier controls and system validation

The earlier comparison used seed 8128, unequal capacity and development-selected checkpoints on 128 artists. We verified all 768 archive reads. Intervals use 20,000 paired artist draws.

@table earlier

{{prior_note}} The secondary profile EC6X saved {{ec6x_original}} on the same files. Both profiles recovered every fixed ECDC file.

@table playback

The local integer port was fastest on this subset. The original validation measured storage. The main paper reports the later playback runs alongside file sizes. Section S14 gives the paired timings.

### Checking the EC6X comparison

We reproduced the hashes of 128 historical EC6X files and one LM control. For each new pair we verified the fixed encoding, all indices and scales before synthesis, and float32 waveform equality. A separate process restored the entire fixed file from EC6X.

@table ec6x_detail

For Δ, draws for original Jamendo (seed 20261220) are independent of each validation sample (20261219). Intervals omit profile selection. {{ec6x_checks}}

@page Source format

## S12. Changing the test audio or the training source

{{format_audit}}

### Frozen SpectroStream predictors

The pilot kept all eight WF1 pairs fixed on 20 tracks from 18 performer groups. We report savings relative to Past.

@table pilot

{{pilot_detail}}

### Training on matched sources

We sorted the 16 matched recordings by a hash of their IDs with a fixed prefix. We used 10 for fitting, two for development and the remaining four with the four primary WAVs for testing. No performer group crossed splits. We retained the final step of 420 updates for two seeds per source. The two lossless fits check repeatability.

@table mini

{{fitting_detail}}

@page Recording pairs

## S13. Reconstructing paired inputs

The same central 180 seconds went through FFmpeg with libmp3lame at 320 kb/s stereo and the native sampling rate. A seekable file with Xing metadata preserved delay and padding information. We decoded with libsndfile. For the four primary WAVs we made FLAC controls. The other 16 had matching label editions. All WAV and FLAC pairs gave identical PCM.

We required matching lengths and zero lag in a search over 4,096 samples in either direction at the loudest second of each third. All normalized correlations exceeded 0.95. We resampled to 48 kHz, applied the gain computed from the original to both versions and checked for clipping before rounding to signed 16-bit samples. P2 reproduced the pilot’s MP3 and PCM digests.

@table paired_tracks

{{pilot_changes}}

### What exactness covers

Within each condition we checked the entire codec container after reading. We reused the original SpectroStream indices only after matching the PCM hashes and checked a fresh encode of both input versions for one control. For P2 we rebuilt both EnCodec versions. The original files matched Table 13 byte for byte. Both systems reproduced the indices, scales and waveform of the corresponding EnCodec version. Lossy conversion changes the signal before EnCodec.

@page Paired inference and playback

## S14. Estimation and playback for DuoRVQ

We fixed P2 after seeing the pilot and original sizes, before measuring MP3 versions in EnCodec. The frozen pair used mode 4519 and group zero. Archive bytes exclude the intermediate MP3 and installed weights.

### Paired change in complete-file savings

We resampled the 18 groups, sorted by ID, with replacement 50,000 times. Each draw sums four byte counts per group. Both analyses initialize NumPy PCG64 with 20261221. Intervals interpolate the 2.5th and 97.5th percentiles and condition on these materials and models.

@table paired_bounds

{{group_detail}}

### Full playback from memory

We warmed both paths on a development recording. P2 balanced the first source and decoder by hashed rank, shifted the second pass by 11 places and reversed both orders for each recording. The clocks cover the resident reader through synthesis. File reads, model loading, output checks and source preparation are excluded.

@table paired_times

{{cpu_context}}

@page Reproduction

## S15. Reproducing the evidence

### EnCodec predictor inventory

{{system_install}}

### Portable checks

Run **make check** to verify the manifest, plans, pairing, inputs and coverage with Python’s standard library. **make tables** uses NumPy to recalculate the matched and EC6X estimates from individual records. Each has a second statistical implementation. **make vectors** builds the reader and tests synthetic networks. **make paper** rebuilds Markdown and PDF from one source using Python and pdfLaTeX.

**make mp3-audit** checks the pilot, the delivered-format manifest, the P2 records and the paper inputs without audio. **make mp3-stats** independently recomputes the paired intervals. The reproduction guide lists the full replay commands.

**make quickstart** downloads pinned codecs and tests six CPU models on generated audio or a local stereo WAV or FLAC. It uses adjacent segments and 16 updates per model. It checks exact recovery and contributes no study observations.

### Full execution

The original workstation used {{runtime}}. The two model environments and the small analysis environment have separate version lists. The full fitting procedure uses MLX on Apple silicon. The CPU implementation also cross-checks the original terminal networks. A changed numerical stack may change the upstream tokens or fitted weights. The reproduction steps reject changes to frozen inputs. **make compare-run** checks regenerated indices, training conditions and final weights. The EC6X guide gives the separate recipe, hashes and replay commands.

{{rerun_note}}

### Additional diagnostics and deviations

After the spectral screen, we compared the strongest candidates at the sample level. We searched channel-wise absolute Pearson correlation within half a second of the coarse lag. The quarantined training copy and historical match yielded correlations above 0.99. The flagged reserved Jamendo pair had spectral correlation {{replica_corr}} and peak waveform correlation {{wave_corr}}. We retained the flag and applied the original sensitivity rule.

The CPU and GPU check (S5), second label (S1) and linked-performer analysis did not change fitting or the primary decision rule. The review kit includes rights, credits, versions and a data dictionary.
