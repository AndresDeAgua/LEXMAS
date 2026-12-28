#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path

CRITERIOS = ("tipo_ok", "parametros_ok", "alcance_ok", "fundamento_ok")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / d
    meia = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, centro - meia), min(1.0, centro + meia)


def fleiss(respostas: list[list[str]]) -> float | None:
    """respostas: uma lista por item, com a resposta de cada avaliador."""
    itens = [r for r in respostas if len(r) > 1]
    if len(itens) < 2:
        return None
    n = len(itens[0])
    if any(len(r) != n for r in itens):
        return None
    categorias = sorted({v for r in itens for v in r})
    if len(categorias) < 2:
        return 1.0

    concordancia = []
    totais: Counter = Counter()
    for r in itens:
        c = Counter(r)
        totais.update(c)
        concordancia.append((sum(v * v for v in c.values()) - n) / (n * (n - 1)))
    p_obs = sum(concordancia) / len(itens)
    total = len(itens) * n
    p_esp = sum((totais[c] / total) ** 2 for c in categorias)
    if p_esp >= 1:
        return 1.0
    return (p_obs - p_esp) / (1 - p_esp)


def _julgamento(valor) -> str:
    # um avaliador digitou "simi" em uma célula
    texto = str(valor).strip().lower().replace("ã", "a")
    return "sim" if texto.startswith("sim") else texto


def ler_planilhas(pasta: Path) -> dict[str, dict[str, list[dict]]]:
    from openpyxl import load_workbook

    dados: dict[str, dict[str, list[dict]]] = {}
    for arquivo in sorted(pasta.glob("avaliacao_*.xlsx")):
        avaliador = arquivo.stem.replace("avaliacao_", "")
        wb = load_workbook(arquivo, data_only=True)
        abas: dict[str, list[dict]] = {}
        for nome in ("A_seletividade", "B_qualidade", "C_cobertura"):
            if nome not in wb.sheetnames:
                continue
            ws = wb[nome]
            cabecalho = [str(c.value) if c.value is not None else "" for c in ws[1]]
            linhas = []
            for linha in ws.iter_rows(min_row=2, values_only=True):
                if linha[0] is None:
                    continue
                linhas.append({
                    k: ("" if v is None else str(v).strip()
                        if k in ("id", "dispositivo") else _julgamento(v))
                    for k, v in zip(cabecalho, linha)})
            abas[nome] = linhas
        dados[avaliador] = abas
    return dados


def ler_gabarito(caminho: Path) -> dict[tuple[str, str], dict]:
    if not caminho.is_file():
        return {}
    with caminho.open(encoding="utf-8") as fh:
        return {(l["bloco"], l["id"]): l for l in csv.DictReader(fh)}


def _votos(dados: dict, aba: str, campo: str) -> dict[str, list[str]]:
    """Por item, a resposta de cada avaliador, na ordem das planilhas lidas."""
    por_item: dict[str, list[str]] = defaultdict(list)
    for _, abas in sorted(dados.items()):
        for linha in abas.get(aba, []):
            if valor := linha.get(campo, ""):
                por_item[linha["id"]].append(valor)
    return por_item


def _maioria(votos: list[str]) -> str:
    return Counter(votos).most_common(1)[0][0]


def _completos(por_item: dict[str, list[str]], n: int) -> dict[str, list[str]]:
    return {k: v for k, v in por_item.items() if len(v) == n}


def _unanimidade(completos: dict[str, list[str]]) -> float | None:
    if not completos:
        return None
    unanimes = sum(1 for v in completos.values() if len(set(v)) == 1)
    return unanimes / len(completos)


def _linha_proporcao(rotulo: str, k: int, n: int, extra: str = "") -> None:
    p, lo, hi = wilson(k, n)
    print(f"  {rotulo:<18} {k:>3}/{n:<3} = {p:.3f} IC95 [{lo:.3f}, {hi:.3f}]{extra}")


def bloco_a(dados: dict) -> None:
    n = len(dados)
    completos = _completos(_votos(dados, "A_seletividade", "enuncia_regra"), n)
    if not completos:
        print("\nbloco A: sem respostas")
        return
    maiorias = Counter(_maioria(v) for v in completos.values())
    nao = maiorias.get("nao", 0)

    print(f"\nbloco A: o que o zero-shot extrai e as skills não "
          f"({len(completos)} dispositivos, {n} avaliadores)")
    _linha_proporcao("não é regra", nao, len(completos))
    if (u := _unanimidade(completos)) is not None:
        print(f"  unanimidade        {u:.3f}")
    if (k := fleiss(list(completos.values()))) is not None:
        print(f"  kappa de Fleiss    {k:.3f}")


