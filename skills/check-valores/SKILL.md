---
name: check-valores
description: Verifica se todo valor numérico de uma regra extraída aparece no texto legal na mesma unidade. Use ao julgar percentuais, prazos e quantias contra o dispositivo de origem.
---

# Valores

Todo número da regra precisa aparecer no texto, **na mesma unidade**.

## Reprovações

**Conversão para fração.** Texto diz "2,3%", regra registra `"0.023"`. Reprovar:
a unidade do domínio é o ponto percentual.

**Casa decimal alterada.** `"0.90"` onde o texto diz "0,9%" passa; `"0.09"` não.

**Arredondamento.** Texto diz "cinco por cento"; `"5.0"` passa, `"5"` passa,
`"4.99"` não.

**Percentual sobre percentual.** Há neste domínio percentuais que incidem sobre
o faturamento e percentuais que são parcela de um total já percentual. Uma
parcela de 0,9% dentro de um mínimo de 2,3% **não é** 0,9% do faturamento.
Confira o campo `base` e reprove se a incidência estiver trocada.

**Prazo recorrente datado.** "Até 31 de maio de cada ano" é `--05-31`.
Registrar `2027-05-31` é reprovação.

**Soma que não fecha.** Em regras de `distribuicao` com o mesmo `grupo`, as
parcelas devem somar `total_grupo`. Se não somam, ou falta parcela ou um
percentual está errado — sinalize qual.

## Aprovações

Numeral por extenso convertido para decimal é conversão de unidade legítima:
"cinco por cento" sustenta `"5.0"`.

Veredicto: falha de valor é `rejeitada` / `bloqueante`. Exceção: soma que não
fecha por parcela ausente é `revisar` / `alerta`, porque a parte registrada
pode estar correta.
