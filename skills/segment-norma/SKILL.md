---
name: segment-norma
description: Segmenta deterministicamente o PDF de uma norma brasileira em dispositivos (artigo, parágrafo, inciso, alínea) com caminho canônico e hash. Pré-processamento executado antes de qualquer raciocínio; não vai ao modelo.
---

# Segmentação por dispositivo

Skill determinística. O corpo não entra no prompt de nenhum agente: o pipeline
chama `scripts/segment.py` diretamente.

Saída: lista de `Dispositivo` com `caminho` canônico (`art2.par3.incI`),
`hash_texto` (sha256 do texto normalizado) e `caminho_pai`.

Executar: `python skills/segment-norma/scripts/segment.py <pdf> <norma_id>`
