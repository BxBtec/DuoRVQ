@page Main result

# When does within-frame context save bits in neural audio recoding?

@byline

## Abstract

Can previously decoded indices in a frame reduce storage at fixed model capacity? We trained eight predictor pairs for each of three frozen stereo codecs on Jamendo MP3 at 320 kb/s. One branch used lower levels of the current frame, the other the same levels one frame earlier. All {{archives}} archives restored the indices and side data. {{primary_abstract}} {{primary_decision}} {{replication_abstract}} {{format_abstract}} {{cpu_abstract}} {{ec6x_abstract}} {{duo_abstract}}

@figure main

## What is gained by reading in order?

Suppose a music library already stores the indices produced by a neural codec. A better probability model can shrink the files while preserving every index the audio decoder will receive. One source of predictability is the order of indices within a frame. A model that predicts all indices in parallel from earlier frames forgoes this information [@encodec]. Using it requires the reader to wait for earlier indices in each frame.

We compare the ordered prefix with a past-only shortcut at equal capacity in the same serial reader (Figure 1). We also test a complete EnCodec storage system against the published implementation. Its total saving cannot identify the contribution of any one component.

@page Background

## 1. What an ordered prefix can tell us

### The closest precedents

In residual vector quantization, successive codebooks refine a latent vector [@soundstream]. The residual can depend on earlier choices. EnCodec sums the previous frame's embeddings and predicts all current levels in parallel for speed (Sec. 3.3 in [@encodec], implementation in [@encodecimpl]).

LMCodec already entropy-codes coarse SoundStream tokens using earlier levels of the current frame and the past (Eq. 1 in [@lmcodec]). Its receiver generates the fine tokens. SoundSpring couples coding to packet-loss recovery [@soundspring]. It entropy-models only fine tokens, conditioning on coarse tokens and, for some slices, on key slices. Tokens in one slice are modeled in parallel. Here we entropy-code every selected level and require exact recovery of the complete sequence.

Hemimy exploits predictable continuations of repeated scalar grids, stores exceptions, and selects a coding mode per file [@hemimy]. That study measures complete files, including gains from changing the temporal context for first indices. We compare fixed routing rules in vector quantizers without file-wise selection. BAMU and UniAdapt allocate a variable prefix of refinements under a bit budget [@bamu,uniadapt]. Our question holds the depth and every index fixed.

Related architectures appear in generation. The RQ-Transformer builds a depth input from the sum of preceding code embeddings at one image location [@rq]. MusicGen explores schedules for generating codebooks [@musicgen]. Moshi separates a temporal network from a smaller depth transformer [@moshi]. We study a level-specific affine projection of the sum. Our contribution is a controlled measurement across three representations with a matched temporal branch, multiple seeds and complete-file verification.

### What is identifiable

Let $X=(X_1,\ldots,X_K)$ denote a frame and $H$ its past. Use Shannon entropies and mutual information with logarithms to base two. A predictor that treats the levels as conditionally independent given $H$ and an ordered chain predictor can have different ideal limits. Their difference, in bits, is conditional total correlation [@watanabe].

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

@page Intervention

## 2. Two matched branches

At each frame $t$, both models sum learned embeddings $e_i(x_{t-1,i})$ of all levels of the preceding frame. A causal temporal network processes that input once, with a learned start vector at the first frame. A separate projection in each level's head supplies a second input. Only its time index changes across arms (Figure 2).

@figure routing

For one-based level $j>1$ after the initial frame, the past (P) and current (C) inputs to the auxiliary projection are

$$
u^P_{t,j}=\sum_{i<j} e_i(x_{t-1,i}),\qquad
u^C_{t,j}=\sum_{i<j} e_i(x_{t,i}).
$$

At level 1 both receive the undropped sum of the entire previous frame, keeping that projection active. At the first frame all auxiliary inputs are zero. Each head adds its projected input to an affine map of the temporal state, applies level-specific residual blocks and predicts 1,024 logits. The two branches use the same reader, which updates prefix buffers after each symbol. The control can exploit level order in the past, including a shortcut around the temporal network.

@table models

### Matching the optimization