def bloco_b(dados: dict, gabarito: dict) -> None:
    n = len(dados)
    linhas = [l for abas in dados.values() for l in abas.get("B_qualidade", [])]
    if not linhas:
        print("\nbloco B: sem respostas")
        return

    print(f"\nbloco B: aceitação das regras da configuração completa "
          f"({n} avaliadores)")

    campos = ("aceita",) + CRITERIOS
    maiorias: dict[str, dict[str, str]] = {}
    for campo in campos:
        completos = _completos(_votos(dados, "B_qualidade", campo), n)
        maiorias[campo] = {k: _maioria(v) for k, v in completos.items()}
        sim = sum(1 for v in maiorias[campo].values() if v == "sim")
        u = _unanimidade(completos)
        extra = f"   unan. {u:.3f}" if u is not None else ""
        if (kp := fleiss(list(completos.values()))) is not None:
            extra += f"   kappa {kp:.3f}"
        _linha_proporcao(campo, sim, len(completos), extra)

    globais = maiorias["aceita"]
    conjuncao = {k: ("sim" if all(maiorias[c].get(k) == "sim" for c in CRITERIOS)
                     else "nao") for k in globais}
    divergem = sum(1 for k, v in globais.items() if conjuncao.get(k) != v)
    if globais:
        print(f"  o julgamento global difere da conjunção dos quatro critérios "
              f"em {divergem}/{len(globais)} regras")

    por_extrator: dict[str, Counter] = defaultdict(Counter)
    for dispositivo, veredicto in globais.items():
        g = gabarito.get(("B", dispositivo))
        if g:
            por_extrator[g["origem"].split("/")[0]][veredicto] += 1
    if por_extrator:
        print("\n  aceitação por extrator")
        for extrator, c in sorted(por_extrator.items()):
            _linha_proporcao(extrator, c["sim"], sum(c.values()))

    print("\n  critérios por extrator")
    print(f"    {'extrator':<14}" + "".join(f"{c.replace('_ok', '')[:7]:>9}" for c in CRITERIOS)
          + f"{'aceita':>9}")
    for extrator in sorted(por_extrator):
        celulas = []
        for campo in CRITERIOS + ("aceita",):
            itens = [k for k in maiorias[campo]
                     if (g := gabarito.get(("B", k)))
                     and g["origem"].split("/")[0] == extrator]
            sim = sum(1 for k in itens if maiorias[campo][k] == "sim")
            celulas.append(f"{sim / len(itens):.3f}" if itens else "-")
        print(f"    {extrator:<14}" + "".join(f"{c:>9}" for c in celulas))

    gap(globais, gabarito)


def gap(globais: dict[str, str], gabarito: dict) -> None:
    """Distância entre o validador automático e a maioria humana."""
    pares = []
    for dispositivo, humano in globais.items():
        g = gabarito.get(("B", dispositivo))
        if g and g.get("veredicto_validador"):
            pares.append((g["veredicto_validador"], humano))
    if not pares:
        print("\n  análise de distância: gabarito sem veredicto do validador")
        return

    n = len(pares)
    val_sim = sum(1 for v, _ in pares if v == "aprovada")
    hum_sim = sum(1 for _, h in pares if h == "sim")
    print(f"\n  análise de distância validador x painel ({n} regras)")
    _linha_proporcao("validador aceita", val_sim, n)
    _linha_proporcao("painel aceita", hum_sim, n)
    print(f"  distância          {(val_sim - hum_sim) / n:+.3f}")

    vp = sum(1 for v, h in pares if v == "aprovada" and h == "sim")
    fp = sum(1 for v, h in pares if v == "aprovada" and h == "nao")
    fn = sum(1 for v, h in pares if v != "aprovada" and h == "sim")
    vn = sum(1 for v, h in pares if v != "aprovada" and h == "nao")
    print(f"  aprovada e aceita {vp:>4}   aprovada e recusada {fp:>4}")
    print(f"  barrada e aceita  {fn:>4}   barrada e recusada  {vn:>4}")
    if vp + fp:
        _linha_proporcao("precisão", vp, vp + fp)
    if vp + fn:
        _linha_proporcao("cobertura", vp, vp + fn)
    print(f"  concordância bruta {(vp + vn) / n:.3f}")


def bloco_c(dados: dict) -> None:
    """Omissão: dispositivos sem regra que o painel considera que enunciam uma."""
    n = len(dados)
    completos = _completos(_votos(dados, "C_cobertura", "enuncia_regra"), n)
    if not completos:
        print("\nbloco C: sem respostas")
        return

    por_item = {k: _maioria(v) for k, v in completos.items()}
    omitidos = sum(1 for v in por_item.values() if v == "sim")

    print(f"\nbloco C: omissão ({len(completos)} dispositivos sem regra na "
          f"configuração completa)")
    _linha_proporcao("falso negativo", omitidos, len(completos))
    if (u := _unanimidade(completos)) is not None:
        print(f"  unanimidade        {u:.3f}")
    if (k := fleiss(list(completos.values()))) is not None:
        print(f"  kappa de Fleiss    {k:.3f}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Consolida a avaliação humana")
    ap.add_argument("--pasta", default="results/avaliacao")
    args = ap.parse_args()

    pasta = Path(args.pasta)
    dados = ler_planilhas(pasta)
    if not dados:
        print(f"nenhuma planilha em {pasta}")
        return 1
    print(f"{len(dados)} avaliadores: {', '.join(sorted(dados))}")

    gabarito = ler_gabarito(pasta / "gabarito.csv")
    bloco_a(dados)
    bloco_b(dados, gabarito)
    bloco_c(dados)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
