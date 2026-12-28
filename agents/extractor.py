from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from constants import Modelo  # noqa: E402
from llm import ErroModelo, chamar  # noqa: E402
from prompts.regra_prompts import (  # noqa: E402
    EXTRATOR_SYSTEM_PROMPT, VALIDADOR_SYSTEM_PROMPT,
    prompt_extracao, prompt_validacao,
)
from schemas import (  # noqa: E402
    Dispositivo, Julgamento, Regra, RegraExtraida, Severidade, Veredicto,
)

CHAVES_LISTA = ("regras", "rules", "result", "resultado", "output", "data", "items")

VEREDICTOS = (("rejeitada", Veredicto.REJEITADA),
              ("aprovada", Veredicto.APROVADA),
              ("revisar", Veredicto.REVISAR))


def _lista_de_regras(bruto: dict | list) -> list:
    if isinstance(bruto, list):
        return bruto
    if not isinstance(bruto, dict):
        return []

    for chave in CHAVES_LISTA:
        valor = bruto.get(chave)
        if isinstance(valor, list):
            return valor

    listas = [v for v in bruto.values()
              if isinstance(v, list) and all(isinstance(i, dict) for i in v)]
    if len(listas) == 1:
        return listas[0]

    if "regra" in bruto or {"tipo", "descricao"} <= set(bruto):
        return [bruto]
    return []


def _achatar_fundamentos(valor) -> list:
    saida: list = []
    if isinstance(valor, dict):
        valor = [valor]
    if not isinstance(valor, list):
        return saida
    for item in valor:
        if not isinstance(item, dict):
            continue
        aninhado = item.pop("fundamento", None)
        if {"norma_id", "caminho"} <= set(item):
            saida.append(item)
        if aninhado is not None:
            saida.extend(_achatar_fundamentos(aninhado))
    return saida


def _normalizar_item(item) -> dict | None:
    if not isinstance(item, dict):
        return None

    if "regra" not in item:
        item = {"regra": item,
                "confianca_extrator": item.pop("confianca_extrator", None),
                "observacao_extrator": item.pop("observacao_extrator", "")}

    regra = item.get("regra")
    if not isinstance(regra, dict):
        return None

    if item.get("confianca_extrator") is None:
        item["confianca_extrator"] = regra.pop("confianca_extrator", None)

    regra["fundamento"] = _achatar_fundamentos(regra.get("fundamento"))
    if not regra["fundamento"]:
        return None

    if not isinstance(regra.get("condicoes"), list):
        regra["condicoes"] = []
    if not isinstance(regra.get("parametros"), dict):
        regra["parametros"] = {}

    if item.get("confianca_extrator") is None:
        item["confianca_extrator"] = 0.8
    item.setdefault("observacao_extrator", "")
    return item


def _resgatar_veredicto(texto: str) -> Julgamento | None:
    baixo = texto.lower()
    for rotulo, alvo in VEREDICTOS:
        if f"veredicto:** {rotulo}" in baixo or f'"veredicto": "{rotulo}"' in baixo \
                or f'"veredicto":"{rotulo}"' in baixo:
            return Julgamento(
                veredicto=alvo,
                severidade=Severidade.ALERTA,
                justificativa="Veredicto recuperado de saída não-JSON.",
                criterios_reprovados=["SAIDA_NAO_JSON"])
    return None


def cadeia_ascendente(alvo: Dispositivo,
                      indice: dict[str, Dispositivo]) -> list[Dispositivo]:
    cadeia: list[Dispositivo] = []
    atual = alvo
    vistos: set[str] = {alvo.caminho}
    while atual and atual.caminho_pai:
        pai = indice.get(atual.caminho_pai) or indice.get(atual.caminho_pai + ".caput")
        if pai is None or pai.caminho in vistos:
            break
        vistos.add(pai.caminho)
        cadeia.append(pai)
        atual = pai
    return list(reversed(cadeia))


