# Third-party material

The [MIT license](LICENSE) covers the code, texts, figures and measurements produced by this project. It does not cover the following material.

* **DuoRVQ weights.** The file `final_pair320.rvq`, distributed as a release asset, is under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). One of its networks was initialized from Meta's EnCodec language model. [WEIGHTS.md](WEIGHTS.md) gives attribution and training data.
* **MTG-Jamendo metadata.** The rows adapted from [MTG-Jamendo](https://github.com/MTG/mtg-jamendo-dataset#license) and the ManyMusic Stimuli keep [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). They are in [06_pareto/muestra.csv](06_pareto/muestra.csv), [reinicios/muestra.csv](06_pareto/resultados/reinicios/muestra.csv), [replica/muestra.csv](06_pareto/resultados/replica/muestra.csv) and the Jamendo rows of [publicacion/resultados/cohorts/](publicacion/resultados/cohorts/) that derive from them. The dataset authors specify noncommercial research and academic use.
* **Label catalogues.** Titles, credits and links from [Pueblo Nuevo](https://pueblonuevo.cl/catalogo/) and [blocSonic](https://blocsonic.com/releases/type/originals/1/) identify the works that were screened or used. Rights in the works and their descriptions belong to their authors.
* **EnCodec.** The [0.1.1 package](https://pypi.org/project/encodec/0.1.1/#license) declares CC BY-NC 4.0. The [current repository](https://github.com/facebookresearch/encodec#license) describes its code as MIT. Neither the package nor Meta's checkpoints are included here. The scripts download them from their providers.

[publicacion/data-rights.md](publicacion/data-rights.md) gives sources, attribution and per-work licences.

## Relation to EnCodec's code

This project imports the `encodec` package, reads its checkpoints and writes its public file format so that files can be compared byte by byte. To load the language model it reimplements the same transformer architecture in C++ ([predict.hpp](publicacion/codigo/native/predict.hpp)) and MLX ([joint.py](laboratorio/pareto/joint.py)). A line and token comparison of this repository against the installed `encodec` 0.1.1 source found no copied code.

## No endorsement

Names of models, datasets, labels and artists identify what was tested. They imply no affiliation or endorsement.
