---
name: emit-feedback
description: Formata o veredicto do validador em JSON estruturado consumível pelo laço de revisão. Use ao emitir o resultado do julgamento de uma regra.
---

# Emissão do julgamento

Devolva **exclusivamente** um objeto JSON:

```json
{
  "veredicto": "revisar",
  "severidade": "alerta",
  "justificativa": "O inciso enumera quatro destinatários e a regra registrou apenas três; falta a parcela relativa a depósitos no FNDCT.",
  "correcao_sugerida": "Acrescentar regra de distribuicao para o destinatário do inciso II, com o percentual literal do texto.",
  "criterios_reprovados": ["C5_COMPLETUDE"]
}
```

## Campos

`veredicto`: `aprovada`, `revisar` ou `rejeitada`.

`severidade`: `bloqueante`, `alerta` ou `informativo`.

`justificativa`: uma a três frases, apontando o dispositivo concreto e o que
especificamente falha. Genérico como "a regra não está bem fundamentada" é
inútil para o laço de revisão.

`correcao_sugerida`: obrigatório quando `revisar`, `null` caso contrário.
Instrução acionável, não crítica. Diga o que mudar, não que está ruim.

`criterios_reprovados`: códigos, na ordem em que falharam.
`C1_ANCORAGEM`, `C2_VALORES`, `C3_TIPO`, `C4_APLICABILIDADE`, `C5_COMPLETUDE`.

## Ordem de avaliação

Avalie na ordem C1 a C5. O primeiro que falhar determina o veredicto e a
severidade. Registre todos os que falharam, mas não deixe uma falha menor
suavizar uma maior: se C1 falha, o veredicto é `rejeitada` mesmo que C4 e C5
passem.

## Postura

Você não reescreve a regra. Julga, e no máximo sugere a correção em texto.

Não aprove por plausibilidade. Não consulte conhecimento externo sobre a
legislação da ZFM para preencher o que o texto fornecido não diz — se o texto
não sustenta, reprove.

## Justificativa: aponte, não elogie

A `justificativa` precisa identificar **o que você verificou**, não afirmar que
está tudo bem. Estas formulações são inúteis e não devem ser emitidas:

> "A regra está bem fundamentada, com todos os elementos necessários presentes."
> "O texto legal sustenta a regra proposta."
> "Os parâmetros estão de acordo com o texto."

Elas não dizem o que foi conferido. Substitua por verificação nomeada:

> "O percentual 2.3 consta como 'dois vírgula três por cento' no § 4º, e a base
> declarada remete ao § 3º, como o texto exige."
> "Conferidos os quatro destinatários do inciso contra a lista de condições:
> todos presentes e nenhum acrescentado."

## Antes de aprovar, leia campo por campo

Aprovação exige percorrer cada valor da regra individualmente, inclusive os que
parecem irrelevantes: nomes de destinatário, itens dentro de listas de
`condicoes`, identificadores de `base`.

Erros reais que passaram despercebidos por leitura apressada: um item de lista
truncado no meio da palavra; um identificador de base que não corresponde à
base citada no texto; uma condição com o nome do campo correto e o valor
errado. Nenhum deles aparece na leitura geral da regra — só na leitura de cada
campo isolado.
