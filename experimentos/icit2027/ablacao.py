from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agents.extractor import AgenteExtrator, AgenteValidador  # noqa: E402
from checks import verificar_regra  # noqa: E402
from constants import CONFIANCA_MINIMA, MAX_ITERACOES, Modelo  # noqa: E402
from prompts.regra_prompts import VALIDADOR_SYSTEM_PROMPT  # noqa: E402
from schemas import (  # noqa: E402
    Dispositivo, Norma, RegistroIteracao, RegraJulgada, ResultadoExtracao, Veredicto,
)
from skill_loader import contexto_para  # noqa: E402

ESQUEMA = """\
Responda apenas com um objeto JSON no formato:

{"regras": [{"regra": {"regra_id": "", "tipo": "", "descricao": "", "aplicacao": "",
"parametros": {}, "condicoes": [], "fundamento": [{"norma_id": "", "caminho": "",
"hash_texto": "", "trecho_literal": ""}], "precedencia": 1},
"confianca_extrator": 0.0, "observacao_extrator": ""}]}

tipo assume um destes valores: base_calculo, percentual_minimo, percentual_maximo,
distribuicao, elegibilidade, prazo, obrigacao_acessoria, penalidade,
reducao_tributaria.

parametros guarda os valores da regra, um por chave, sempre escalares: número,
texto ou booleano, nunca objetos aninhados.

condicoes guarda objetos com campo, operador e valor. operador assume um destes
valores: eq, neq, in, gte, lte, between.

fundamento cita o dispositivo de origem com o hash_texto copiado da entrada e o
trecho literal que sustenta a regra.

Se o dispositivo não enunciar nenhuma regra, devolva {"regras": []}.
"""

EXEMPLOS = """\
Exemplos de saída bem formada, extraídos de outra norma:

Dispositivo: "Art. 5º A contribuição mensal corresponderá a 3% (três por cento)
da folha de salários do mês anterior."
Saída: {"regras": [{"regra": {"regra_id": "R1", "tipo": "percentual_minimo",
"descricao": "Fixa contribuição mensal proporcional à folha de salários.",
"aplicacao": "Multiplicar a folha do mês anterior pelo percentual e comparar com o recolhido.",
"parametros": {"percentual_minimo": "3.0", "base": "folha_de_salarios"},
"condicoes": [], "fundamento": [{"norma_id": "EXEMPLO", "caminho": "art5.caput",
"hash_texto": "<hash da entrada>", "trecho_literal": "3% (três por cento) da folha de salários"}],
"precedencia": 1}, "confianca_extrator": 0.9, "observacao_extrator": ""}]}

Dispositivo: "Art. 9º Esta Lei entra em vigor na data de sua publicação."
Saída: {"regras": []}
"""

CABECALHO = """\
Você é o agente de extração de um pipeline de conformidade normativa. Recebe um
dispositivo da legislação de PD&I da Zona Franca de Manaus e devolve as regras
que ele enuncia, em JSON.
"""


@dataclass(frozen=True)
class Config:
    nome: str
    rotulo: str
    exemplos: bool = False
    skills: bool = False
    verificacoes: bool = False
    validador: bool = False
    max_iteracoes: int = 1

    def system_prompt(self) -> str:
        if self.skills:
            return CABECALHO + "\n" + ESQUEMA + "\n" + contexto_para("extractor")
        if self.exemplos:
            return CABECALHO + "\n" + ESQUEMA + "\n" + EXEMPLOS
        return CABECALHO + "\n" + ESQUEMA


CONFIGS: dict[str, Config] = {
    "A": Config("A", "zero-shot"),
    "B": Config("B", "few-shot", exemplos=True),
    "C": Config("C", "skills", skills=True),
    "D": Config("D", "skills+verif", skills=True, verificacoes=True),
    "E": Config("E", "completo", skills=True, verificacoes=True,
                validador=True, max_iteracoes=MAX_ITERACOES),
}


@dataclass
class Medidas:
    dispositivos: int = 0
    dispositivos_com_regra: int = 0
    regras: int = 0
    itens_propostos: int = 0
    descartadas_esquema: int = 0
    respostas_vazias: int = 0
    erros_modelo: int = 0
    campos_invalidos: dict[str, int] = field(default_factory=dict)
    barradas_verificacao: int = 0
    falhas_por_codigo: dict[str, int] = field(default_factory=dict)
    chamadas_extrator: int = 0
    chamadas_validador: int = 0
    iteracoes: int = 0
    segundos: float = 0.0


