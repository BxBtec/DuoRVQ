# DuoRVQ weights

| | |
|---|---|
| File | `final_pair320.rvq`, attached to [release v1.0](https://github.com/BxBtec/DuoRVQ/releases/tag/v1.0) |
| Size | 20,568,304 bytes |
| SHA-256 | `129998de5e5d5029247ee244925a371b75bea01773366f726038d5122d65372f` |
| License | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), noncommercial. The MIT license of the code does not cover this file |
| Use | `make weights` downloads it to `salidas/pareto/models/` and checks the hash |

## What it is

The predictor of the DuoRVQ reader. It estimates the probability of each EnCodec index at 48 kHz stereo and 6 kb/s, so that the arithmetic coder can store it in fewer bits. It has two networks, 19,901,816 parameters in total, with matrices quantized to 8 bits. It does not generate or decode audio by itself.

- **Width-320 network**, trained from scratch, with embeddings initialized from the EnCodec codebooks.
- **Network initialized from Meta's language model** for EnCodec 48 kHz (`encodec_lm_48khz-7add9fc3.th`), with an added correction and fine-tuning.

The [recipe of each stage](publicacion/resultados/ec6x/provenance.json) includes configuration and hashes.

## Where it comes from

**EnCodec.** Alexandre Défossez, Jade Copet, Gabriel Synnaeve and Yossi Adi, Meta AI, [High Fidelity Neural Audio Compression](https://arxiv.org/abs/2210.13438) (2022). The [0.1.1 package](https://pypi.org/project/encodec/0.1.1/#license) that distributes the starting model declares CC BY-NC 4.0. We modified it as described above.

**Music.** 525 recordings for training and 32 for development, all from [MTG-Jamendo](https://github.com/MTG/mtg-jamendo-dataset) through [ManyMusic Stimuli](https://zenodo.org/records/17425915). [06_pareto/muestra.csv](06_pareto/muestra.csv) lists the credit and license link of each one, and [fit-ec.csv](publicacion/resultados/cohorts/fit-ec.csv) identifies which were used.

| License clause | Training, 525 | Development, 32 |
|---|---:|---:|
| Noncommercial (NC) | 342 | 27 |
| No derivatives (ND) | 177 | 14 |
| Both | 147 | 12 |

The file contains no recordings, excerpts or encoded music. We state these licenses so that each person can assess their own use.

## Limits

It was evaluated on EnCodec at 48 kHz stereo and 6 kb/s, with three-minute tracks. See the [preprint](preprint/preprint.md). A `.duorvq` file can only be read with this exact predictor.
