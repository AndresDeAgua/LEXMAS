---
name: check-completude
description: Verifica se a extração capturou tudo o que o dispositivo enuncia. Use para detectar enumerações truncadas e dispositivos que estabelecem mais de uma obrigação.
---

# Completude

Pergunta única: **o dispositivo enuncia algo que a regra não capturou?**

## Sinais de extração incompleta

**Dispositivo com dois verbos de obrigação.** "Aplicarão no mínimo X e
apresentarão relatório até Y" são duas regras. Se só uma foi extraída, falta a
outra.

**Enumeração truncada.** O dispositivo lista quatro destinos e a extração
registrou três. A parte registrada pode estar correta — por isso isto é
completude, não ancoragem.

**Condição de exceção ignorada.** "Salvo quando", "exceto se", "ressalvado o
disposto em" criam ou uma condição na regra existente ou uma regra própria.

**Parcelas que não somam o total.** Em um grupo de `distribuicao`, se as
parcelas somam menos que `total_grupo`, provavelmente falta parcela.

## Não confundir

Completude julga o que **este dispositivo** enuncia. Se a obrigação completa
depende de outro artigo que não foi fornecido, isso não é falha de completude:
o extrator não pode capturar o que não recebeu.

Veredicto: `revisar` / `alerta`, com `correcao_sugerida` dizendo o que falta.
Nunca rejeição — o que foi extraído continua válido.
