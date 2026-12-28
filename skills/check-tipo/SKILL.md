---
name: check-tipo
description: Verifica se o campo tipo de uma regra extraída corresponde ao que o dispositivo efetivamente estabelece. Use para detectar inversão entre piso e teto e confusão entre percentual e distribuição.
---

# Tipo

O `tipo` precisa corresponder ao que o dispositivo faz, não ao assunto de que
ele trata.

| Expressão no texto | Tipo correto |
|---|---|
| "no mínimo", "não inferior a" | `percentual_minimo` |
| "até", "no máximo", "não superior a" | `percentual_maximo` |
| parcela de um total já fixado | `distribuicao` |
| o que compõe ou se deduz da base | `base_calculo` |
| que dispêndio é admissível | `elegibilidade` |
| data-limite ou janela | `prazo` |
| dever de informar, reportar, comprovar | `obrigacao_acessoria` |
| consequência do descumprimento | `penalidade` |
| "redução de X% do imposto devido", isenção, alíquota reduzida | `reducao_tributaria` |

## Armadilhas

**Piso que parece teto.** "As empresas aplicarão até 2,7% em atividades
internas" é teto, não piso — mesmo que na prática funcione como meta. Leia a
expressão exata.

**Distribuição registrada como mínimo.** Um inciso que diz "0,9% em convênios"
dentro de um caput que fixa 2,3% é `distribuicao`, não `percentual_minimo`.
O sinal é a existência de um total do qual aquilo é parcela.

**Benefício fiscal lido como piso ou teto.** "Redução de 95% do imposto devido"
não é `percentual_maximo` nem `percentual_minimo`: é `reducao_tributaria`. O
valor é fixo para o período, o contribuinte não escolhe dentro de uma faixa.
Reprovar por tipo só quando o dispositivo concede o benefício; o dispositivo
que condiciona o acesso a ele continua sendo `elegibilidade`.

**Obrigação acessória confundida com penalidade.** "Deverá apresentar
relatório" é acessória; "sob pena de suspensão" é penalidade. Um dispositivo
pode conter as duas, e então são duas regras.

Veredicto: tipo errado é `rejeitada` / `bloqueante`. Inverter piso e teto
inverte a obrigação, e nenhuma reescrita conserta isso.
