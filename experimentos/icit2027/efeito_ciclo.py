#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def carregar(pasta: Path) -> dict[str, dict[str, dict]]:
    celulas: dict[str, dict[str, dict]] = defaultdict(dict)
    for arquivo in sorted(pasta.glob("*.json")):
        if arquivo.name.startswith("resumo_"):
            continue
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        a = dados.get("ablacao")
        if a and a["config"] in ("D", "E"):
            celulas[a["extrator"]][a["config"]] = dados
    return celulas


def por_dispositivo(celula: dict) -> dict[str, dict]:
    """Estado de cada dispositivo: tem regra, tem falha determinística, foi aprovada."""
    estado: dict[str, dict] = defaultdict(
        lambda: {"regras": 0, "com_falha": 0, "aprovadas": 0, "codigos": set()})
    for r in celula["regras"]:
        fund = r["regra"].get("fundamento") or []
        if not fund:
            continue
        e = estado[fund[0]["caminho"]]
        e["regras"] += 1
        falhas = r.get("falhas_deterministicas") or []
        if falhas:
            e["com_falha"] += 1
            e["codigos"].update(f["codigo"] for f in falhas)
        j = r.get("julgamento") or {}
        if j.get("veredicto") == "aprovada":
            e["aprovadas"] += 1
    return estado


def comparar(d: dict, e: dict) -> tuple[dict, list[dict]]:
    ed, ee = por_dispositivo(d), por_dispositivo(e)
    contagem = {"mantido_limpo": 0, "quebrado": 0, "recuperado": 0,
                "nao_recuperado": 0, "so_em_D": 0, "so_em_E": 0}
    detalhe: list[dict] = []

    for caminho in sorted(set(ed) | set(ee)):
        if caminho not in ee:
            contagem["so_em_D"] += 1
            continue
        if caminho not in ed:
            contagem["so_em_E"] += 1
            continue

        falhou_d = ed[caminho]["com_falha"] > 0
        falhou_e = ee[caminho]["com_falha"] > 0
        if not falhou_d and not falhou_e:
            contagem["mantido_limpo"] += 1
        elif not falhou_d and falhou_e:
            contagem["quebrado"] += 1
            detalhe.append({"dispositivo": caminho, "transicao": "limpo_em_D_falha_em_E",
                            "codigos_E": "; ".join(sorted(ee[caminho]["codigos"]))})
        elif falhou_d and not falhou_e:
            contagem["recuperado"] += 1
            detalhe.append({"dispositivo": caminho, "transicao": "falha_em_D_limpo_em_E",
                            "codigos_E": ""})
        else:
            contagem["nao_recuperado"] += 1
    return contagem, detalhe


def main() -> int:
    ap = argparse.ArgumentParser(description="Efeito do ciclo iterativo, por dispositivo")
    ap.add_argument("--pasta", default="results/ablacao")
    ap.add_argument("--saida", default="results/ablacao/analise")
    args = ap.parse_args()

    celulas = carregar(Path(args.pasta))
    if not celulas:
        print(f"nenhuma célula D ou E em {args.pasta}")
        return 1

    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    linhas = []

    for extrator, configs in sorted(celulas.items()):
        if "D" not in configs or "E" not in configs:
            print(f"{extrator}: falta a célula D ou a E, pulando")
            continue
        c, detalhe = comparar(configs["D"], configs["E"])
        tocados = c["quebrado"] + c["recuperado"] + c["nao_recuperado"]
        print(f"\n{extrator}")
        print(f"  limpos em D que seguem limpos em E : {c['mantido_limpo']:>3}")
        print(f"  limpos em D que QUEBRAM em E       : {c['quebrado']:>3}")
        print(f"  com falha em D recuperados em E    : {c['recuperado']:>3}")
        print(f"  com falha em D que seguem falhando : {c['nao_recuperado']:>3}")
        print(f"  dispositivos só em D / só em E     : {c['so_em_D']} / {c['so_em_E']}")
        if tocados:
            print(f"  saldo do ciclo: {c['recuperado'] - c['quebrado']:+d} "
                  f"({c['recuperado']} recuperados, {c['quebrado']} quebrados)")
        for linha in detalhe:
            linhas.append({"extrator": extrator, **linha})

    if linhas:
        destino = saida / "efeito_ciclo.csv"
        with destino.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["extrator", "dispositivo",
                                               "transicao", "codigos_E"])
            w.writeheader()
            w.writerows(linhas)
        print(f"\n{destino}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
