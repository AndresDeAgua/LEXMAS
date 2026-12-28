#!/usr/bin/env python3
"""Tabelas da ablação a partir dos JSON de results/ablacao."""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ORDEM = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4}


def normalizar(caminho: str) -> str:
    c = caminho.strip().strip("[]").strip()
    if "/" in c:
        c = c.rsplit("/", 1)[-1]
    return c


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / d
    meia = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, centro - meia), min(1.0, centro + meia)


def carregar(pasta: Path) -> list[dict]:
    celulas = []
    for arquivo in sorted(pasta.glob("*.json")):
        if arquivo.name.startswith("resumo_"):
            continue
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        if "ablacao" not in dados:
            continue
        dados["_arquivo"] = arquivo.name
        celulas.append(dados)
    return sorted(celulas, key=lambda c: (c["ablacao"]["extrator"],
                                          ORDEM.get(c["ablacao"]["config"], 9)))


def integridade(celula: dict, corpus: set[str]) -> tuple[int, int]:
    total = fora = 0
    for r in celula["regras"]:
        fund = r["regra"].get("fundamento") or []
        if not fund:
            continue
        total += 1
        if fund[0]["caminho"] not in corpus:
            fora += 1
    return fora, total


def linha(celula: dict, corpus: set[str]) -> dict:
    a, m = celula["ablacao"], celula["ablacao"]["medidas"]
    propostos = m.get("itens_propostos") or 0
    validas = propostos - m.get("descartadas_esquema", 0)
    conf, lo, hi = wilson(validas, propostos)
    fora, total_fund = integridade(celula, corpus) if corpus else (0, 0)
    integra, ilo, ihi = wilson(total_fund - fora, total_fund) if corpus else (0, 0, 0)
    return {
        "extrator": a["extrator"],
        "config": a["config"],
        "rotulo": a["rotulo"],
        "dispositivos": m["dispositivos"],
        "com_regra": m["dispositivos_com_regra"],
        "regras": m["regras"],
        "propostos": propostos,
        "descartadas": m.get("descartadas_esquema", 0),
        "conformidade": round(conf, 3),
        "conf_ic95": f"[{lo:.3f}, {hi:.3f}]",
        "fora_corpus": fora,
        "integridade": round(integra, 3),
        "integ_ic95": f"[{ilo:.3f}, {ihi:.3f}]",
        "vazias": m.get("respostas_vazias", 0),
        "erros_modelo": m.get("erros_modelo", 0),
        "barradas": m["barradas_verificacao"],
        "chamadas_ext": m["chamadas_extrator"],
        "chamadas_val": m["chamadas_validador"],
        "iteracoes": m["iteracoes"],
        "segundos": round(m["segundos"], 1),
        "s_por_disp": round(m["segundos"] / max(1, m["dispositivos"]), 2),
    }


def tabela(linhas: list[dict]) -> None:
    cols = ["extrator", "config", "com_regra", "regras", "propostos", "descartadas",
            "conformidade", "fora_corpus", "integridade", "vazias", "barradas",
            "iteracoes", "s_por_disp"]
    larg = {c: max(len(c), *(len(str(l[c])) for l in linhas)) for c in cols}
    print(" ".join(c.rjust(larg[c]) for c in cols))
    for l in linhas:
        print(" ".join(str(l[c]).rjust(larg[c]) for c in cols))


def falhas(celulas: list[dict]) -> None:
    print("\nfalhas determinísticas por código")
    for c in celulas:
        a = c["ablacao"]
        f = a["medidas"].get("falhas_por_codigo") or {}
        if f:
            itens = ", ".join(f"{k}={v}" for k, v in sorted(f.items(), key=lambda p: -p[1]))
            print(f"  {a['extrator']:<12} {a['config']}  {itens}")


def ciclo(celulas: list[dict]) -> None:
    casos = [c for c in celulas if c["ablacao"]["config"] == "E"]
    if not casos:
        return
    print("\nciclo iterativo (config E)")
    for c in casos:
        a, m = c["ablacao"], c["ablacao"]["medidas"]
        disp = m["dispositivos"]
        vereditos = Counter()
        motivos = Counter()
        max_iter = 0
        for r in c["regras"]:
            motivos[r.get("motivo_encerramento") or "-"] += 1
            if r.get("julgamento"):
                vereditos[r["julgamento"]["veredicto"]] += 1
            max_iter = max(max_iter, len(r.get("historico") or []))
        print(f"  {a['extrator']}")
        print(f"    iterações {m['iteracoes']} para {disp} dispositivos "
              f"({m['iteracoes'] / max(1, disp):.2f} por dispositivo), "
              f"máximo observado numa regra: {max_iter}")
        print(f"    chamadas: {m['chamadas_extrator']} extrator, "
              f"{m['chamadas_validador']} validador")
        if vereditos:
            print("    veredictos: " + ", ".join(f"{k}={v}" for k, v in vereditos.most_common()))
        print("    encerramento: " + ", ".join(f"{k}={v}" for k, v in motivos.most_common()))


