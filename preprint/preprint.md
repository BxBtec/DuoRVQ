# DuoRVQ: an exact entropy recoder for EnCodec at 48 kHz

**Preprint** · Lautaro Barceló ([github.com/lauutt](https://github.com/lauutt)) · December 2026 · Not peer reviewed

## Abstract

EnCodec stores music as a sequence of discrete indices and ships an optional language model that compresses them further. DuoRVQ replaces that model. It mixes two causal predictors, adapts within each recording and writes one arithmetic-coded stream per track. The original EnCodec indices and scales come back exactly, so the decoded audio is identical. We compared it with the official model of EnCodec 0.1.1 on 48 kHz stereo at a nominal 6 kb/s. Over 238 validation tracks from three collections, DuoRVQ files were 12.58% smaller in total, and smaller on every track. Savings per collection ranged from 10.40% to 13.52%, below the 14.46% seen on the music used during development. The predictor has more parameters than the official one, stored in quantized form. The gain combines several changes, and this work does not separate them. Code, measurements and weights are available.

## 1. Introduction

EnCodec [[1](https://arxiv.org/abs/2210.13438)] is a neural audio codec: an encoder and a residual vector quantizer turn each frame into a few indices, and a decoder synthesizes audio from them. Stored as fixed-width numbers, those indices still contain redundancy. The public release [[2](https://pypi.org/project/encodec/0.1.1/)] includes a language model (LM) that estimates the probability of each index from the past and feeds an arithmetic coder.

DuoRVQ is a drop-in alternative for that last step. It takes the fixed EnCodec file, writes a shorter one and later restores the original byte for byte. Nothing about the sound changes with respect to EnCodec. The loss of the EnCodec encoding itself remains.

The question here is practical: how many bytes does a complete system save against the one that EnCodec ships, on music that played no part in building it? We fixed the comparison, the recordings and the decision rule before measuring the three validation collections (Figure 1).

![DuoRVQ files were smaller on all 366 tracks. Savings vary widely between tracks of the same collection](figures/tracks.svg)

**Figure 1. Bytes saved by DuoRVQ on every track** Each dot is one track, ordered by its saving against the official EnCodec LM. The dashed line marks the total saving of each collection. Jamendo original was used during development. The other three are the validation.

## 2. Related work

Residual vector quantization refines a latent vector with successive codebooks [[3](https://arxiv.org/abs/2107.03312)]. EnCodec's LM sums the embeddings of the previous frame and predicts all levels of the current one in parallel [[1](https://arxiv.org/abs/2210.13438), [2](https://pypi.org/project/encodec/0.1.1/)].

LMCodec entropy-codes the coarse tokens of SoundStream conditioned on earlier levels of the same frame, and generates the fine tokens at the receiver [[4](https://arxiv.org/pdf/2303.12984#page=2)]. SoundSpring couples entropy models with packet-loss recovery [[5](https://arxiv.org/pdf/2501.12696#page=5)]. Hemimy recodes the indices of a frozen neural codec exactly and chooses a coding mode per file [[6](https://arxiv.org/abs/2610.20471)]. DuoRVQ belongs to this last family: every index is kept and recovered. It uses one fixed configuration for all files.

Reading levels in order inside a frame is therefore an established idea, and we do not claim it. Whether it helps by itself is a separate question. The companion preprint measures it with pairs of predictors of equal size on three codecs, and finds that it does not always help [[7](https://github.com/BxBtec/within-frame-context)].

## 3. The system

**Two predictors.** The first is a causal network of width 320 trained from scratch. The second starts from Meta's published LM, adds a correction and is then fine-tuned. Both use the past and the lower levels of the current frame.

**Mixing.** For every index the reader interpolates the logits of both predictors. Each level starts with equal weights and updates its own mixing weight after each decoded symbol.

**Adaptation.** Frequency calibration, an adaptive log-linear filter and a memory of repetitions also adjust during the track. The reader rebuilds all of this state from what it has already decoded, so none of it is transmitted. State resets at every track.

**One stream.** The official coder restarts for every one-second EnCodec segment. DuoRVQ writes a single arithmetic stream per track, plus the scales in compact form, headers and checksums.

**Integer reader.** Matrices are quantized to 8 bits, and the probability path uses integer arithmetic in C++. Writer and reader must compute the same probabilities, and integers make that reproducible.

We trained on 525 Jamendo excerpts with 32 more for development, all 320 kb/s MP3s from ManyMusic Stimuli [[8](https://github.com/MTG/mtg-jamendo-dataset), [9](https://zenodo.org/records/17425915)]. The supplement gives the recipe of each stage. In the code and data files this configuration is called EC6X.

## 4. How we compared

Both systems received the same EnCodec files: four levels, 48 kHz stereo, nominal 6 kb/s, from the central 180 seconds of each recording. The reference is the unmodified `encodec` 0.1.1 package with its official LM.

**Validation collections.** Reserved Jamendo has 127 MP3s by artists absent from training. Pueblo Nuevo [[10](https://pueblonuevo.cl/catalogo/)] has 62 lossless releases and blocSonic [[11](https://blocsonic.com/releases/type/originals/1/)] has 49. Each credited act contributes one track. A fourth sample, Jamendo original, has 128 tracks. We chose this configuration after seeing its result there, so we report that sample as development evidence and keep it out of every validation total.

**Measure.** The saving is $100\,(1-\sum B_{\mathrm{Duo}}/\sum B_{\mathrm{LM}})$ over complete files, with every header, scale and checksum. Predictors are counted separately, in Section 6.

**Exactness.** For every validation track we decoded both files, compared all indices and scales, and checked that the float32 waveforms were identical. A separate process restored the DuoRVQ files.

**Uncertainty.** We resampled artists 20,000 times per collection. The rule required the three intervals, adjusted to 98⅓% by Bonferroni, to lie above zero. The protocol was fixed locally, with hashes but no public registration.

## 5. Results

**Table 1. File size against the official EnCodec LM at identical reconstruction**

| Collection | Tracks | LM (B) | DuoRVQ (B) | Saved (%) | 95% | Adjusted 98⅓% | Smaller |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Jamendo reserved | 127 | 95,675 | 82,743 | 13.52 | [12.71, 14.38] | [12.53, 14.57] | 127 |
| Pueblo Nuevo | 62 | 95,329 | 83,387 | 12.53 | [11.24, 14.01] | [10.99, 14.36] | 62 |
| blocSonic | 49 | 102,872 | 92,174 | 10.40 | [9.55, 11.30] | [9.36, 11.53] | 49 |
| Jamendo original | 128 | 94,050 | 80,451 | 14.46 | [13.49, 15.56] | – | 128 |

*Mean bytes per 180-second track. Jamendo original is development evidence. Smaller counts the tracks on which DuoRVQ produced the smaller file.*

The three validation collections met the rule. Together, 11.9 hours of audio went from 23,101,845 to 20,194,811 bytes, a saving of 12.58%. DuoRVQ was smaller on 238 of 238 tracks.

Savings fell outside the development sample: by 0.94 percentage points on reserved Jamendo, 1.93 on Pueblo Nuevo and 4.06 on blocSonic. The median per-track savings were 12.11%, 11.79% and 9.68%. A few tracks save much more than the rest and raise the totals (Figure 1).

**After an MP3 pass.** The predictors were trained on MP3s, so we encoded 20 Pueblo Nuevo recordings once at 320 kb/s and repeated the comparison. The saving went from 12.28% to 12.26%, a change of −0.021 points with a 95% interval of [−0.051, +0.008]. DuoRVQ was smaller on all 20 in both versions. This check is exploratory and did not test equivalence.

## 6. What the predictor occupies

**Table 2. Size of the predictors**

| | Official LM | DuoRVQ |
| --- | ---: | ---: |
| Parameters | 8,986,584 | 19,901,816 |
| Installed file (B) | 35,981,157 | 20,568,304 |
| LM reduced to the four levels in use, float32 (B) | 16,226,784 | – |

*The third row is a calculation from tensor shapes. No such file is distributed, and we did not run it.*

DuoRVQ has more than twice as many parameters. Its file is smaller because the matrices are quantized and because the official LM ships 16 levels in float32, of which this rate uses four. Counting only those four, the LM would take less space than DuoRVQ, even without quantizing it. The smaller installed file reflects how each model is packaged.

Counting one copy of the predictor, the validation library takes 40,763,115 bytes with DuoRVQ and 59,083,002 with the LM as published.

## 7. Decoding time

DuoRVQ's reader is written in C++. The reference runs in Python and PyTorch. The times below compare those two programs on one machine. They do not show that the method is faster.

**Table 3. Process CPU time from file to waveform**

| Collection | Tracks | CPU saved (%) | Adjusted (%) |
| --- | ---: | ---: | ---: |
| Jamendo reserved | 127 | 49.25 | [48.79, 49.83] |
| Pueblo Nuevo | 62 | 49.34 | [48.74, 50.05] |
| blocSonic | 49 | 49.33 | [48.67, 50.20] |

*One thread on an Apple M5 Max, models and files in memory, synthesis included. Intervals are adjusted for six contrasts.*

Over the 238 tracks the mean was 21.80 s of CPU per three-minute track, against 42.99 s for the reference. On an earlier subset of 12 tracks, our own integer port of the LM took a median of 12.51 s and DuoRVQ 21.34 s. That port was both faster and smaller than DuoRVQ, and its files were larger on average (Table S3). An optimized version of the official LM could change this comparison.

## 8. Limits

* **The changes are not separated.** Predictors, training, mixing, adaptation and framing all differ from the reference. The 12.58% belongs to the whole system. In particular, it does not measure the value of within-frame context, which is the subject of the companion preprint [[7](https://github.com/BxBtec/within-frame-context)].
* **One codec and one rate.** Everything here is EnCodec at 48 kHz stereo and 6 kb/s.
* **Three-minute excerpts.** Long tracks dilute headers and give the adaptation time to act. We did not test short files.
* **One stream per track.** There is no random access. We did not test packet loss, live use or parallel decoding.
* **No listening test.** The output is identical to EnCodec's, and we did not evaluate how EnCodec sounds.
* **Unknown overlap.** We checked our samples against each other, but not against the data used by Meta to train EnCodec and its LM.

## 9. Conclusion

On the same EnCodec representation, DuoRVQ wrote smaller files than the official LM on all 238 validation tracks, 12.58% fewer bytes in total. The advantage held on three collections and was smaller than during development. It comes from a larger predictor and several changes made together. Which of them matter most remains open.

## Code, data and weights

The [repository](../README.md) contains the reader, the training code, the protocols and every individual measurement. The fitted predictor is published separately under CC BY-NC 4.0. [Its card](../WEIGHTS.md) describes origin, training data and terms. The [supplement](supplement.md) gives the methods in detail. Recordings, encoded indices and Meta's checkpoints are not redistributed. We have not repeated the full training in a second environment.

## Credits and use of AI

Lautaro Barceló created and directed the work: the question and priorities, the validation against Meta's LM on the other collections, the comparison of decoding time and model size, the MP3 check on the same recordings, the scope, and publication, including the weights.

OpenAI ChatGPT contributed to the exploratory work. OpenAI Codex assisted with the study design, source review, implementation, execution and analysis, and drafted the original text, figures and tables. Claude (Anthropic) assisted in separating that manuscript into two preprints and editing this one. AI tools are not authors.

## References

1. Alexandre Défossez, Jade Copet, Gabriel Synnaeve and Yossi Adi (2022). [High Fidelity Neural Audio Compression.](https://arxiv.org/abs/2210.13438) arXiv:2210.13438.
2. Meta AI (2022). [EnCodec implementation, model and compression routines.](https://pypi.org/project/encodec/0.1.1/) Software, release 0.1.1.
3. Neil Zeghidour et al. (2021). [SoundStream: An End-to-End Neural Audio Codec.](https://arxiv.org/abs/2107.03312) arXiv:2107.03312.
4. Teerapat Jenrungrot et al. (2023). [LMCodec: A Low Bitrate Speech Codec With Causal Transformer Models.](https://arxiv.org/pdf/2303.12984#page=2) IEEE ICASSP, Sec. 2.2.1, Eq. 1.
5. Shengshi Yao et al. (2025). [SoundSpring: Loss-Resilient Audio Transceiver with Dual-Functional Masked Language Modeling.](https://arxiv.org/pdf/2501.12696#page=5) IEEE Journal on Selected Areas in Communications, preprint p. 5.
6. Youssef Hemimy (2026). [Quantizer Redundancy and Exact Index Recoding in a Frozen Neural Audio Codec.](https://arxiv.org/abs/2610.20471) arXiv:2610.20471.
7. Lautaro Barceló (2026). [When does within-frame context save bits in neural audio recoding?](https://github.com/BxBtec/within-frame-context) Preprint, github.com/BxBtec/within-frame-context.
8. Dmitry Bogdanov et al. (2019). [The MTG-Jamendo Dataset for Automatic Music Tagging.](https://github.com/MTG/mtg-jamendo-dataset) Machine Learning for Music Discovery Workshop at ICML.
9. Seung-Goo Kim et al. (2025). [ManyMusic: An Open-access Music Audio Dataset for Human Experiments on Musical Emotions.](https://zenodo.org/records/17425915) HCMIR, stimuli at Zenodo 17425915.
10. Pueblo Nuevo Netlabel (2026). [Catálogo.](https://pueblonuevo.cl/catalogo/) Label catalogue, snapshot of 20 December.
11. blocSonic (2026). [Originals.](https://blocsonic.com/releases/type/originals/1/) Label catalogue, snapshot of 20 December.
