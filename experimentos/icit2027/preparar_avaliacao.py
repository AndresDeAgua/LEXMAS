#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(RAIZ / "skills/segment-norma/scripts"))

from segment import segmentar_pdf  # noqa: E402
from vigencia_icit2027 import filtrar_vigentes  # noqa: E402

BINARIO = '"sim,nao"'

INSTRUCOES = """\
Avaliação de regras extraídas da Lei 8.248/1991 — avaliador {avaliador}

Julgue cada linha contra o texto do dispositivo que está na própria linha. Não
é preciso consultar a lei fora da planilha. Você não verá de qual configuração
do sistema veio cada regra, e isso é proposital.

A escala é binária em todas as colunas de julgamento: "sim" ou "nao". Não há
opção intermediária. Quando a dúvida for real, decida pelo que você faria num
sistema de conformidade em produção e registre a hesitação na observação. A
escala é binária de propósito, porque o rótulo final de cada item é a maioria
dos três avaliadores e com três respostas binárias não existe empate.

Três abas, nesta ordem.

A_seletividade — Dispositivos em que uma configuração do sistema extraiu uma
regra e outra não. A coluna "tipo proposto" e as seguintes trazem a regra que
foi extraída.
  enuncia_regra: o dispositivo enuncia uma regra de conformidade, isto é, algo
  que uma empresa precise cumprir, apurar, observar ou que lhe conceda um
  benefício? Definições, remissões e disposições de organização administrativa
  não são regras de conformidade.
  regra_correta: se enuncia, a regra proposta corresponde ao que o dispositivo
  determina? Deixe em branco quando enuncia_regra for "nao".

B_qualidade — Regras produzidas pela configuração completa. Julgue cada regra
globalmente e, de forma independente, em cada um dos quatro campos que um
sistema de conformidade usa. O julgamento global não precisa ser a conjunção
dos quatro: responda o que você de fato faria com a regra.
  aceita: você adotaria essa regra num sistema de conformidade real, como
  está, sem edição.
  tipo_ok: o tipo corresponde ao que o dispositivo faz. Os tipos são
  base_calculo, percentual_minimo, percentual_maximo, distribuicao,
  elegibilidade, prazo, obrigacao_acessoria, penalidade, reducao_tributaria.
  parametros_ok: percentuais, bases, limites e prazos conferem com o texto.
  Numeral por extenso convertido para decimal e data convertida para
  AAAA-MM-DD são conversões legítimas.
  alcance_ok: as condições de aplicação não ampliam nem restringem as do
  dispositivo.
  fundamento_ok: o dispositivo citado e o trecho literal sustentam a regra.
  tipo_correto_se_nao: se o tipo estiver errado, escreva o correto, ou o que
  faltaria se nenhum servir.

C_cobertura — Dispositivos avulsos da lei, sem nenhuma regra ao lado. Mede o
que o sistema deixou de extrair, e por isso é a única aba que não parte do que
ele produziu. A pergunta é a mesma da aba A.
  enuncia_regra: o dispositivo enuncia uma regra de conformidade? Não é preciso
  escrever qual seria a regra, só decidir se existe uma.

Divergência entre avaliadores é dado, não erro: não combine respostas com os
outros avaliadores.
"""


def carregar(pasta: Path) -> dict[tuple[str, str], dict]:
    celulas = {}
    for arquivo in sorted(pasta.glob("*.json")):
        if arquivo.name.startswith("resumo_"):
            continue
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        if a := dados.get("ablacao"):
            celulas[(a["extrator"], a["config"])] = dados
    return celulas


def _caminho(regra: dict) -> str:
    fund = regra.get("fundamento") or []
    return fund[0]["caminho"] if fund else ""


def _veredicto(r: dict) -> str:
    julg = r.get("julgamento") or {}
    if julg.get("veredicto"):
        return julg["veredicto"]
    if r.get("falhas_deterministicas"):
        return "barrada_verificacao"
    return r.get("motivo_encerramento") or "sem_veredicto"


def _criterios_reprovados(r: dict) -> str:
    julg = r.get("julgamento") or {}
    return "; ".join(julg.get("criterios_reprovados") or [])