def _caminhos(celula: dict, corpus: set[str]) -> set[str]:
    saida = set()
    for r in celula["regras"]:
        fund = r["regra"].get("fundamento") or []
        if not fund:
            continue
        c = normalizar(fund[0]["caminho"])
        if not corpus or c in corpus:
            saida.add(c)
    return saida


def divergencia(celulas: list[dict], saida: Path, corpus: set[str]) -> None:
    por_ext: dict[str, dict[str, dict]] = defaultdict(dict)
    for c in celulas:
        por_ext[c["ablacao"]["extrator"]][c["ablacao"]["config"]] = c

    print("\ndivergência entre zero-shot (A) e skills (C), só caminhos resolvíveis")
    registros = []
    for ext, configs in sorted(por_ext.items()):
        if "A" not in configs or "C" not in configs:
            continue
        a, c = _caminhos(configs["A"], corpus), _caminhos(configs["C"], corpus)
        print(f"  {ext:<12} só em A: {len(a - c):>3}   só em C: {len(c - a):>3}   "
              f"em ambas: {len(a & c):>3}")
        for caminho in sorted(a - c):
            registros.append({"extrator": ext, "dispositivo": caminho, "so_em": "A"})
        for caminho in sorted(c - a):
            registros.append({"extrator": ext, "dispositivo": caminho, "so_em": "C"})

    if registros:
        with saida.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["extrator", "dispositivo", "so_em"])
            w.writeheader()
            w.writerows(registros)
        print(f"  -> {saida}")


def carregar_corpus(pdf: str, norma_id: str) -> set[str]:
    import sys
    raiz = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(raiz))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(raiz / "skills/segment-norma/scripts"))
    from segment import segmentar_pdf
    from vigencia_icit2027 import filtrar_vigentes
    dispositivos, _ = filtrar_vigentes(segmentar_pdf(pdf, norma_id))
    return {d.caminho for d in dispositivos}


def rejeicoes(celulas: list[dict], saida: Path, limite: int) -> None:
    """Amostra de reprovações do validador."""
    registros = []
    for c in celulas:
        if c["ablacao"]["config"] != "E":
            continue
        n = 0
        for r in c["regras"]:
            j = r.get("julgamento")
            if not j or j["veredicto"] == "aprovada" or n >= limite:
                continue
            n += 1
            fund = (r["regra"].get("fundamento") or [{}])[0]
            registros.append({
                "extrator": c["ablacao"]["extrator"],
                "dispositivo": fund.get("caminho", ""),
                "tipo": r["regra"]["tipo"],
                "veredicto": j["veredicto"],
                "criterios": "; ".join(j.get("criterios_reprovados") or []),
                "justificativa": (j.get("justificativa") or "").replace("\n", " ")[:400],
                "trecho": (fund.get("trecho_literal") or "").replace("\n", " ")[:200],
            })
    if registros:
        with saida.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(registros[0]))
            w.writeheader()
            w.writerows(registros)
        print(f"\namostra de reprovações do validador -> {saida}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Analisa a matriz de ablação")
    ap.add_argument("--pasta", default="results/ablacao")
    ap.add_argument("--saida", default="results/ablacao/analise")
    ap.add_argument("--pdf", default="data/normas/L8248-Lei_da_informatica.pdf")
    ap.add_argument("--norma-id", default="LEI-8248-1991")
    ap.add_argument("--amostra", type=int, default=15)
    args = ap.parse_args()

    try:
        corpus = carregar_corpus(args.pdf, args.norma_id)
        print(f"corpus de referência: {len(corpus)} dispositivos\n")
    except Exception as e:  # noqa: BLE001
        print(f"corpus indisponível ({type(e).__name__}), integridade não medida\n")
        corpus = set()

    pasta = Path(args.pasta)
    celulas = carregar(pasta)
    if not celulas:
        print(f"nenhuma célula em {pasta}")
        return 1

    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)

    linhas = [linha(c, corpus) for c in celulas]
    tabela(linhas)

    csv_path = saida / "tabela_ablacao.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)

    falhas(celulas)
    ciclo(celulas)
    divergencia(celulas, saida / "divergencia_A_C.csv", corpus)
    rejeicoes(celulas, saida / "rejeicoes_validador.csv", args.amostra)

    print(f"\n{csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