class AgenteExtrator:
    papel = "extractor"

    def __init__(self, modelo: Modelo):
        self.modelo = modelo
        self.system_prompt = EXTRATOR_SYSTEM_PROMPT
        # descarte por esquema contado por configuração
        self.contadores = {"itens_propostos": 0, "descartadas_esquema": 0,
                           "respostas_vazias": 0, "erros_modelo": 0}
        self.campos_invalidos: dict[str, int] = {}

    def extrair(self, alvo: Dispositivo, indice: dict[str, Dispositivo],
                norma_id: str, feedback: str = "") -> list[RegraExtraida]:
        usuario = prompt_extracao(alvo, cadeia_ascendente(alvo, indice), norma_id)
        if feedback:
            usuario += ("\n\nO validador reprovou sua extração anterior deste "
                        f"dispositivo:\n{feedback}\n\nCorrija e emita novamente.")

        try:
            bruto = chamar(self.modelo, self.system_prompt, usuario)
        except ErroModelo as e:
            self.contadores["erros_modelo"] += 1
            print(f"    [erro] {alvo.caminho}: {e}")
            return []

        itens = _lista_de_regras(bruto)
        self.contadores["itens_propostos"] += len(itens)
        if not itens and bruto:
            self.contadores["respostas_vazias"] += 1
            print(f"    [vazio] {alvo.caminho}: resposta sem regras "
                  f"({type(bruto).__name__}"
                  + (f", chaves={list(bruto)[:6]}" if isinstance(bruto, dict) else "")
                  + ")")

        saida: list[RegraExtraida] = []
        for item in itens:
            normalizado = _normalizar_item(item)
            if normalizado is None:
                self.contadores["descartadas_esquema"] += 1
                self.campos_invalidos["sem_forma_de_regra"] = \
                    self.campos_invalidos.get("sem_forma_de_regra", 0) + 1
                print(f"    [descartada] {alvo.caminho}: item sem forma de regra")
                continue
            try:
                saida.append(RegraExtraida.model_validate(normalizado))
            except ValidationError as e:
                self.contadores["descartadas_esquema"] += 1
                campos = {".".join(str(p) for p in err["loc"]): err["type"]
                          for err in e.errors()[:6]}
                for campo in campos:
                    self.campos_invalidos[campo] = self.campos_invalidos.get(campo, 0) + 1
                print(f"    [descartada] {alvo.caminho}: {campos}")
        return saida


class AgenteValidador:
    papel = "validator"

    def __init__(self, modelo: Modelo):
        self.modelo = modelo
        self.system_prompt = VALIDADOR_SYSTEM_PROMPT

    def julgar(self, regra: Regra, dispositivos: dict[str, Dispositivo],
               julgamento_anterior: Julgamento | None = None) -> Julgamento:
        fontes = "\n\n".join(
            f"[{f.caminho}]\n{dispositivos[f.caminho].texto}"
            for f in regra.fundamento if f.caminho in dispositivos)

        payload = json.dumps(regra.model_dump(mode="json", exclude={"regra_id"}),
                             ensure_ascii=False, indent=2)
        anterior = (json.dumps(julgamento_anterior.model_dump(mode="json"),
                               ensure_ascii=False, indent=2)
                    if julgamento_anterior else "")

        try:
            bruto = chamar(self.modelo, self.system_prompt,
                           prompt_validacao(payload, fontes, anterior))
        except ErroModelo as e:
            if (resgatado := _resgatar_veredicto(str(e))) is not None:
                return resgatado
            return Julgamento(
                veredicto=Veredicto.REVISAR,
                severidade=Severidade.ALERTA,
                justificativa=f"Validador indisponível: {e}",
                criterios_reprovados=["VALIDADOR_INDISPONIVEL"])

        try:
            return Julgamento.model_validate(bruto)
        except ValidationError:
            return Julgamento(
                veredicto=Veredicto.REVISAR,
                severidade=Severidade.ALERTA,
                justificativa="Validador devolveu saída fora do esquema.",
                criterios_reprovados=["SAIDA_INVALIDA"])