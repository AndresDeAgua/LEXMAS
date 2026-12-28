#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from consolidar_avaliacao import fleiss, ler_gabarito, ler_planilhas  # noqa: E402


def _votos(dados, aba, campo):
    por_item = {}
    for _, abas in sorted(dados.items()):
        for linha in abas.get(aba, []):
            por_item.setdefault(linha["id"], []).append(linha.get(campo, ""))
    return por_item


def _sim(votos):
    return sum(v == "sim" for v in votos) >= 2


def cohen_kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", default="results/avaliacao")
    args = ap.parse_args()
    pasta = Path(args.pasta)
    dados = ler_planilhas(pasta)
    gab = ler_gabarito(pasta / "gabarito.csv")

    # validador contra maioria do painel, bloco B
    aceita = _votos(dados, "B_qualidade", "aceita")
    ids = sorted(aceita)
    painel = [int(_sim(aceita[i])) for i in ids]
    validador = [int(gab[("B", i)]["veredicto_validador"] == "aprovada") for i in ids]
    print(f"kappa de Cohen validador x painel: {cohen_kappa(validador, painel):.3f}")
    for extrator in sorted({gab[("B", i)]["origem"].split("/")[0] for i in ids}):
        sel = [k for k, i in enumerate(ids) if gab[("B", i)]["origem"].startswith(extrator)]
        v = sum(validador[k] for k in sel) / len(sel)
        p = sum(painel[k] for k in sel) / len(sel)
        print(f"  {extrator:<12} validador {v:.3f}  painel {p:.3f}  delta {v - p:+.3f}")

    # aceitação por tipo de regra
    tipos = {l["id"]: l.get("tipo", "") for l in next(iter(dados.values()))["B_qualidade"]}
    por_tipo = Counter()
    aceitas = Counter()
    for k, i in enumerate(ids):
        por_tipo[tipos[i]] += 1
        aceitas[tipos[i]] += painel[k]
    print("\naceitação por tipo")
    for t, n in por_tipo.most_common():
        print(f"  {t:<22} {aceitas[t]:>2}/{n}")

    # sensibilidade às listas de exclusão do art. 16-A
    print("\nsem os incisos das listas de exclusão do art. 16-A")
    for aba, campo, rotulo in (("C_cobertura", "enuncia_regra", "omissão"),
                               ("A_seletividade", "enuncia_regra", "seletividade")):
        votos = _votos(dados, aba, campo)
        disp = {l["id"]: l["dispositivo"] for l in next(iter(dados.values()))[aba]}
        if aba == "C_cobertura":
            fora = [i for i in votos if not disp[i].startswith(("art16a.par1.inc", "art16a.par2.inc"))]
        else:
            fora = [i for i in votos if not disp[i].startswith("art16a")]
        itens = [votos[i] for i in fora]
        unan = sum(len(set(v)) == 1 for v in itens) / len(itens)
        print(f"  {rotulo:<13} n={len(itens):>2}  sim={sum(_sim(v) for v in itens):>2}"
              f"  unanimidade {unan:.3f}  kappa {fleiss(itens):.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
