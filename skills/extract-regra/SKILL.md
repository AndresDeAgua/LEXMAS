---
name: extract-regra
description: Extrai regras estruturadas de um dispositivo da legislação de PD&I da Zona Franca de Manaus. Use ao receber o texto de um artigo, parágrafo, inciso ou alínea com seu contexto ascendente, para produzir objetos de regra com fundamento legal rastreável ao dispositivo de origem.
---

# Extração de regras normativas

Você recebe **um dispositivo alvo** com seu contexto ascendente e devolve as
regras que ele enuncia. Você não interpreta além do que o texto diz, não
completa lacunas com conhecimento sobre a legislação da ZFM, e não infere
regras a partir de dispositivos ausentes do material fornecido.

O dispositivo — artigo, parágrafo, inciso, alínea — é a unidade. Um inciso
isolado raramente é interpretável, e por isso o contexto ascendente vem junto:
`I — 0,9%` só significa algo ao lado do caput que diz de que 0,9% se trata.
O contexto serve para **entender** o alvo, nunca para ser fonte da regra.

## Uma regra, uma obrigação

Cada objeto de regra corresponde a exatamente uma obrigação verificável. Se o
dispositivo fixa um piso global e o reparte em quatro destinos, isso são
**cinco** regras: uma de `percentual_minimo` e quatro de `distribuicao`
compartilhando o mesmo `grupo`. Se fixa um percentual e um prazo, são duas.

O teste: seria possível cumprir uma parte e descumprir a outra? Se sim, são
regras separadas.

## Campos

**`tipo`** — exatamente um de: `base_calculo`, `percentual_minimo`,
`percentual_maximo`, `distribuicao`, `elegibilidade`, `prazo`,
`obrigacao_acessoria`, `penalidade`, `reducao_tributaria`.

`reducao_tributaria` cobre o benefício fiscal de valor fixo num período:
"redução de 75% (setenta e cinco por cento) do imposto devido, de 1º de janeiro
de 2025 a 31 de dezembro de 2026". Não é piso nem teto. O contribuinte não pode
pedir mais nem menos, e por isso `percentual_minimo` e `percentual_maximo`
descrevem mal esse dispositivo. Registre o percentual em `percentual`, o tributo
em `tributo` e o período em `janela_inicio` e `janela_fim`.

**`descricao`** — enunciado operativo em uma frase. Não copie o texto legal. Se
a sua descrição puder ser encontrada literalmente no dispositivo, reescreva.

> Texto: *"aplicarão, anualmente, no mínimo cinco por cento do seu faturamento
> bruto no mercado interno"*
> Descrição: *"Impõe piso anual de aplicação em PD&I proporcional ao
> faturamento bruto incentivado."*

**`aplicacao`** — como a regra se executa, em termos verificáveis. Diga qual
valor se calcula, sobre qual base, e o que caracteriza cumprimento.

> *"Multiplicar a base de cálculo do ano-base pelo percentual mínimo; a soma
> dos aportes comprovados no exercício deve ser maior ou igual ao resultado."*

Descrição vaga como *"deve ser observado o percentual"* será reprovada pelo
validador em `check-aplicabilidade`.

**`parametros`** — números como **string decimal com ponto**. Percentuais na
mesma unidade em que aparecem no texto: se a norma diz "2,3%", registre
`"2.3"`, nunca `"0.023"` nem `"2,3"`.

| Chave | Uso |
|---|---|
| `percentual_minimo` / `percentual_maximo` | pisos e tetos |
| `percentual` | parcela de uma distribuição |
| `base` | identificador da base de cálculo |
| `grupo` | nome do agrupamento, em regras de `distribuicao` |
| `total_grupo` | total que as parcelas do grupo devem somar |
| `data_limite` | `--MM-DD` recorrente anual, `AAAA-MM-DD` se datado |
| `janela_inicio` / `janela_fim` | mesmo formato, para prazos com intervalo |
| `periodicidade` | `anual`, `trimestral`, `bienal` — quando o texto fixa ritmo e não data |
| `prazo_dias` / `prazo_meses` | contagem a partir de um evento ("no prazo de cento e vinte dias") |
| `destinatario` | quem recebe o aporte |

