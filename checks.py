from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

from schemas import Dispositivo, FalhaDeterministica, Regra, TipoRegra


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", t)).strip().lower()


_UNIDADES = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete",
             "oito", "nove", "dez", "onze", "doze", "treze", "catorze", "quinze",
             "dezesseis", "dezessete", "dezoito", "dezenove"]
_DEZENAS = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta",
            "setenta", "oitenta", "noventa"]


def _inteiro_por_extenso(n: int) -> set[str]:
    """Formas por extenso de um inteiro de 0 a 100, incluindo variantes de gênero."""
    if n < 0 or n > 100:
        return set()
    if n == 100:
        return {"cem", "cento"}
    if n < 20:
        base = {_UNIDADES[n]}
        if n == 1:
            base |= {"uma"}
        if n == 2:
            base |= {"duas"}
        return base
    dezena, unidade = divmod(n, 10)
    if unidade == 0:
        return {_DEZENAS[dezena]}
    return {f"{_DEZENAS[dezena]} e {u}" for u in _inteiro_por_extenso(unidade)}


def _para_decimal(valor: object) -> Decimal | None:
    if valor is None or isinstance(valor, bool):
        return None
    try:
        return Decimal(str(valor).strip().rstrip("%").replace(",", "."))
    except (InvalidOperation, ValueError, ArithmeticError):
        return None


def _variantes(v: Decimal) -> set[str]:
    s = format(v.normalize(), "f")
    curto = s.rstrip("0").rstrip(".") if "." in s else s
    formas = {s, curto, s.replace(".", ","), curto.replace(".", ",")}

    inteiro, _, decimal = curto.partition(".")
    try:
        parte_inteira = int(inteiro)
    except ValueError:
        return formas

    if not decimal:
        formas |= _inteiro_por_extenso(parte_inteira)
    else:
        # percentual fracionário por extenso
        for i in _inteiro_por_extenso(parte_inteira):
            for d in _inteiro_por_extenso(int(decimal)):
                formas.add(f"{i} vírgula {d}")
    return formas


