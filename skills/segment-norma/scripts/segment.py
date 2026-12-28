from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from schemas import Dispositivo, TipoDispositivo  # noqa: E402

RE_ARTIGO = re.compile(r"^\s*Art\.?\s*(\d+)[ºo°]?(?:\s*\.\s*)?[ºo°]?(?:-([A-Z])\b)?\s*[.\-–—]?\s*", re.I)
RE_PARAGRAFO_N = re.compile(r"^\s*§\s*(\d+)[ºo°]?(?:\s*\.\s*)?[ºo°]?(?:\s*-\s*([A-Z])\b)?\s*[.\-–—]?\s*")
RE_PARAGRAFO_U = re.compile(r"^\s*Par[áa]grafo\s+[úu]nico\s*[.\-–—]?\s*", re.I)
RE_INCISO = re.compile(r"^\s*([IVXLCDM]{1,7})\s*[-–—)\.]\s+")
RE_ALINEA = re.compile(r"^\s*([a-z])\s*[)\.]\s+")
RE_ANEXO = re.compile(r"^\s*ANEXO\s+([IVXLCDM0-9]+)", re.I)
# artigo de outra norma transcrito dentro de um artigo alterador
RE_ARTIGO_CITADO = re.compile(r'^\s*["“”]\s*Art\.?\s*(\d+)(?:[ºo°]|\.)?\s*', re.I)

RE_RUIDO = re.compile(
    r"^\s*(?:P[áa]gina\s+\d+|\d+\s*/\s*\d+|Presid[êe]ncia da Rep[úu]blica"
    r"|Casa Civil|Subchefia para Assuntos Jur[íi]dicos|www\.|https?://)",
    re.I,
)

ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFC", texto)
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)
    return re.sub(r"\s+", " ", t).strip()


def hash_texto(texto: str) -> str:
    return hashlib.sha256(normalizar(texto).encode("utf-8")).hexdigest()


def romano_para_int(r: str) -> int:
    total = anterior = 0
    for ch in reversed(r.upper()):
        v = ROMANOS.get(ch, 0)
        total += v if v >= anterior else -v
        anterior = max(anterior, v)
    return total


def segmentar(paginas: list[tuple[int, str]], norma_id: str) -> list[Dispositivo]:
    """Emite um Dispositivo por unidade normativa encontrada."""
    saida: list[Dispositivo] = []
    artigo = paragrafo = inciso = None
    ultimo_inciso = 0
    buffer: list[str] = []
    corrente: dict | None = None

    vistos: dict[str, int] = {}

    def unico(caminho: str) -> str:
        if caminho not in vistos:
            vistos[caminho] = 1
            return caminho
        vistos[caminho] += 1
        return f"{caminho}~{vistos[caminho]}"

    def fechar() -> None:
        nonlocal buffer, corrente
        if corrente:
            texto = normalizar(" ".join(buffer))
            if texto:
                corrente["caminho"] = unico(corrente["caminho"])
                saida.append(Dispositivo(
                    norma_id=norma_id, caminho=corrente["caminho"],
                    tipo=corrente["tipo"], rotulo=corrente["rotulo"],
                    texto=texto, hash_texto=hash_texto(texto),
                    pagina=corrente["pagina"], caminho_pai=corrente["pai"],
                ))
        buffer, corrente = [], None

    def abrir(caminho, tipo, rotulo, pagina, pai, resto) -> None:
        nonlocal buffer, corrente
        fechar()
        corrente = {"caminho": caminho, "tipo": tipo, "rotulo": rotulo,
                    "pagina": pagina, "pai": pai}
        buffer = [resto] if resto.strip() else []

    for pagina, texto_pagina in paginas:
        for linha in texto_pagina.split("\n"):
            if not linha.strip() or RE_RUIDO.match(linha):
                continue

            if m := RE_ANEXO.match(linha):
                artigo = f"anexo{m.group(1).lower()}"
                paragrafo = inciso = None
                ultimo_inciso = 0
                abrir(artigo, TipoDispositivo.ANEXO, m.group(0).strip(),
                      pagina, None, linha[m.end():])
                continue

            if artigo and (m := RE_ARTIGO_CITADO.match(linha)):
                citado = f"cit{m.group(1)}"
                paragrafo, inciso, ultimo_inciso = None, None, 0
                pai = artigo.split(".cit")[0]
                artigo = f"{pai}.{citado}"
                abrir(f"{artigo}.caput", TipoDispositivo.CAPUT, m.group(0).strip(),
                      pagina, pai, linha[m.end():])
                continue

            if m := RE_ARTIGO.match(linha):
                artigo = f"art{m.group(1)}{(m.group(2) or '').lower()}"
                paragrafo = inciso = None
                ultimo_inciso = 0
                abrir(f"{artigo}.caput", TipoDispositivo.CAPUT, m.group(0).strip(),
                      pagina, artigo, linha[m.end():])
                continue

            if artigo and (m := RE_PARAGRAFO_U.match(linha)):
                paragrafo, inciso, ultimo_inciso = "paru", None, 0
                abrir(f"{artigo}.paru", TipoDispositivo.PARAGRAFO, "Parágrafo único",
                      pagina, artigo, linha[m.end():])
                continue

            if artigo and (m := RE_PARAGRAFO_N.match(linha)):
                # sufixo de letra: "§ 2º-A" vira par2a, não colide com par2
                sufixo = (m.group(2) or "").lower()
                paragrafo, inciso, ultimo_inciso = f"par{m.group(1)}{sufixo}", None, 0
                abrir(f"{artigo}.{paragrafo}", TipoDispositivo.PARAGRAFO,
                      m.group(0).strip(), pagina, artigo, linha[m.end():])
                continue

            # romano só se for o próximo da sequência
            if artigo and (m := RE_INCISO.match(linha)):
                if romano_para_int(m.group(1)) == ultimo_inciso + 1:
                    ultimo_inciso += 1
                    inciso = f"inc{m.group(1).upper()}"
                    pai = f"{artigo}.{paragrafo}" if paragrafo else f"{artigo}.caput"
                    abrir(f"{pai}.{inciso}", TipoDispositivo.INCISO,
                          m.group(1).upper(), pagina, pai, linha[m.end():])
                    continue

            if inciso and (m := RE_ALINEA.match(linha)):
                pai = (f"{artigo}.{paragrafo}.{inciso}" if paragrafo
                       else f"{artigo}.caput.{inciso}")
                abrir(f"{pai}.al{m.group(1)}", TipoDispositivo.ALINEA, m.group(1),
                      pagina, pai, linha[m.end():])
                continue

            buffer.append(linha.strip())

    fechar()
    return saida


def extrair_paginas(caminho_pdf: str) -> list[tuple[int, str]]:
    import pdfplumber
    with pdfplumber.open(caminho_pdf) as pdf:
        return [(i, p.extract_text() or "") for i, p in enumerate(pdf.pages, 1)]


def segmentar_pdf(caminho_pdf: str, norma_id: str) -> list[Dispositivo]:
    return segmentar(extrair_paginas(caminho_pdf), norma_id)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("uso: segment.py <pdf> <norma_id>")
    disp = segmentar_pdf(sys.argv[1], sys.argv[2])
    print(json.dumps([d.model_dump(mode="json") for d in disp],
                     ensure_ascii=False, indent=2))
