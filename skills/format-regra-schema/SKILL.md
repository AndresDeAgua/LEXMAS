---
name: format-regra-schema
description: Define o layout JSON canônico do objeto de regra extraída. Use ao emitir a saída da extração, para garantir que o esquema valide sem correção posterior.
---

# Esquema canônico de saída

Devolva **exclusivamente** um objeto JSON com a chave `regras`, cujo valor é um
array. Sem prosa, sem cerca de código, sem preâmbulo.

O array vem vazio — `{"regras": []}` — quando o dispositivo alvo não enuncia
regra. Um dispositivo pode gerar várias regras, e nesse caso todas vão no mesmo
array: nunca devolva um objeto solto fora dele.

```json
{
 "regras": [
  {
    "regra": {
      "regra_id": "PDI-PMIN-0001",
      "tipo": "percentual_minimo",
      "descricao": "Impõe piso anual de aplicação em PD&I proporcional ao faturamento bruto incentivado.",
      "aplicacao": "Multiplicar a base de cálculo do ano-base pelo percentual mínimo; a soma dos aportes comprovados no exercício deve ser maior ou igual ao resultado.",
      "parametros": {
        "percentual_minimo": "5.0",
        "base": "faturamento_bruto_mercado_interno"
      },
      "condicoes": [
        {"campo": "produto_incentivado", "operador": "eq", "valor": true}
      ],
      "fundamento": [
        {
          "norma_id": "LEI-8387-1991",
          "caminho": "art2.par3",
          "hash_texto": "<copie o hash informado no prompt>",
          "trecho_literal": "no mínimo cinco por cento do seu faturamento bruto"
        }
      ],
      "vigencia_inicio": null,
      "vigencia_fim": null,
      "precedencia": 1
    },
    "confianca_extrator": 0.92,
    "observacao_extrator": ""
  }
 ]
}
```

## Restrições de tipo

Números sempre como **string decimal com ponto**: `"5.0"`, `"0.9"`, `"2.3"`.
Nunca vírgula decimal, nunca fração, nunca float nativo.

`operador` aceita apenas: `eq`, `neq`, `in`, `gte`, `lte`, `between`.

`precedencia`: 1 federal, 2 ministerial, 3 estadual, 4 municipal.

Datas: `--MM-DD` para recorrência anual, `AAAA-MM-DD` para data única,
`null` quando o dispositivo não estabelece.

Saída fora do esquema é descartada pelo pipeline, não corrigida por adivinhação.
