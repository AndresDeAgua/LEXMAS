#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    if n == 0:
        return 0.0, 0.0, 0.0
    import math
    p = k / n
    d = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / d
    meia = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, centro - meia), min(1.0, centro + meia)


def carregar(pasta: Path, config: str) -> dict[str, dict]:
    celulas: dict[str, dict] = {}
    for arquivo in sorted(pasta.glob("*.json")):
        if arquivo.name.startswith("resumo_"):
            continue
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        a = dados.get("ablacao")
        if a and a["config"] == config:
            celulas[a["extrator"]] = dados
    return celulas


def iteracao_de_saida(regra: dict) -> int:
    historico = regra.get("historico") or []
    iteracoes = [h.get("iteracao", 0) for h in historico if h.get("iteracao")]
    return max(iteracoes) if iteracoes else 1


def curva(celula: dict, teto: int) -> tuple[list[int], Counter, int]:
    """Aceitas por iteração, motivos de encerramento, total de regras."""
    aceitas = [0] * (teto + 1)
    motivos: Counter = Counter()
    total = 0
    for r in celula["regras"]:
        total += 1
        motivo = r.get("motivo_encerramento") or "sem_motivo"
        motivos[motivo] += 1
        julg = r.get("julgamento") or {}
        if julg.get("veredicto") != "aprovada":
            continue
        k = min(iteracao_de_saida(r), teto)
        aceitas[k] += 1
    return aceitas, motivos, total


def main() -> int:
    ap = argparse.ArgumentParser(description="Curva de convergência do ciclo")
    ap.add_argument("--pasta", default="results/ablacao")
    ap.add_argument("--saida", default="results/ablacao/analise")
    ap.add_argument("--config", default="E")
    ap.add_argument("--teto", type=int, default=12)
    args = ap.parse_args()

    celulas = carregar(Path(args.pasta), args.config)
    if not celulas:
        print(f"nenhuma célula {args.config} em {args.pasta}")
        return 1

    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    linhas: list[dict] = []

    for extrator, celula in sorted(celulas.items()):
        aceitas, motivos, total = curva(celula, args.teto)
        acumulado = 0
        print(f"\n{extrator}  ({total} regras emitidas)")
        print("  it  aceitas  acumulado  quota   IC95")
        for k in range(1, args.teto + 1):
            acumulado += aceitas[k]
            if aceitas[k] == 0 and k > 1 and acumulado == sum(aceitas[1:k]):
                continue
            p, lo, hi = wilson(acumulado, total)
            print(f"  {k:>2}  {aceitas[k]:>7}  {acumulado:>9}  {p:.3f}  "
                  f"[{lo:.3f}, {hi:.3f}]")
            linhas.append({"extrator": extrator, "iteracao": k,
                           "aceitas_na_iteracao": aceitas[k],
                           "acumulado": acumulado, "total": total,
                           "quota": round(p, 4), "ic_baixo": round(lo, 4),
                           "ic_alto": round(hi, 4)})

        primeira, _, _ = wilson(aceitas[1], total)
        final, lo_f, hi_f = wilson(acumulado, total)
        print(f"  passada única        : {primeira:.3f}")
        print(f"  taxa de convergência : {final:.3f} IC95 [{lo_f:.3f}, {hi_f:.3f}]")
        print(f"  ganho do ciclo       : {final - primeira:+.3f}")
        m = celula["ablacao"].get("medidas", {})
        chamadas = m.get("chamadas_extrator", 0) + m.get("chamadas_validador", 0)
        if acumulado:
            print(f"  custo                : {chamadas / acumulado:.1f} chamadas "
                  f"por regra aprovada ({chamadas} chamadas)")
        print("  resíduo: " + ", ".join(f"{k}={v}" for k, v in motivos.most_common()
                                        if k != "aprovada"))

    if linhas:
        destino = saida / "convergencia.csv"
        with destino.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(linhas[0]))
            w.writeheader()
            w.writerows(linhas)
        print(f"\n{destino}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