We initialized embeddings and output weights from a common projection of each codec's codebooks. A temporal residual stack precedes causal attention with linear distance biases [@alibi]. Within each row of Table 1, both arms use the same dropout, context, training crops and optimizer schedule. We minimized mean cross-entropy over all levels with AdamW [@adamw] and gradient clipping. We reset state at training crop boundaries and once per archive at evaluation.

Within each of eight seed pairs per codec, we checked hashes of the initial tensors, crop offsets, validation probes and random states at monitoring steps. We rotated codec order and alternated branch order. Each run supplied its terminal weights regardless of validation performance. Each trained predictor can change its use of the backbone. In particular, the level-1 distributions may differ after retraining even though their inputs obey the same rule.

@page Data

## 3. Music, exclusions and independence

### Fitting and development

We used the Jamendo portion of ManyMusic Stimuli with MTG-Jamendo identifiers and file hashes [@mtg,many]. In a pre-existing split of 525 artist IDs, artist hashes assigned 128 to an exploratory test and 32 to development. Among 532 candidate training recordings, three exact duplicate files and three single-channel files were removed. An acoustic audit also identified the same performance under two names. We quarantined the training copy. The final fit used 525 MP3 excerpts by 362 artists (26.25 hours) and 32 separate development excerpts, all at 320 kb/s. No new evaluation recording entered fitting or stopping.

@table samples

### Primary external sample

We screened the Pueblo Nuevo catalogue [@pueblo]. Of 287 entries, 131 met the initial release, format and licence filters. We required a specific mastering credit, consistent CC BY-NC-SA terms and an original label-linked lossless edition. After checking credits and keeping the first eligible release per primary act, 65 remained. The first qualifying track in case-folded filename order had to be integer FLAC or PCM WAV at 16 bits or more, at least 44.1 kHz, with two nonidentical channels. Format, channel count and duration each eliminated one release.

Here a lossless master means a label-supplied lossless release with a documented mastering credit. Source sessions, lossy ingredients and processing history are unknown. Of 22 companion editions checked, 16 yielded identical full-track PCM, five differed and one had an ineligible floating-point format. We retained all primary recordings under the original rule.

### Replications and overlap

The reserved Jamendo sample used new artist IDs, recordings and albums from the same MP3 source. One of 128 candidates was mono. The additional label, blocSonic Originals [@bloc], yielded 52 candidates from 156 releases. Three had no track long enough. Only 28 of the 49 eligible FLAC releases had a specific mastering credit. This replication was added after the primary plan, before retrieving its audio or scoring any new panel.

We compared artist names and known aliases, source and clip digests and spectral profiles. Fifteen 12-second queries per excerpt screened for correlated passages with at least 20 seconds of overlap after alignment. Neither label crossed the exclusion threshold of 0.80. We retained one flagged Jamendo replication item under its prior rule and report a sensitivity without flagged or dual-mono recordings. Shared personnel, alternate versions and exposure during upstream codec training remain possible.

@page Methods

## 4. From indices to measured bytes

### Fixed representations

We took one central 180-second excerpt per act in Table 2, resampled to 48 kHz stereo, attenuated peaks above 0.88 by a constant factor and rounded to signed 16-bit samples. Each codec defined one fixed byte string per excerpt [@encodec,spectrostream,magenta,moss]. Both arms and all seeds used that identical string (Table 3).

@table containers

We preserved EnCodec's packet boundaries and scale words. The other two streams use local fixed-width wrappers. Every alphabet has 1,024 symbols. Each predictor export stores signed 8-bit matrix and embedding entries with integer scales. A deterministic integer reader reproduces the writer's positive symbol frequencies. One arithmetic-coded segment spans the excerpt. Both arms use a common 28-byte envelope plus compact side information. We count those bytes, payload, termination and padding. We use no per-track fitting, model selection or adaptive policy.

### Verification and cost

Each archive must regenerate the entire reference byte string in a fresh command-line process supplied only the archive and its prescribed predictor. We compare both content and SHA-256. We also test corrupted and truncated archives, wrong predictors, causal perturbations, scalar and accelerated implementations, and an independent NumPy decoder on development inputs. The supplement records the checks and the distinction between floating-point training and integer deployment.

### Inference

Write $B_{asr}$ for complete bytes for artist $a$, seed $s$ and route $r$. For each codec we compare expected total bytes under a uniformly chosen seed. The relative saving is positive when Current uses fewer bytes than Past.