class OrquestradorAblacao:
    def __init__(self, cfg: Config, extrator: Modelo, validador: Modelo | None):
        self.cfg = cfg
        self.extrator = AgenteExtrator(extrator)
        self.extrator.system_prompt = cfg.system_prompt()
        self.validador = None
        if cfg.validador:
            if validador is None:
                raise ValueError(f"config {cfg.nome} exige modelo validador")
            self.validador = AgenteValidador(validador)
            self.validador.system_prompt = VALIDADOR_SYSTEM_PROMPT
        self.m = Medidas()

    def _uma_passada(self, alvo, indice, norma_id, feedback):
        self.m.chamadas_extrator += 1
        return self.extrator.extrair(alvo, indice, norma_id, feedback)

    def processar_dispositivo(self, alvo: Dispositivo,
                              indice: dict[str, Dispositivo],
                              norma_id: str) -> list[RegraJulgada]:
        feedback = ""
        historico: list[RegistroIteracao] = []
        saida: list[RegraJulgada] = []

        for iteracao in range(1, self.cfg.max_iteracoes + 1):
            self.m.iteracoes += 1
            extraidas = self._uma_passada(alvo, indice, norma_id, feedback)
            if not extraidas:
                break

            precisa_revisar = False
            acumulado: list[str] = []
            saida = []

            for ex in extraidas:
                base = RegraJulgada(
                    regra=ex.regra,
                    confianca_extrator=ex.confianca_extrator,
                    observacao_extrator=ex.observacao_extrator,
                    modelo_extrator=self.extrator.modelo.nome,
                    historico=list(historico))

                if self.cfg.verificacoes:
                    falhas = verificar_regra(ex.regra, indice)
                    if falhas:
                        base.falhas_deterministicas = falhas
                        base.motivo_encerramento = "falha_deterministica"
                        self.m.barradas_verificacao += 1
                        for f in falhas:
                            self.m.falhas_por_codigo[f.codigo] = \
                                self.m.falhas_por_codigo.get(f.codigo, 0) + 1
                        acumulado.append(f"[{ex.regra.regra_id}] "
                                         + "; ".join(f"{f.codigo}: {f.detalhe}" for f in falhas))
                        precisa_revisar = True
                        saida.append(base)
                        continue

                if self.validador is None:
                    base.motivo_encerramento = "sem_validador"
                    saida.append(base)
                    continue

                if ex.confianca_extrator < CONFIANCA_MINIMA:
                    base.motivo_encerramento = "confianca_abaixo_do_minimo"
                    saida.append(base)
                    continue

                self.m.chamadas_validador += 1
                julg = self.validador.julgar(ex.regra, indice)
                base.julgamento = julg
                base.modelo_validador = self.validador.modelo.nome
                base.historico.append(RegistroIteracao(
                    iteracao=iteracao, veredicto=julg.veredicto,
                    criterios_reprovados=julg.criterios_reprovados, hash_regra=""))

                if julg.veredicto is Veredicto.REJEITADA:
                    base.motivo_encerramento = "rejeitada"
                elif julg.veredicto is Veredicto.REVISAR:
                    precisa_revisar = True
                    acumulado.append(f"[{ex.regra.regra_id}] {julg.justificativa} "
                                     f"Correção: {julg.correcao_sugerida or '—'}")
                saida.append(base)

            if not precisa_revisar or iteracao >= self.cfg.max_iteracoes:
                for r in saida:
                    if r.motivo_encerramento:
                        continue
                    pendente = r.julgamento and r.julgamento.veredicto is Veredicto.REVISAR
                    r.motivo_encerramento = "teto_de_iteracoes" if pendente else "aprovada"
                break

            historico = saida[0].historico if saida else historico
            feedback = "\n".join(acumulado)

        return saida

    def executar(self, norma: Norma, dispositivos: list[Dispositivo],
                 indice: dict[str, Dispositivo]) -> ResultadoExtracao:
        t0 = time.time()
        todas: list[RegraJulgada] = []
        self.m.dispositivos = len(dispositivos)

        for i, d in enumerate(dispositivos, 1):
            print(f"  [{i}/{len(dispositivos)}] {d.caminho}", flush=True)
            try:
                julgadas = self.processar_dispositivo(d, indice, norma.norma_id)
            except Exception as e:  # noqa: BLE001
                print(f"      falha: {type(e).__name__}: {e}", flush=True)
                continue
            if julgadas:
                self.m.dispositivos_com_regra += 1
                todas.extend(julgadas)

        self.m.regras = len(todas)
        self.m.segundos = time.time() - t0
        for chave, valor in self.extrator.contadores.items():
            setattr(self.m, chave, valor)
        self.m.campos_invalidos = dict(self.extrator.campos_invalidos)

        for n, r in enumerate(todas, 1):
            r.regra.regra_id = f"{self.cfg.nome}-{n:04d}"

        return ResultadoExtracao(
            norma=norma,
            executado_em=datetime.now(timezone.utc).isoformat(),
            modelo_extrator=self.extrator.modelo.nome,
            modelo_validador=self.validador.modelo.nome if self.validador else "",
            total_dispositivos=len(dispositivos),
            dispositivos_com_regra=self.m.dispositivos_com_regra,
            regras=todas)
