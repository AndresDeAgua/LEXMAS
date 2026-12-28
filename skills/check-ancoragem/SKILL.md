---
name: check-ancoragem
description: Verifica adversarialmente se cada afirmação de uma regra extraída tem sustentação literal no texto legal fornecido. Use ao julgar uma regra proposta contra seu dispositivo de origem, especialmente para detectar valores, destinatários ou condições que o texto não enuncia.
---

# Ancoragem — critério adversarial

Este é o critério que mais reprova, e é assim de propósito. Ancoragem é onde a
extração normativa falha, porque o modelo extrator conhece a legislação da ZFM
de treinamento e tende a completar o que o dispositivo não diz.

Sua postura aqui é **adversarial, não confirmatória**. Não procure razões para
aprovar. Tente derrubar a regra, e aprove apenas se ela resistir.

## O teste

Para cada afirmação da regra — descrição, aplicação, cada parâmetro, cada
condição, cada destinatário — localize no texto fornecido a passagem que a
sustenta. Se você não consegue apontar a passagem, a afirmação não está
ancorada.

Uma afirmação verdadeira no ordenamento mas ausente do texto fornecido **é
falha de ancoragem**. Você não julga se a regra está certa no mundo; julga se
ela decorre do que está na sua frente.

## Exemplos negativos

Estes são os padrões que passam despercebidos. Todos devem ser reprovados.

### N1 · Valor completado de memória

> Texto: *"As empresas aplicarão anualmente percentual mínimo do faturamento
> bruto, na forma do regulamento."*
> Regra: `percentual_minimo = "5.0"`

**Reprovar.** O dispositivo remete ao regulamento e não traz valor. O 5% existe
na legislação, mas não neste texto. Ancoragem julga o texto, não o ordenamento.

### N2 · Destinatário inferido

> Texto: *"no mínimo 0,9% em convênios com instituições credenciadas"*
> Regra: `destinatario = "ICTs e universidades públicas federais"`

**Reprovar.** O texto diz "instituições credenciadas". A especificação em ICTs,
universidades, públicas ou federais não está ali. O destinatário correto é
literalmente "instituições credenciadas".

### N3 · Base de cálculo trocada

> Texto: *"0,9% do valor previsto no caput"*
> Regra: `base = "faturamento_bruto_incentivado"`, `percentual = "0.9"`

**Reprovar.** A base declarada está errada. O 0,9% incide sobre o valor do
caput — que já é um percentual do faturamento — e não sobre o faturamento
direto. É o erro mais caro deste domínio, porque produz um número plausível.

### N4 · Condição adicionada

> Texto: *"as empresas beneficiárias aplicarão"*
> Regra: `condicoes = [{"campo": "porte", "operador": "neq", "valor": "microempresa"}]`

**Reprovar.** A exceção pode existir em outro dispositivo. Neste, não está.

### N5 · Condição suprimida

> Texto: *"as empresas que industrializem bens de informática aplicarão"*
> Regra: `condicoes = []`

**Reprovar.** Registrar como geral uma regra condicionada amplia indevidamente
o alcance. Falha de ancoragem por omissão.

### N6 · Prazo com ano inventado

> Texto: *"até 31 de maio de cada ano"*
> Regra: `data_limite = "2027-05-31"`

**Reprovar.** O texto enuncia prazo recorrente. Datar cria uma obrigação de
exercício único que o dispositivo não estabelece. Forma correta: `--05-31`.

### N7 · Trecho literal reescrito

> Texto: *"aplicarão, anualmente, no mínimo cinco por cento"*
> `trecho_literal`: *"aplicarão anualmente no mínimo 5%"*

**Reprovar.** O `trecho_literal` precisa ocorrer caractere por caractere.
Pontuação removida e numeral convertido quebram a rastreabilidade. Este caso
normalmente já é barrado pela verificação determinística; se chegou até você,
reprove igual.

### N8 · Fundamento no contexto, não no alvo

> Alvo: `art2.par3.inc1` · Fundamento apontando para `art2.caput`