def bloco_seletividade(celulas: dict, corpus: dict, limite: int) -> list[dict]:
    """Dispositivos em que o zero-shot extraiu e a configuração com skills não."""
    itens: dict[str, dict] = {}
    for (extrator, config), celula in celulas.items():
        if config != "A":
            continue
        com_skills = celulas.get((extrator, "C"))
        if not com_skills:
            continue
        caminhos_c = {_caminho(r["regra"]) for r in com_skills["regras"]}
        for r in celula["regras"]:
            c = _caminho(r["regra"])
            if c in corpus and c not in caminhos_c and c not in itens:
                itens[c] = {"dispositivo": c, "texto": corpus[c].texto,
                            "regra_tipo": r["regra"]["tipo"],
                            "regra_descricao": r["regra"]["descricao"],
                            "regra_parametros": json.dumps(r["regra"]["parametros"],
                                                           ensure_ascii=False),
                            "origem": f"{extrator}/A",
                            "veredicto_validador": "",
                            "criterios_validador": ""}
    ordenados = sorted(itens.values(), key=lambda i: i["dispositivo"])
    random.shuffle(ordenados)
    return ordenados[:limite]


def bloco_qualidade(celulas: dict, corpus: dict, por_extrator: int) -> list[dict]:
    itens: list[dict] = []
    for (extrator, config), celula in sorted(celulas.items()):
        if config != "E":
            continue
        do_extrator = []
        for r in celula["regras"]:
            c = _caminho(r["regra"])
            if c not in corpus:
                continue
            fund = r["regra"]["fundamento"][0]
            do_extrator.append({
                "dispositivo": c,
                "texto": corpus[c].texto,
                "regra_tipo": r["regra"]["tipo"],
                "regra_descricao": r["regra"]["descricao"],
                "regra_aplicacao": r["regra"]["aplicacao"],
                "regra_parametros": json.dumps(r["regra"]["parametros"], ensure_ascii=False),
                "trecho_citado": fund["trecho_literal"],
                "origem": f"{extrator}/E",
                "veredicto_validador": _veredicto(r),
                "criterios_validador": _criterios_reprovados(r),
            })
        random.shuffle(do_extrator)
        itens.extend(do_extrator[:por_extrator])
    random.shuffle(itens)
    return itens


def bloco_cobertura(celulas: dict, corpus: dict, limite: int) -> list[dict]:
    com_regra: set[str] = set()
    for (_, config), celula in celulas.items():
        if config != "E":
            continue
        for r in celula["regras"]:
            if c := _caminho(r["regra"]):
                com_regra.add(c)

    sem_regra = [{"dispositivo": c, "texto": corpus[c].texto}
                 for c in sorted(corpus) if c not in com_regra]
    random.shuffle(sem_regra)
    return sem_regra[:limite]


