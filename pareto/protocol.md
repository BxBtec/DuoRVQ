# EC6X playback and installed bytes

This local follow-up begins after the file sizes in Table 13 and the historical 12-track playback results in Table S15 were known. It leaves the matched WF1 experiment and the original storage decision unchanged. The local timestamp and digests document the order of work. They have no external timestamp authority.

## Question

At fixed EnCodec reconstruction, does the deployed EC6X profile use fewer file bytes, fewer CPU seconds through synthesis and fewer installed predictor bytes than the released EnCodec 0.1.1 language-model path? This is a comparison of two specific implementations. A point can dominate another without lying on a global Pareto frontier.

## Fixed panel and order

Use the 238 validation and 128 historical pairs in publicacion/resultados/ec6x/pairs.csv without replacement. Each excerpt contains exactly 180 s of stereo at 48 kHz. The first stage interleaves the three validation sets. Then run the original panel separately. Within each panel order tracks by SHA-256 of 'duorvq/v1/' followed by the track ID. Alternate which system goes first by within-panel rank, with the starting arm offset by panel index. Interleave by ascending fractional rank. The full first pass defines the estimates.

Repeat twice on the 12 previously selected tracks per panel, using the WF1 repeated set (hash prefix 'wf1/cpu/') for the three validation sets and the historical playback subset for original Jamendo. Reverse the within-pair order on the second pass. Rotate panel order within ties between passes. Report a separate sensitivity using each track's median over its three observations. Keep every complete pair, including ties, outliers and losses. Never select readings by speed. Recheck receipts and warm both systems on every restart. An interrupted pair has no receipt and is repeated in full.

## Measurement

Use one serial process with CPU inference, one PyTorch intra-op and inter-op thread and single-thread settings for BLAS. Cache the official EnCodec 48 kHz model, the original LM and the EC6X bundle. Start from complete archives already in memory. The baseline calls the released encodec.decompress on the official LM archive. EC6X first unpacks RVQ1 to ECDC with the resident native library and then calls encodec.decompress on those fixed bytes. Both calls include synthesis, output allocation and all parsing and integrity checks on the decoding path. Exclude startup, model and file loading, hashing the outputs, streaming I/O and audio-device playback. Disable Python cyclic collection only for a timed pair. Use process_time_ns for CPU and monotonic_ns for elapsed time. No other campaign of model fitting, audio inference or timing runs concurrently. The workstation is not isolated from ordinary OS activity.

Warm up on the first development entry in the locked EnCodec fit manifest. Regenerate its archives if missing from fixed inputs or the authorized source. Warm-ups do not count. Reject a missing or changed input, implementation change during a run, invalid duration, nonfinite output or decoded waveform hash mismatch. Check both channel-major float32 outputs against the independent reference after timing. No calibration or refitting on evaluation tracks.

## Estimates and decision

Report the ratio of sums as 100 × (1 − EC6X / LM) for bytes, CPU and elapsed seconds. Give matched counts, aggregate seconds, realtime factors, and medians of per-file times. For a single validation library sum only the three validation panels. Use paired artist bootstrap within each collection, 50,000 draws from NumPy default_rng(20261221), ascending artist ID, linear quantiles. Report pointwise 95% intervals. For a joint check of two sampled metrics in three validation sets, use the two-sided Bonferroni intervals with tails 1/240 and 239/240. This is a supplementary, retrospective check on the file metric. It does not replace the three-contrast intervals in Table 13. Group linked performers in a separate sensitivity, resampling the summed pairs of each group. Also report the sign by first decoder and the repeated subset. No resampling of deterministic package sizes.

The pairwise point comparison requires strictly smaller totals in all three costs, with all outputs matching. Require positive adjusted lower bounds for bytes and CPU on each validation panel and a smaller distributed predictor for a supported three-collection claim. Elapsed time, repeat summaries, original Jamendo and grouping checks are descriptive. No claim of portability to other hardware, runtimes, precision or music populations.

## Accounting for weights

Count the deployed predictor file once, including all experts and metadata. Also report installed model totals including the shared EnCodec checkpoint once per installation. Exclude runtimes, compiled code, caches, RAM and training artifacts. Report learned scalar counts and the FP32 payload of just the transformer and the first four embedding and output heads called by the original LM. The full LM ships with 16 heads. A four-head tensor budget is a sensitivity, not an officially distributed file or a timed implementation. Do not equate fewer serialized bytes with fewer learned parameters. Neither system is an end-to-end lossless codec for the input music.
