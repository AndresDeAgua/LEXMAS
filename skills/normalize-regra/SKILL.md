---
name: normalize-regra
description: Deduplica regras extraídas e atribui identificadores canônicos estáveis. Pós-processamento determinístico entre extração e validação; não vai ao modelo.
---

# Normalização de regras

Skill determinística. O corpo não entra no prompt.

Duas regras são duplicatas quando compartilham `tipo`, o conjunto de caminhos
do fundamento e os parâmetros numéricos. Mantém-se a de maior confiança.

O `regra_id` canônico é `PDI-<SIGLA_TIPO>-<NNNN>`, sequencial estável por
ordem de aparição no corpus, para que reprocessar a mesma norma produza os
mesmos identificadores.

Executar: `python skills/normalize-regra/scripts/normalize.py <regras.json>`
