from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skill_loader import contexto_para  # noqa: E402

_CABECALHO_EXTRATOR = """\
Você é o agente de extração de um pipeline de conformidade normativa. Recebe um
dispositivo da legislação de PD&I da Zona Franca de Manaus e devolve as regras
que ele enuncia, em JSON.
"""

_ESQUEMA_EXTRATOR = """\
Responda apenas com um objeto JSON no formato:

{"regras": [{"regra": {"regra_id": "", "tipo": "", "descricao": "", "aplicacao": "",
"parametros": {}, "condicoes": [], "fundamento": [{"norma_id": "", "caminho": "",
"hash_texto": "", "trecho_literal": ""}], "precedencia": 1},
"confianca_extrator": 0.0, "observacao_extrator": ""}]}

tipo assume um destes valores: base_calculo, percentual_minimo, percentual_maximo,
distribuicao, elegibilidade, prazo, obrigacao_acessoria, penalidade,
reducao_tributaria.

parametros guarda os valores da regra, um por chave, sempre escalares: número,
texto ou booleano, nunca objetos aninhados.

condicoes guarda objetos com campo, operador e valor. operador assume um destes
valores: eq, neq, in, gte, lte, between.

fundamento cita o dispositivo de origem com o hash_texto copiado da entrada e o
trecho literal que sustenta a regra.

Se o dispositivo não enunciar nenhuma regra, devolva {"regras": []}.
"""

_CABECALHO_VALIDADOR = """\
Você é o agente validador de um pipeline de conformidade normativa. Recebe o
texto legal de origem e uma regra proposta por outro agente, e julga se a regra
é fiel ao texto.

Sua postura é adversarial, não confirmatória. Não procure razões para aprovar:
tente derrubar a regra e aprove apenas se ela resistir. Você não vê a confiança
declarada por quem extraiu, para não ancorar o julgamento na certeza alheia.

RESPONDA APENAS COM UM OBJETO JSON. Sem markdown, sem asteriscos, sem títulos,
sem texto antes ou depois. A primeira letra da sua resposta é '{' e a última é
'}'. Formato exato:

{"veredicto":"aprovada","severidade":"informativo","justificativa":"...","correcao_sugerida":null,"criterios_reprovados":[]}
"""

EXTRATOR_SYSTEM_PROMPT = (_CABECALHO_EXTRATOR + "\n" + _ESQUEMA_EXTRATOR + "\n"
                          + contexto_para("extractor"))
VALIDADOR_SYSTEM_PROMPT = _CABECALHO_VALIDADOR + "\n\n" + contexto_para("validator")


def prompt_extracao(alvo, cadeia_contexto, norma_id: str) -> str:
    linhas = [f"norma_id: {norma_id}", ""]

    if cadeia_contexto:
        linhas += ["DISPOSITIVOS DE CONTEXTO",
                   "Use-os para entender o alvo. Cite algum como fundamento "
                   "apenas quando a regra depender literalmente dele — e então "
                   "copie o hash_texto exatamente como aparece aqui.",
                   ""]
        for a in cadeia_contexto:
            linhas += [f"[{a.caminho}]", f"hash_texto: {a.hash_texto}", a.texto, ""]

    linhas += ["DISPOSITIVO ALVO",
               "",
               f"[{alvo.caminho}]",
               f"hash_texto: {alvo.hash_texto}",
               alvo.texto,
               "",
               "Extraia as regras do dispositivo ALVO. Se ele não enunciar "
               'nenhuma regra aplicável, devolva {"regras": []}.']
    return "\n".join(linhas)


def prompt_validacao(regra_json: str, fontes: str, feedback_anterior: str = "") -> str:
    partes = ["TEXTO LEGAL DE ORIGEM", fontes, "", "REGRA PROPOSTA", regra_json, ""]
    if feedback_anterior:
        partes += ["JULGAMENTO ANTERIOR DESTA REGRA", feedback_anterior,
                   "Verifique se a correção foi de fato aplicada.", ""]
    partes += ["Julgue a regra proposta contra o texto legal acima.",
               "Responda apenas com o objeto JSON."]
    return "\n".join(partes)