#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(RAIZ / "skills/segment-norma/scripts"))

import constants  # noqa: E402
import llm  # noqa: E402
from ablacao import CONFIGS, OrquestradorAblacao  # noqa: E402
from constants import REGISTRO  # noqa: E402
from schemas import Norma  # noqa: E402
from segment import segmentar_pdf  # noqa: E402
from vigencia_icit2027 import filtrar_vigentes  # noqa: E402


def _norma(norma_id: str) -> Norma:
    meta = getattr(constants, "NORMAS_NUCLEO", {}).get(norma_id)
    return Norma(norma_id=norma_id,
                 tipo=meta[0] if meta else "lei",
                 numero=meta[1] if meta else norma_id,
                 ano=meta[2] if meta else 0,
                 orgao=meta[3] if meta else "")


def _gb(bytes_: int) -> float:
    return bytes_ / 1024 ** 3


def preparar_vram(modelos: list, manter_todos: bool) -> float:
    if not manter_todos:
        soltos = llm.liberar_vram({m.nome for m in modelos})
        if soltos:
            print(f"    [vram] descarregados: {', '.join(soltos)}", flush=True)

    carga = 0.0
    for m in modelos:
        s = llm.carregar(m)
        carga += s
        print(f"    [vram] {m.nome} residente em {s:.0f}s", flush=True)

    ocupado = sum(llm.residentes().values())
    print(f"    [vram] {_gb(ocupado):.0f} GB em uso", flush=True)
    for nome, fracao in llm.fora_da_vram():
        print(f"    [vram] AVISO: {nome} com {fracao:.0%} na CPU, "
              "os tempos desta célula não são comparáveis", flush=True)
    return carga


def main() -> int:
    ap = argparse.ArgumentParser(description="Matriz de ablação")
    ap.add_argument("pdf")
    ap.add_argument("norma_id")
    ap.add_argument("--configs", default="A,B,C,D,E")
    ap.add_argument("--extratores",
                    default=",".join(getattr(constants, "EXTRATORES_ABLACAO", [])),
                    help="chaves do REGISTRO, separadas por vírgula")
    ap.add_argument("--validador", default=getattr(constants, "VALIDADOR_PADRAO", None))
    ap.add_argument("--prefixo", default="")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--saida", default="results/ablacao")
    ap.add_argument("--sem-filtro-vigencia", action="store_true")
    ap.add_argument("--manter-modelos", action="store_true",
                    help="não descarrega modelos entre células da matriz")
    args = ap.parse_args()

    dispositivos = segmentar_pdf(args.pdf, args.norma_id)
    if not args.sem_filtro_vigencia:
        dispositivos, rel = filtrar_vigentes(dispositivos)
        print(f"vigência: {rel['entrada']} -> {rel['saida']} dispositivos "
              f"({rel['versoes_descartadas']} versões antigas, {rel['revogados']} revogados)")
    indice = {d.caminho: d for d in dispositivos}
    alvos = [d for d in dispositivos if d.caminho.startswith(args.prefixo)] \
        if args.prefixo else dispositivos
    if args.limite:
        alvos = alvos[:args.limite]

    configs = [CONFIGS[c.strip().upper()] for c in args.configs.split(",") if c.strip()]
    extratores = [e.strip() for e in args.extratores.split(",") if e.strip()]
    for e in extratores:
        if e not in REGISTRO:
            print(f"extrator '{e}' não está no REGISTRO")
            return 1

    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    norma = _norma(args.norma_id)
    total = len(configs) * len(extratores)

    print(f"{args.norma_id}: {len(dispositivos)} dispositivos, {len(alvos)} alvos")
    print(f"{total} execuções: {len(configs)} configs x {len(extratores)} extratores\n")

    linhas = []
    n = 0
    for chave_ext in extratores:
        for cfg in configs:
            n += 1
            tag = f"{args.norma_id}_{cfg.nome}_{chave_ext}"
            destino = saida / f"{tag}.json"
            if destino.exists():
                print(f"[{n}/{total}] {tag} já existe, pulando")
                continue

            print(f"[{n}/{total}] config {cfg.nome} ({cfg.rotulo}) · extrator {chave_ext}",
                  flush=True)
            validador = REGISTRO[args.validador] if cfg.validador else None
            necessarios = [REGISTRO[chave_ext]] + ([validador] if validador else [])
            try:
                carga = preparar_vram(necessarios, args.manter_modelos)
                orq = OrquestradorAblacao(cfg, REGISTRO[chave_ext], validador)
                res = orq.executar(norma, alvos, indice)
            except Exception as e:  # noqa: BLE001
                print(f"    abortada: {type(e).__name__}: {e}\n", flush=True)
                continue

            payload = res.model_dump(mode="json")
            payload["ablacao"] = {
                "config": cfg.nome,
                "rotulo": cfg.rotulo,
                "exemplos": cfg.exemplos,
                "skills": cfg.skills,
                "verificacoes": cfg.verificacoes,
                "validador": cfg.validador,
                "max_iteracoes": cfg.max_iteracoes,
                "extrator": chave_ext,
                "modelo_extrator": REGISTRO[chave_ext].nome,
                "modelo_validador": validador.nome if validador else None,
                "carga_segundos": round(carga, 1),
                "medidas": asdict(orq.m),
            }
            destino.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                               encoding="utf-8")

            m = orq.m
            linhas.append({"config": cfg.nome, "rotulo": cfg.rotulo, "extrator": chave_ext,
                           "carga_segundos": round(carga, 1),
                           **{k: v for k, v in asdict(m).items() if k != "falhas_por_codigo"}})
            print(f"    {m.regras} regras · {m.barradas_verificacao} barradas · "
                  f"{m.chamadas_extrator} chamadas extrator · "
                  f"{m.chamadas_validador} validador · {m.segundos:.0f}s\n", flush=True)

    if not args.manter_modelos:
        soltos = llm.liberar_vram(set())
        if soltos:
            print(f"[vram] GPU liberada: {', '.join(soltos)}")

    if linhas:
        resumo = saida / f"resumo_{args.norma_id}_{datetime.now(timezone.utc):%Y%m%d-%H%M}.json"
        resumo.write_text(json.dumps(linhas, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"resumo: {resumo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
