# Paired training design · WF1

Dated 2026-12-20 UTC, before fitting the new predictors. This is a local prospective specification. The earlier 128 excerpts and the single-seed time-versus-prefix measurements were already known. All data from the two new evaluation cohorts remain outside training, validation, tuning and stopping.

## Controlled intervention

Let eⱼ(xₜⱼ) denote a trainable embedding. Both predictors ingest the sum over all levels of the previous frame, shifted by one position, with a learned start vector. They run the same causal temporal backbone, then add one independent affine projection of an auxiliary input at each level to the temporal projection. The same depth blocks and softmax outputs follow. For t > 0, zero-based level j > 0 receives

- **now**, the sum over i < j of eᵢ(xₜᵢ)
- **lag**, the sum over i < j of eᵢ(xₜ₋₁,ᵢ).

At j = 0 both receive the full undropped sum of the previous frame, to keep this matrix active in both arms. At t = 0 all auxiliary inputs are zero. Training crops reset state at their start. Test archives start fresh and run continuously across the excerpt. All levels are generated or read in ascending order. The paired comparison measures the benefit of replacing a specific temporal shortcut with a same-frame shortcut after retraining. The lag arm retains access to all past frames within the receptive field. The result depends on the model family and optimization. It does not identify channel mutual information, a universal optimal predictor, or the cause of the separate system comparison.

## Fixed implementation

Use the three recipes and matching token manifests in ajuste/. Override their previous name and seed. The listed architecture, dropout, geometry initialization, learning rates, weight decay, depth, sequence length, minibatch size and step count apply to both arms. EnCodec has 2,635,264 trainable scalars and 40,000 steps, SpectroStream has 5,268,480 and 22,000, MOSS Nano has 4,537,504 and 18,000. All three are fixed stereo encoder representations with 4, 12 and 16 active levels in order. Fit on 525 tracks, retaining the earlier quarantine of track_0114924. Monitor the same 32 development artists on fixed crops drawn with seed 3377. The only deployment checkpoint is the final step, irrespective of validation score. Save loss logs and report any divergence. If interruption occurs, reuse all complete fits and restart only an unfinished fit from its original seed, retaining partial logs. A numerical failure is reported and precludes a complete-panel conclusion. Do not replace seeds based on outcomes.

## Paired randomness and budgets

Use eight fresh seeds 202701 through 202708 inclusive for **each** codec and arm. Alternate arm order and rotate codec order. Reset NumPy crop sampling, MLX initialization and dropout to the same seed within each pair. Both arms use the same minibatch order, shapes and number of stochastic calls. Compare parameter counts, hashes of initialized tensors, exact crop starts, validation probes, training inputs and final MLX random states. The two independently optimized networks may differ even at the shared first level. Report resolution and execution time separately from training budget. Apple GPU scheduling can affect the last bits of fitted weights. Archive the exports and their checksums.

Optimize mean cross-entropy in bits over all levels and timesteps using AdamW, β₁ = 0.9, β₂ = 0.97, global gradient norm clipped at 1. The first 200 updates linearly increase the rate from 7% of peak, then cosine decay to 8%. No codec gradients, hyperparameter search, data augmentation, model selection, online adaptation, or fitting on test material. Quantize all terminal predictors with the same existing integer exporter. Encode with the same arithmetic coder and mode 256, group 0. Version-1 model kinds 20, 21, 22 denote now and 23, 24, 25 denote lag, in EC, SS, MN order.

## Checks

Before production fitting, a short test on development or synthetic inputs must demonstrate that modifying the current symbol never changes its own logits or those of an earlier symbol. It may change later levels in the same frame only in the now arm after the first frame. Check that previous data affect the control. Test the integer reader separately before the blind measurements. Test cases used for debugging never enter the two held-out evaluations. Freeze a second, detailed analysis and source selection plan before evaluating any new material.