def escrever(destino: Path, avaliador: str, seletividade: list[dict],
             qualidade: list[dict], cobertura: list[dict]) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()

    def aba(titulo: str, cabecalho: list[str], linhas: list[list],
            colunas_binarias: list[str]):
        ws = wb.create_sheet(titulo)
        ws.append(cabecalho)
        for linha in linhas:
            ws.append(linha)
        for coluna in colunas_binarias if linhas else ():
            dv = DataValidation(type="list", formula1=BINARIO, allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{coluna}2:{coluna}{len(linhas) + 1}")
        for col, larg in (("A", 10), ("B", 18), ("C", 90), ("D", 22),
                          ("E", 60), ("F", 40)):
            ws.column_dimensions[col].width = larg
        ws.freeze_panes = "A2"
        return ws

    wb.remove(wb.active)

    ws = wb.create_sheet("Instrucoes")
    ws.column_dimensions["A"].width = 110
    for linha in INSTRUCOES.format(avaliador=avaliador).split("\n"):
        ws.append([linha])
    for celula in ws["A"]:
        celula.alignment = Alignment(wrap_text=True)

    aba("A_seletividade",
        ["id", "dispositivo", "texto do dispositivo", "tipo proposto",
         "descricao proposta", "parametros", "enuncia_regra", "regra_correta",
         "observacao"],
        [[i["id"], i["dispositivo"], i["texto"], i["regra_tipo"],
          i["regra_descricao"], i["regra_parametros"], "", "", ""]
         for i in seletividade],
        ["G", "H"])

    aba("B_qualidade",
        ["id", "dispositivo", "texto do dispositivo", "tipo", "descricao",
         "aplicacao", "parametros", "trecho citado", "aceita", "tipo_ok",
         "parametros_ok", "alcance_ok", "fundamento_ok", "tipo_correto_se_nao",
         "observacao"],
        [[i["id"], i["dispositivo"], i["texto"], i["regra_tipo"],
          i["regra_descricao"], i["regra_aplicacao"], i["regra_parametros"],
          i["trecho_citado"], "", "", "", "", "", "", ""] for i in qualidade],
        ["I", "J", "K", "L", "M"])

    aba("C_cobertura",
        ["id", "dispositivo", "texto do dispositivo", "enuncia_regra",
         "observacao"],
        [[i["id"], i["dispositivo"], i["texto"], "", ""] for i in cobertura],
        ["D"])

    wb.save(destino)


def main() -> int:
    ap = argparse.ArgumentParser(description="Planilhas de avaliação humana")
    ap.add_argument("--pasta", default="results/ablacao")
    ap.add_argument("--saida", default="results/avaliacao")
    ap.add_argument("--pdf", default="data/normas/L8248-Lei_da_informatica.pdf")
    ap.add_argument("--norma-id", default="LEI-8248-1991")
    ap.add_argument("--avaliadores", default="QA1,QA2,QA3")
    ap.add_argument("--seletividade", type=int, default=30)
    ap.add_argument("--qualidade-por-extrator", type=int, default=30)
    ap.add_argument("--cobertura", type=int, default=30)
    ap.add_argument("--semente", type=int, default=20261017)
    args = ap.parse_args()

    random.seed(args.semente)
    dispositivos, _ = filtrar_vigentes(segmentar_pdf(args.pdf, args.norma_id))
    corpus = {d.caminho: d for d in dispositivos}
    celulas = carregar(Path(args.pasta))
    if not celulas:
        print(f"nenhuma célula em {args.pasta}")
        return 1

    avaliadores = [a.strip() for a in args.avaliadores.split(",") if a.strip()]
    seletividade = bloco_seletividade(celulas, corpus, args.seletividade)
    qualidade = bloco_qualidade(celulas, corpus, args.qualidade_por_extrator)
    cobertura = bloco_cobertura(celulas, corpus, args.cobertura)

    # id do item separado do caminho: duas regras podem vir do mesmo dispositivo
    for prefixo, itens in (("A", seletividade), ("B", qualidade), ("C", cobertura)):
        for n, item in enumerate(itens, 1):
            item["id"] = f"{prefixo}{n:03d}"

    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)

    # todos os avaliadores recebem os mesmos itens
    for avaliador in avaliadores:
        escrever(saida / f"avaliacao_{avaliador}.xlsx", avaliador,
                 seletividade, qualidade, cobertura)

    gabarito = []
    for bloco, itens in (("A", seletividade), ("B", qualidade)):
        for i in itens:
            gabarito.append({"bloco": bloco, "id": i["id"],
                             "dispositivo": i["dispositivo"],
                             "origem": i["origem"],
                             "veredicto_validador": i["veredicto_validador"],
                             "criterios_validador": i["criterios_validador"]})

    with (saida / "gabarito.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["bloco", "id", "dispositivo", "origem",
                                           "veredicto_validador",
                                           "criterios_validador"])
        w.writeheader()
        w.writerows(gabarito)

    por_extrator: dict[str, int] = {}
    for i in qualidade:
        extrator = i["origem"].split("/")[0]
        por_extrator[extrator] = por_extrator.get(extrator, 0) + 1

    print(f"bloco A, seletividade : {len(seletividade)} dispositivos")
    print(f"bloco B, qualidade    : {len(qualidade)} regras  ("
          + ", ".join(f"{k}={v}" for k, v in sorted(por_extrator.items())) + ")")
    print(f"bloco C, cobertura    : {len(cobertura)} dispositivos sem regra em E")
    print(f"\ntodos os itens vão para os {len(avaliadores)} avaliadores, "
          f"{len(seletividade) + len(qualidade) + len(cobertura)} linhas cada")
    print(f"planilhas e gabarito em {saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