$$
G=100\left(1-\frac{\sum_{a,s}B_{asC}}{\sum_{a,s}B_{asP}}\right).
$$

We resampled artist rows and seed columns independently with replacement, retaining the full Cartesian product and pairing [@owen,eckles]. We used the same 50,000 draws across codecs within a sample. We report percentile intervals with seeds fixed and with both axes resampled. Only Pueblo Nuevo determines the joint claim. It requires at least 24 acts, complete paired data, exact restoration, equal active parameter counts and equal installed sizes. Each two-sided 98⅓% crossed interval must lie above zero for a directional result and above one percentage point for the stronger claim. This Bonferroni rule addresses three primary contrasts. The intervals are approximate, especially with eight seeds and nonrandom catalogue coverage.

@page Main estimates

## 5. Complete-file results

### Primary external test

{{primary_result}} The ratio weights acts by their Past bytes. Artist counts give one vote per act.

@table primary

@table variation

{{primary_variability}} Table 5 gives ranges after omitting each act or seed in turn.

### Replications and the original comparison

@table replications

{{replication_result}} {{format_near}}

@page Level analysis

## 6. Which levels account for the difference?

We summed $-\log_2 p$ over observed symbols using the coder’s integer frequencies. Positive differences in Figure 3 and Table 7 favor Current. Even at level 1, where the prefix is empty, retraining can change predictions through the shared temporal network.

@figure depth

@table mechanisms

{{depth_result}} Framing cancels within pairs. Ideal and stored savings differed by less than 0.3 bits per file on average.

### Holding a fitted network fixed

On Pueblo Nuevo we switched each predictor’s input (Table 8). Only the route tag and predictor identifier changed in its export. The weights, indices, coder and cost at level 1 stayed fixed.

@table swaps

{{swap_result}} A switch can take a model outside its training distribution. Table 4 gives the comparison after retraining.

@page Resource cost

## 7. What the reader and the installation cost

### One-thread decoding

After warmup on development data we timed the conversion of resident archives to reference containers, including parsing and integrity checks. Loading, disk access, external comparison and waveform synthesis were excluded. Each pair ran consecutively in rotated order on one {{chip}}. No other study job ran during timing.

@table cpu

The first-pass medians in Table 9 describe a typical read. A ratio above one means more time for Current. Intervals use crossed resampling. Repeat uses the median of three reads per cell for 12 predetermined acts per sample.

{{cpu_detail}} Both routes use one serial implementation. Scheduling and caching matter for small differences. A parallel reader might exploit the independence of the temporal model’s heads.

### Counting the predictor once

@table installed

In Table 10, adding one equal-sized predictor per library preserves the absolute byte difference. The relative change depends on library size. Each seed represents a separate deployment with the same base codec already installed.

{{tradeoff}}

@page Robustness

## 8. Robustness and earlier results

### Alternative inclusion rules

The subsets in Table 11 use the same trained models. They are descriptive and cannot change the primary decision. For the energy screen we required the 17–20 kHz band to exceed −65 dB relative to 0.1–15 kHz in the native excerpt. Frequency content is an imperfect proxy for source history. Linked groups retain one act per set of identified performers.

@table sensitivity

{{subset_result}} Even identical distributed copies could descend from the same lossy source. Genre tags describe releases and cannot establish a cause.

### Why the earlier comparisons answer different questions

@table prior

The first three rows of Table 12 compare a temporal predictor with a larger one that adds a prefix projection. Each comparison used a single seed and changed capacity. The last row compares EnCodec’s official language model (LM) with EC6P, the primary profile chosen before historical scoring. It changes model width, weights, framing and online adaptation. All four rows use the same 128 Jamendo artists. None enters the matched decision. Table 13 follows up EC6X, a secondary profile.

@page EnCodec system validation

## 9. DuoRVQ versus Meta’s EnCodec language model

We call the EC6X profile DuoRVQ. On original Jamendo it saved **{{ec6x_original}}** against the official LM in EnCodec 0.1.1 [@encodecimpl]. We chose this two-predictor profile for validation after seeing that result and the matched study. We fixed a separate protocol before scoring either system on the three remaining samples. Both used the same four-level, 48 kHz stereo representation at a nominal 6 kb/s.

### What changed in EC6X

