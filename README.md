# DuoRVQ

DuoRVQ makes music files compressed with Meta's [EnCodec](https://github.com/facebookresearch/encodec) **12.58% smaller than EnCodec's own language model does**, and gives back exactly the same audio.

**Created and directed by [Lautaro Barceló](https://github.com/lauutt).** [Who did what](#credits).

[Preprint](preprint/preprint.pdf) ([Markdown](preprint/preprint.md)) · [Supplement](preprint/supplement.pdf) ([Markdown](preprint/supplement.md)) · [Weights](WEIGHTS.md) · [Reproduce it](REPRODUCE.md) · Companion study: [within-frame-context](https://github.com/BxBtec/within-frame-context)

*Preprint, December 2026. Not peer reviewed.*

## The result

EnCodec turns audio into indices, and an optional language model (LM) compresses them. DuoRVQ replaces that last step. It is an entropy recoder: it stores the same indices in fewer bytes and restores them bit for bit. The only loss is the one EnCodec already introduced.

| Collection | Tracks | Official LM (B) | DuoRVQ (B) | Bytes saved | Smaller files |
|---|---:|---:|---:|---:|---:|
| Reserved Jamendo | 127 | 12,150,750 | 10,508,315 | 13.52% | 127/127 |
| Pueblo Nuevo | 62 | 5,910,374 | 5,169,984 | 12.53% | 62/62 |
| blocSonic | 49 | 5,040,721 | 4,516,512 | 10.40% | 49/49 |
| **Validation, all three** | **238** | **23,101,845** | **20,194,811** | **12.58%** | **238/238** |
| Original Jamendo, used in development | 128 | 12,038,414 | 10,297,737 | 14.46% | 128/128 |

Three-minute stereo tracks at 48 kHz, EnCodec at a nominal 6 kb/s, against the official LM of EnCodec 0.1.1. Original Jamendo guided the choice of the system, so it does not count as validation.

![Bytes saved by DuoRVQ on each of the 366 tracks, by collection. All are positive.](preprint/figures/tracks.svg)

**After an MP3 pass.** On 20 Pueblo Nuevo recordings already in the study, one 320 kb/s MP3 round trip moved the saving from 12.28% to 12.26%, a change of -0.021 points with a 95% interval of [-0.051, +0.008]. DuoRVQ was smaller on all 20 in both versions. [Details](pareto/mp3/REPORT.md).

## Use it

You need Python 3.12, Make, a C++17 compiler and curl. It was tested on an Apple silicon Mac.

```sh
make setup                      # pinned environment and Meta's EnCodec models
make weights                    # DuoRVQ predictor, 20.6 MB, checked by SHA-256
make compress AUDIO=song.flac   # writes song.duorvq
make restore FILE=song.duorvq   # writes song.restored.wav
```

The input is a stereo WAV or FLAC. `compress` runs EnCodec at 6 kb/s, which is lossy, then DuoRVQ, and checks that the file restores before writing it. `restore` returns the EnCodec output as a 48 kHz float32 WAV. Audio stays on your computer. `make compare-audio AUDIO=song.flac` compares the size with the official LM on one recording.

The weights are for **noncommercial use** (CC BY-NC 4.0). [WEIGHTS.md](WEIGHTS.md) explains where they come from.

To check the published numbers without audio or weights, run `make check`. `make tables` recomputes every estimate with NumPy, and `make smoke` tests the reader with synthetic weights. [index.html](index.html) shows the measurements track by track, in Spanish and English. Download it and open it in a browser.

## Limits

**More parameters, smaller file.** DuoRVQ has 19,901,816 parameters and the official LM 8,986,584. The installed file is smaller (20,568,304 against 35,981,157 B) because its matrices are quantized and the LM ships 16 levels in float32. Counting only the four levels used here, the LM would take 16,226,784 B, less than DuoRVQ.

**CPU time is not a method comparison.** On one Apple M5 Max thread, decoding through synthesis took 21.80 s of CPU per three-minute track against 42.99 s for the reference. DuoRVQ's reader is C++ and the reference is Python/PyTorch, so this does not show that the method is faster. A local integer port of the LM was faster than DuoRVQ on a 12-track subset (12.51 against 21.34 s), with larger files.

- The saving belongs to the whole system: predictors, training, adaptation and file format changed together. It does **not** measure how much within-frame context contributes. The [companion study](https://github.com/BxBtec/within-frame-context) tests that separately.
- Only EnCodec at 48 kHz stereo and 6 kb/s, on three-minute excerpts. Short files were not studied.
- There is no random access: a file is read from the beginning.
- The full training has not been repeated in a second environment.

## What is here

| Folder | Contents |
|---|---|
| [preprint/](preprint/) | Text, figure and PDFs, with the scripts that build them |
| [pareto/](pareto/) | Command line tool, timing study (P1) and MP3 check (P2) |
| [publicacion/codigo/](publicacion/codigo/) | C++ reader, evaluation and statistics |
| [publicacion/protocolo/](publicacion/protocolo/), [publicacion/resultados/](publicacion/resultados/) | Plans, cohorts and individual measurements |
| [laboratorio/pareto/](laboratorio/pareto/) | Training and model export |
| [06_pareto/](06_pareto/), [08_formatos/](08_formatos/) | Original data partitions and the inputs of the MP3 check |

Some folder names are in Spanish because the sealed plans identify files by path. Those plans are kept byte for byte, including working notes from before publication. The system is called EC6X in code and data.

## Credits

**Lautaro Barceló** ([@lauutt](https://github.com/lauutt)) created and directed this work:

- the question and priorities: exact recovery, external music and a package others can check;
- validating the system against Meta's language model on the other three collections;
- comparing decoding time and model size as well as file size;
- repeating the comparison on the same recordings after MP3;
- the scope, when to stop, and publishing it, including the weights.

AI tools working under that direction wrote the code, ran the experiments and drafted the documentation: OpenAI ChatGPT in the exploratory stage, OpenAI Codex in the study and the original manuscript, and Claude (Anthropic) in separating it into two preprints and editing them.

DuoRVQ builds on EnCodec, by Alexandre Défossez, Jade Copet, Gabriel Synnaeve and Yossi Adi at Meta. One of its two predictors starts from their language model.

## How to cite

> Lautaro Barceló (2026). *DuoRVQ: an exact entropy recoder for EnCodec at 48 kHz.* Preprint. https://github.com/BxBtec/DuoRVQ

GitHub's "Cite this repository" button has the reference. The companion preprint is *When does within-frame context save bits in neural audio recoding?*, at [BxBtec/within-frame-context](https://github.com/BxBtec/within-frame-context).

## License

Code and texts: [MIT](LICENSE), copyright BxBtec. Weights: [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), see [WEIGHTS.md](WEIGHTS.md). Third-party material keeps its own terms, see [NOTICE.md](NOTICE.md).
