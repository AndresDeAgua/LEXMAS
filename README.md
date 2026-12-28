# LEXMAS

Artifact for the paper "LEXMAS: Legal Extraction with Multi-Agent Skills from Industrial Legislation". It contains the pipeline code, the eleven skills, the agent prompts, the outputs of every ablation configuration and the instrument used by the quality assurance panel.

## Layout

```
agents/extractor.py          extractor and validator agents
prompts/regra_prompts.py     validator prompt and extraction user prompt
skills/                      the eleven skills given to the agents
schemas.py                   rule schema
checks.py                    deterministic verification
llm.py, constants.py         Ollama client and model registry
skill_loader.py              assignment of skills to agents
vigencia.py                  corrected provision filter
experimentos/icit2027/       ablation, analysis and panel scripts
data/normas/                 consolidated text of Law No. 8.248/1991
results/ablacao/             outputs of the 15 runs and derived tables
results/avaliacao/           panel spreadsheets and answer key
```

## Setup

Python 3.10 or later and an Ollama server with `qwen3.5:9b`, `qwen3.5:27b`, `gemma3:27b` and `llama3.3:70b`.

```
pip install -r requirements.txt
export OLLAMA_HOST=http://<host>:11434
```

## Reproducing the paper

All commands run from the repository root. Only the first one calls the models; the others read the stored outputs.

| Paper | Command |
|---|---|
| Ablation runs | `python experimentos/icit2027/run_ablacao.py data/normas/L8248-Lei_da_informatica.pdf LEI-8248-1991` |
| Table II, Fig. 2 | `python experimentos/icit2027/analisar_ablacao.py` |
| Table III | `python experimentos/icit2027/efeito_ciclo.py` and `python experimentos/icit2027/convergencia.py` |
| Panel spreadsheets | `python experimentos/icit2027/preparar_avaliacao.py` |
| Table IV, Fig. 3 | `python experimentos/icit2027/consolidar_avaliacao.py` and `python experimentos/icit2027/analisar_painel.py` |
| Corpus filter counts | `python experimentos/icit2027/contar_vigentes.py` |

`preparar_avaliacao.py` uses a fixed seed and regenerates `results/avaliacao/gabarito.csv` byte for byte. The spreadsheets in `results/avaliacao/` are the ones returned by the three specialists, identified only as QA1, QA2 and QA3.

Model outputs vary across Ollama versions and hardware even at temperature zero, so a new run of `run_ablacao.py` may differ from the stored outputs. The ablation used the provision filter in `experimentos/icit2027/vigencia_icit2027.py`; `vigencia.py` is the corrected filter discussed in the threats to validity.

## License

Code under the MIT License. Model outputs and panel data under CC BY 4.0. The text of Law No. 8.248/1991 is a public legal document.
