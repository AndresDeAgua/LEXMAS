#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(RAIZ / "skills/segment-norma/scripts"))

from segment import segmentar_pdf  # noqa: E402
from vigencia import filtrar_vigentes as filtro_corrigido  # noqa: E402
from vigencia_icit2027 import filtrar_vigentes as filtro_ablacao  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default="data/normas/L8248-Lei_da_informatica.pdf")
    ap.add_argument("--norma-id", default="LEI-8248-1991")
    args = ap.parse_args()

    blocos = segmentar_pdf(args.pdf, args.norma_id)
    usados, _ = filtro_ablacao(blocos)
    corrigidos, rel = filtro_corrigido(blocos)
    print(f"blocos segmentados        {len(blocos)}")
    print(f"filtro da ablação         {len(usados)}")
    print(f"filtro corrigido          {len(corrigidos)}")
    for chave in ("revogados", "vetados", "orfaos_de_revogado"):
        if chave in rel:
            print(f"  {chave:<22} {rel[chave]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