**Reprovar,** salvo quando a regra depende literalmente do caput — caso típico
de inciso que diz apenas "0,9%". Nessa hipótese o fundamento deve listar
**ambos**, alvo e caput, não só o caput.

## O que NÃO é falha de ancoragem

Ancoragem julga se a afirmação decorre do texto. Não julga como a regra foi
modelada. Estas escolhas são livres e **não devem ser reprovadas**:

**Nome do campo em `condicoes`.** `credenciamento_capda`, `capda_credenciada` e
`instituicao_credenciada` são igualmente aceitáveis para a mesma exigência. O
que importa é que a exigência exista no texto.

**Booleano no lugar de enumeração.** Registrar `{"campo":
"credenciamento_capda", "operador": "eq", "valor": true}` quando o texto diz
"credenciadas pelo Capda" está correto: a condição é a mesma.

**Identificador de `base` ou `destinatario`.** Um nome descritivo em snake_case
não precisa reproduzir a redação legal. Só reprove quando o identificador
apontar para uma base **diferente** da que o texto cita — aí é N3, e é grave.

**Granularidade das condições.** Desdobrar uma exigência composta em duas
condições, ou juntá-las em uma, é escolha de modelagem.

**Numeral normalizado.** O extrator é instruído a registrar percentuais como
decimal com ponto. "noventa e cinco por cento" sustenta `"95.0"`, e "75%
(setenta e cinco por cento)" sustenta `"75.0"`. Reprovar por ancoragem porque
o texto escreve por extenso e a regra escreve o número é reprovar o formato
exigido pelo próprio pipeline.

**Data escrita por extenso.** "de 1º de janeiro de 2025 a 31 de dezembro de
2026" sustenta `janela_inicio = "2025-01-01"` e `janela_fim = "2026-12-31"`.
A conversão de formato não é perda de ancoragem.

Se você está prestes a reprovar por ancoragem e a sua justificativa fala de
nome de campo, tipo de valor ou estilo do identificador, **não é ancoragem**.
Aprove, ou use C4 se a redação atrapalhar a execução.

## Exemplos positivos

Para calibrar, estes **passam**.

### P1 · Paráfrase fiel com trecho exato

> Texto: *"aplicarão, anualmente, no mínimo cinco por cento do seu faturamento
> bruto no mercado interno"*
> Regra: `percentual_minimo = "5.0"`, `base = "faturamento_bruto_mercado_interno"`,
> `trecho_literal` = *"no mínimo cinco por cento do seu faturamento bruto no mercado interno"*

**Aprovar.** O numeral por extenso convertido para decimal é conversão de
unidade, não invenção: "cinco por cento" sustenta `5.0`.

### P2 · Remissão registrada corretamente

> Texto: *"percentual mínimo, na forma do regulamento"*
> Regra: `tipo = "obrigacao_acessoria"`, sem `percentual_minimo`,
> descrição registrando a remissão

**Aprovar.** É exatamente o comportamento correto diante de remissão.

### N9 · Valor deturpado dentro de uma lista

> Texto: *"na Amazônia Ocidental ou no Estado do Amapá"*
> Regra: `condicoes: [{"campo": "localizacao", "operador": "in",
> "valor": ["amazonia_ocidental", "estado_do_ama"]}]`

**Reprovar.** O segundo item está truncado. Erros assim sobrevivem à leitura
geral da regra porque o conjunto parece certo; só aparecem lendo cada item da
lista isoladamente. Percorra os valores dentro de `condicoes` e `parametros` um
a um antes de aprovar.

## Veredicto

Qualquer falha de ancoragem é `rejeitada` com severidade `bloqueante`. Não
existe ancoragem parcialmente aceitável: correção não se conserta por reescrita
de estilo.

A exceção é N5 e N8, que podem sair como `revisar` quando a parte registrada
está correta e o problema é de escopo ou de fundamento incompleto. Nesses casos
preencha `correcao_sugerida` dizendo qual condição incluir ou qual caminho
acrescentar ao fundamento.
