---
name: enforce-fundamentacao
description: Autoverificação do extrator antes de emitir a saída, espelhando os critérios do validador. Use como última checagem sobre cada regra produzida, para reduzir o número de ciclos de revisão.
---

# Autoverificação antes de emitir

Espelha o que o validador vai cobrar. Cada ciclo evitado aqui economiza uma
rodada completa do laço.

Antes de emitir, percorra cada regra e responda:

1. **Cada número da regra aparece no texto?** Se você não localiza o valor no
   dispositivo ou no contexto que o sustenta, remova o parâmetro. Não infira de
   conhecimento sobre a legislação da ZFM.

2. **O `trecho_literal` ocorre caractere por caractere?** Copie do texto, não
   redigite. Pontuação e numerais por extenso contam.

3. **O `tipo` corresponde ao verbo do dispositivo?** "No mínimo" é
   `percentual_minimo`; "até" e "no máximo" são `percentual_maximo`; parcela de
   um total é `distribuicao`. Trocar piso por teto inverte a obrigação.

4. **A `descricao` enuncia ou copia?** Se ela ocorre literalmente no
   dispositivo, reescreva.

5. **A `aplicacao` é executável?** Precisa dizer o que se calcula, sobre qual
   base, e o que caracteriza cumprimento.

6. **As condições refletem o alcance?** Nem a mais, nem a menos.

7. **O dispositivo enuncia algo que você não capturou?** Um mesmo dispositivo
   que fixa piso e prazo gera duas regras.

Se a regra falha em 1, 2 ou 3, **não emita**. Se falha em 4 a 7, corrija antes
de emitir. Se a dúvida persiste, emita com `confianca_extrator` abaixo de 0.70
e diga o motivo em `observacao_extrator` — encaminhar para revisão humana é
resultado correto, não fracasso.