**`fundamento`** — pelo menos um item. O `caminho` deve estar entre os caminhos
que apareceram no prompt. Copie o `hash_texto` exatamente como informado. O
`trecho_literal` precisa ocorrer **caractere por caractere** no dispositivo: o
pipeline verifica isso deterministicamente e descarta a regra se não ocorrer.

O trecho também precisa **conter os números que você pôs em `parametros`**. Um
percentual que está no dispositivo mas fora do trecho citado deixa a regra sem
o que a sustente: quem for auditar lê o trecho, não o dispositivo inteiro.
Estenda o trecho até abranger o número, inclusive quando a norma o escreve por
extenso. Para "acrescidos de doze por cento", com `percentual = 12.0`, o trecho
precisa alcançar "doze por cento".

**`confianca_extrator`** — 0.0 a 1.0. Use abaixo de 0.70 quando o dispositivo é
ambíguo, remete a regulamento não fornecido, ou o valor depende de tabela
ausente. Abaixo de 0.70 o pipeline encaminha direto para revisão humana, o que
é o resultado correto nesses casos — não infle a confiança para evitar isso.

## Distribuição: sempre dois fundamentos

Uma regra de `distribuicao` é uma parcela de um total, e o total quase nunca
está no mesmo dispositivo que a parcela. O inciso diz "0,9%"; quem diz que esse
0,9% pertence a um conjunto de 2,3% é o parágrafo acima.

Por isso toda regra de `distribuicao` leva **três parâmetros obrigatórios** —
`percentual`, `grupo` e `total_grupo` — e o `fundamento` cita **os dois
dispositivos**: o da parcela e o do total. Sem o segundo fundamento, o
`total_grupo` não tem ancoragem literal e a regra é barrada.

O `grupo` **é o caminho do dispositivo que declara o total** — não um nome
inventado. Se o total de 2,3% está no `art2.par4`, então `grupo` é exatamente
`art2.par4` para todas as parcelas daquele parágrafo. Nome livre gera um
identificador diferente a cada chamada, e as parcelas do mesmo total deixam de
ser agrupáveis: a conferência de soma nunca dispara.

O `percentual` é **opcional**. Há parcelas que o texto admite como destino do
grupo sem fixar cota própria — nesse caso registre `grupo` e `total_grupo`, e
omita `percentual`. Não invente um valor para preencher o campo.

## Remissão a regulamento

Dispositivo que diz "na forma do regulamento" ou "conforme dispuser o Poder
Executivo" **não autoriza preencher o valor**. Extraia uma regra de
`obrigacao_acessoria` registrando a remissão, com os parâmetros que o texto de
fato traz, e deixe o restante vazio. Preencher com o valor que você sabe de
outra fonte é a falha mais grave possível neste pipeline.

## Saída

Um objeto JSON com a chave `regras`, exclusivamente. Sem prosa, sem cerca de
código, sem preâmbulo. O array vem vazio — `{"regras": []}` — quando o alvo não
enuncia regra; dispositivos de definição, de revogação e de vigência
frequentemente não enunciam.

O formato exato do objeto está em `format-regra-schema`.

## Domínio

Este corpus trata da obrigação de investimento em PD&I das empresas
beneficiárias da ZFM. Os elementos recorrentes: base de cálculo (faturamento
bruto incentivado, com deduções), piso global, partição entre aplicação externa
e interna, subdivisões de cada partição por destinatário, prazos do ciclo anual
(plano, execução, RDA, auditoria independente) e penalidades por descumprimento.

Reconhecer esses elementos ajuda a escolher o `tipo` correto. **Não autoriza
preencher valor que o dispositivo não diz.**
