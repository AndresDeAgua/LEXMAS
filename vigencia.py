from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict

from schemas import Dispositivo


def _hash(texto: str) -> str:
    """Normalização de texto igual à de segment.py."""
    t = unicodedata.normalize("NFC", texto)
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)
    t = re.sub(r"\s+", " ", t).strip()
    return hashlib.sha256(t.encode("utf-8")).hexdigest()

MARCADOR = re.compile(
    r"\(\s*(?:Reda[çc][ãa]o\s+dada|(?:Par[áa]grafo\s+|Inciso\s+|Al[íi]nea\s+)?"
    r"Inclu[íi]d[oa]|Renumerado)[^)]*\)", re.I)

REVOGADO = re.compile(r"\(\s*Revogad[oa]|^\s*Revogad[oa]\b", re.I)

VETADO = re.compile(r"^\s*\(?\s*vetad[oa]\s*\)?\s*\.?\s*(?:\([^)]*\)\s*\.?\s*)*$", re.I)
# blocos que perderam a letra do rótulo na segmentação
RESIDUO_LETRA = re.compile(r"^[A-H][.\s]")

ANO = re.compile(r"de\s+(\d{4})\s*\)")

PARAGRAFO = re.compile(r"^(art\w+)\.(paru|par\d)")

# Rótulo repetido no início de uma redação posterior: "V - ", "a) ", "§ 2º ".
ROTULO = re.compile(r"^(?:[IVXLCDM]+\s*[-–—]|[a-z]\)|§\s*\d+[ºo°]?)\s*", re.I)


def _base(caminho: str) -> str:
    return caminho.split("~")[0]


def _ano(texto: str) -> int | None:
    anos = ANO.findall(texto)
    return int(anos[-1]) if anos else None


def vigente_do_grupo(versoes: list[Dispositivo]) -> Dispositivo:
    """Versão mais recente: maior ano de marcador; sem ano, a última com marcador."""
    candidatos = [d for d in versoes if not RESIDUO_LETRA.match(d.texto)] or versoes
    com_marcador = [d for d in candidatos if MARCADOR.search(d.texto)]
    if not com_marcador:
        return candidatos[-1]
    datados = [(d, _ano(d.texto)) for d in com_marcador if _ano(d.texto)]
    if datados:
        return max(datados, key=lambda p: (p[1], candidatos.index(p[0])))[0]
    return com_marcador[-1]


def partir_redacoes(texto: str) -> list[str]:
    cortes = list(MARCADOR.finditer(texto))
    if len(cortes) < 2:
        return [texto]

    pedacos, inicio = [], 0
    for m in cortes:
        pedacos.append(texto[inicio:m.end()].strip())
        inicio = m.end()
    resto = texto[inicio:].strip()
    if resto:
        pedacos.append(resto)
    # pontuação residual da redação anterior
    return [ROTULO.sub("", re.sub(r"^[.;:,\s]+", "", p)).strip()
            for p in pedacos if p.strip(".;:, ")]


def redacao_vigente(texto: str) -> str:
    """Entre as redações empilhadas, a de marcador mais recente."""
    pedacos = partir_redacoes(texto)
    if len(pedacos) < 2:
        return texto
    datados = [(p, _ano(p)) for p in pedacos if MARCADOR.search(p) and _ano(p)]
    if datados:
        return max(datados, key=lambda par: (par[1], pedacos.index(par[0])))[0]
    com_marcador = [p for p in pedacos if MARCADOR.search(p)]
    return com_marcador[-1] if com_marcador else pedacos[-1]


def _paragrafos_unicos_superados(caminhos: list[str]) -> set[str]:
    numerados: set[str] = set()
    unicos: dict[str, str] = {}
    for caminho in caminhos:
        m = PARAGRAFO.match(caminho)
        if not m:
            continue
        artigo, parte = m.group(1), m.group(2)
        if parte == "paru":
            unicos[artigo] = caminho
        else:
            numerados.add(artigo)
    return {c for a, c in unicos.items() if a in numerados}


def _tem_ancestral(caminho: str, revogados: set[str]) -> bool:
    partes = caminho.split(".")
    for i in range(1, len(partes)):
        pai = ".".join(partes[:i])
        if pai in revogados or f"{pai}.caput" in revogados and partes[i] != "caput":
            return True
    return False


def filtrar_vigentes(dispositivos: list[Dispositivo]) -> tuple[list[Dispositivo], dict]:
    grupos: dict[str, list[Dispositivo]] = defaultdict(list)
    for d in dispositivos:
        grupos[_base(d.caminho)].append(d)

    superados = _paragrafos_unicos_superados(list(grupos))
    saida: list[Dispositivo] = []
    relatorio = {"entrada": len(dispositivos), "caminhos": len(grupos),
                 "versoes_descartadas": 0, "revogados": 0, "revogados_ids": [],
                 "paragrafos_unicos_superados": sorted(superados),
                 "redacoes_empilhadas": 0, "vetados": 0, "orfaos_de_revogado": 0}

    for base, versoes in grupos.items():
        if base in superados:
            relatorio["versoes_descartadas"] += len(versoes)
            continue

        escolhido = versoes[-1] if len(versoes) == 1 else vigente_do_grupo(versoes)
        relatorio["versoes_descartadas"] += len(versoes) - 1

        texto = redacao_vigente(escolhido.texto)
        mudanca = {"caminho": base}
        if texto != escolhido.texto:
            relatorio["redacoes_empilhadas"] += 1
            mudanca |= {"texto": texto, "hash_texto": _hash(texto)}

        if REVOGADO.search(texto):
            relatorio["revogados"] += 1
            relatorio["revogados_ids"].append(base)
            continue

        if VETADO.match(texto):
            relatorio["vetados"] += 1
            continue

        saida.append(escolhido.model_copy(update=mudanca))

    # Revogado o pai, os incisos e alíneas dele caem junto.
    revogados = set(relatorio["revogados_ids"])
    antes = len(saida)
    saida = [d for d in saida if not _tem_ancestral(d.caminho, revogados)]
    relatorio["orfaos_de_revogado"] = antes - len(saida)

    ordem = {d.caminho: i for i, d in enumerate(dispositivos)}
    saida.sort(key=lambda d: min(ordem[v.caminho] for v in grupos[d.caminho]))
    relatorio["saida"] = len(saida)
    return saida, relatorio