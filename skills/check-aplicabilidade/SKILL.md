---
name: check-aplicabilidade
description: Verifica se o campo aplicacao de uma regra descreve uma operação executável, com base de cálculo e critério de cumprimento identificáveis. Use para reprovar enunciados vagos que não podem ser verificados na prática.
---

# Aplicabilidade

O campo `aplicacao` existe para que alguém consiga executar a verificação sem
voltar ao texto legal. Ele precisa responder três perguntas:

1. **O que se calcula?**
2. **Sobre qual base?**
3. **O que caracteriza cumprimento?**

## Reprovar

> *"Deve ser observado o percentual estabelecido."*

Não diz o que calcular nem sobre o quê. Vago.

> *"A empresa deve investir corretamente em PD&I."*

Não é uma operação. É uma paráfrase da obrigação.

> *"Aplicar 2,3%."*

Falta a base e falta o critério de cumprimento.

## Aprovar

> *"Multiplicar a base de cálculo do ano-base pelo percentual mínimo; a soma
> dos aportes comprovados no exercício deve ser maior ou igual ao resultado."*

> *"Somar os aportes destinados a convênios com instituições credenciadas no
> ano-base; o total deve ser maior ou igual ao percentual aplicado sobre o
> valor do caput."*

> *"Verificar se o plano foi protocolado na Suframa em data igual ou anterior
> à data-limite do ano-base."*

## Nota

Aplicabilidade é critério de **qualidade**, não de correção. Uma regra com
ancoragem, valores e tipo corretos mas com `aplicacao` vaga é `revisar` /
`alerta`, nunca rejeitada. Preencha `correcao_sugerida` com uma redação que
responda às três perguntas.

Não reprove por estilo. Redação diferente da sua, mas executável, passa.