EC6X pairs a predictor of width 320 with a network initialized from Meta’s LM and fine-tuned jointly with a level-specific correction. It mixes their logits separately for each level, updating the mixing weight after each symbol. Frequency calibration and repetition handling also adapt within each recording. One arithmetic stream spans the track. The official coder restarts per segment.

@table ec6x

{{ec6x_status}} We used 20,000 paired bootstrap resamples of artists per collection and a Bonferroni correction for the three validation contrasts. Overlap does not establish equality. Table S16 accounts for uncertainty on both sides.

@figure ec6x

### What a library stores

{{ec6x_storage}} Weight formats and precision differ. Each validation pair recovered the same indices and scales and yielded identical float32 audio with the shared synthesizer. Because the predictors, adaptation and framing all changed, this contrast cannot isolate the effect of the prefix.

@page Paired source test

## 10. What changes after an MP3 round trip?

The fitting material and both Jamendo samples arrived as MP3 at 320 kb/s. The labels supplied WAV or FLAC. We used all 20 Pueblo Nuevo recordings with a WAV and a lossless control, irrespective of the original result. Four had primary WAVs and 16 had matching WAV and FLAC editions.

We compared each 180 s original with the same excerpt encoded once with LAME at 320 kb/s and decoded before the neural codec. Gain, alignment and predictors stayed fixed. Each saving is 100 times one minus the ratio of total file bytes to the corresponding reference total.

@table paired

### Two comparisons on the same recordings

{{format_result}} {{system_result}} {{system_change}}

The paired interval includes zero. We found no evidence that MP3 widens DuoRVQ’s lead and did not test equivalence. The SpectroStream pilot preceded this follow-up (P2). Both reuse 20 tracks and leave the primary decision intact. We did not transcode blocSonic. The MP3 step changes the audio. Exactness refers to decoding the same neural representation within each input condition.

@figure source

@page System costs

## 11. Does DuoRVQ reduce all three costs?

The matched study held the reader fixed. We timed both systems through synthesis on one Apple M5 Max thread across four collections (P1) and in the paired MP3 trial (P2). Files and models were resident. We excluded loading, output checks and MP3 conversion.

@table paired_cost

{{system_read}} {{p1_means}}

### Uncertainty across recordings

P1 measured 366 tracks and repeated 12 per collection twice. We used the first pass and 50,000 paired artist resamples per collection. Bonferroni intervals for the six validation estimates use quantiles 1/240 and 239/240. The joint rule also required a smaller installed predictor and exact decoding.

@table p1_joint

{{p1_joint}}

### What the comparison covers

{{model_comparison}}

DuoRVQ has more parameters. It uses native integer code while the official LM runs through Python and PyTorch. A local integer port used less CPU on a 12-track subset with larger files on average (Table S15). Our comparison covers two implementations on this machine. It cannot establish a global Pareto frontier.

@page Interpretation

## 12. Interpretation and limits

{{discussion}}

### Scope of generalization

The main sample uses one fixed excerpt per act. Our artist and signal checks may miss shared performers, samples and alternate versions. Repertoire, production and source format vary by catalogue.

### How much can input format explain?

Current beat Past on all 20 MP3 versions in SpectroStream. WAV and FLAC gave identical PCM in our controls. An MP3 pass changed the input to both codecs. It cannot tell us how a release was produced, why the full catalogues differed or whether listeners would hear the change.

{{training_short}} The trial used fewer updates and much less music. Neither EnCodec system was retrained.

### Other limits

Eight seeds limit inference on training variability. Crossed intervals can be conservative and omit architecture search. Different baselines, level orders or budgets could change the result.

Three-minute excerpts amortize overhead. We did not test short files, random access, packet loss, live deadlines, parallel decoding or perceptual quality.

### Evidence and reproducibility

{{verification}} The review kit includes code, measurements, exclusions and versions. Its hashes lack an independent timestamp. Full reproduction requires authorized music and weights. The short test accepts generated or local audio.

### Conclusion

{{conclusion}} {{format_conclusion}} {{ec6x_conclusion}}

### Acknowledgments

OpenAI ChatGPT contributed to the exploratory work. OpenAI Codex assisted with the study design, source review, implementation, execution and analysis, and drafted the text, figures and tables throughout this manuscript and supplement. This private draft awaits human review.

@page References

## References

@references