def verificar_regra(
    regra: Regra, dispositivos: dict[str, Dispositivo]
) -> list[FalhaDeterministica]:
    falhas: list[FalhaDeterministica] = []

    for f in regra.fundamento:
        d = dispositivos.get(f.caminho)

        if d is None:
            falhas.append(FalhaDeterministica(
                codigo="DISPOSITIVO_INEXISTENTE",
                detalhe=f"fundamento aponta para {f.caminho}, ausente do corpus"))
            continue

        if f.hash_texto != d.hash_texto:
            falhas.append(FalhaDeterministica(
                codigo="HASH_DIVERGENTE",
                detalhe=f"hash de {f.caminho} difere do texto do corpus"))

        if _norm(f.trecho_literal) not in _norm(d.texto):
            falhas.append(FalhaDeterministica(
                codigo="TRECHO_AUSENTE",
                detalhe=f"trecho citado não ocorre literalmente em {f.caminho}"))

    # o parâmetro numérico deve constar do texto-fonte
    corpo = " ".join(
        _norm(dispositivos[f.caminho].texto)
        for f in regra.fundamento if f.caminho in dispositivos
    )
    # e também do trecho citado
    trechos = " ".join(_norm(f.trecho_literal) for f in regra.fundamento)

    for chave, valor in regra.parametros.items():
        if isinstance(valor, bool) or not isinstance(valor, (int, Decimal, str)):
            continue
        try:
            numero = Decimal(str(valor))
        except (InvalidOperation, ValueError):
            continue
        variantes = _variantes(numero)
        if not any(v in corpo for v in variantes):
            falhas.append(FalhaDeterministica(
                codigo="PARAM_NAO_LITERAL",
                detalhe=f"{chave}={valor} não ocorre no texto do fundamento"))
        elif not any(v in trechos for v in variantes):
            falhas.append(FalhaDeterministica(
                codigo="PARAM_FORA_DO_TRECHO",
                detalhe=f"{chave}={valor} está no dispositivo mas não no trecho "
                        f"citado; amplie o trecho até incluir o número"))

    if regra.tipo in (TipoRegra.PERCENTUAL_MINIMO, TipoRegra.PERCENTUAL_MAXIMO):
        if not any(k.startswith("percentual") for k in regra.parametros):
            falhas.append(FalhaDeterministica(
                codigo="PARAM_FALTANTE",
                detalhe=f"tipo {regra.tipo.value} sem parâmetro 'percentual*'"))

    if regra.tipo is TipoRegra.REDUCAO_TRIBUTARIA:
        if not any(k.startswith("percentual") for k in regra.parametros):
            falhas.append(FalhaDeterministica(
                codigo="PARAM_FALTANTE",
                detalhe="regra de reducao_tributaria sem o percentual da redução"))

    if regra.tipo is TipoRegra.DISTRIBUICAO:
        # percentual opcional para parcelas sem cota própria
        faltando = {"grupo", "total_grupo"} - set(regra.parametros)
        if faltando:
            falhas.append(FalhaDeterministica(
                codigo="PARAM_FALTANTE",
                detalhe="regra de distribuicao sem " + ", ".join(sorted(faltando))
                        + ": sem esses campos a soma do grupo não é verificável"))
        # grupo é o caminho do dispositivo que declara o total
        elif (grupo := str(regra.parametros["grupo"])) not in dispositivos:
            caminhos = [f.caminho for f in regra.fundamento]
            falhas.append(FalhaDeterministica(
                codigo="GRUPO_NAO_CANONICO",
                detalhe=f"grupo '{grupo}' não é um caminho de dispositivo; use o "
                        f"caminho de onde consta o total_grupo (candidatos: "
                        f"{', '.join(caminhos)})"))

        for chave in ("percentual", "total_grupo"):
            if (bruto := regra.parametros.get(chave)) is not None \
                    and _para_decimal(bruto) is None:
                falhas.append(FalhaDeterministica(
                    codigo="PARAM_NAO_NUMERICO",
                    detalhe=f"{chave}={bruto!r} não é um decimal; use string "
                            f"com ponto, como \"2.3\""))

    if regra.tipo is TipoRegra.PRAZO:
        # prazo aceita data-limite ou periodicidade
        campos_prazo = {"data_limite", "janela_inicio", "janela_fim",
                        "periodicidade", "prazo_dias", "prazo_meses"}
        if not (campos_prazo & set(regra.parametros)):
            falhas.append(FalhaDeterministica(
                codigo="PARAM_FALTANTE",
                detalhe="regra de prazo sem data-limite, janela nem periodicidade"))

    # descrição não pode copiar o dispositivo
    if any(_norm(regra.descricao) in _norm(d.texto)
           for f in regra.fundamento if (d := dispositivos.get(f.caminho))):
        falhas.append(FalhaDeterministica(
            codigo="DESCRICAO_COPIADA",
            detalhe="descrição reproduz o texto legal em vez de enunciar a regra"))

    return falhas


def conferir_somas(
    regras: list[Regra], tolerancia: Decimal = Decimal("0.001")
) -> list[FalhaDeterministica]:
    falhas: list[FalhaDeterministica] = []
    grupos: dict[str, list[Regra]] = {}

    for r in regras:
        if r.tipo is TipoRegra.DISTRIBUICAO and (g := r.parametros.get("grupo")):
            grupos.setdefault(str(g), []).append(r)

    for grupo, membros in grupos.items():
        total = None
        for m in membros:
            if (bruto := m.parametros.get("total_grupo")) is not None:
                if (v := _para_decimal(bruto)) is not None:
                    total = v
                    break
                falhas.append(FalhaDeterministica(
                    codigo="TOTAL_GRUPO_INVALIDO",
                    detalhe=f"grupo '{grupo}': total_grupo={bruto!r} não é numérico"))
        if total is None:
            continue
        cotas = [v for m in membros
                 if (v := _para_decimal(m.parametros.get("percentual"))) is not None]
        sem_cota = len(membros) - len(cotas)
        soma = sum(cotas, Decimal(0))

        if soma > total + tolerancia:
            falhas.append(FalhaDeterministica(
                codigo="SOMA_DISTRIBUICAO",
                detalhe=f"grupo '{grupo}': parcelas somam {soma}, acima do total {total}"))
        elif abs(soma - total) > tolerancia and sem_cota == 0:
            # lacuna só quando todas as parcelas têm cota
            falhas.append(FalhaDeterministica(
                codigo="SOMA_DISTRIBUICAO",
                detalhe=f"grupo '{grupo}': parcelas somam {soma}, total declarado "
                        f"{total}, provável parcela faltante"))

    return falhas
