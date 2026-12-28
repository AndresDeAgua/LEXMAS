from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class TipoDispositivo(str, Enum):
    ARTIGO = "artigo"
    CAPUT = "caput"
    PARAGRAFO = "paragrafo"
    INCISO = "inciso"
    ALINEA = "alinea"
    ANEXO = "anexo"


class TipoRegra(str, Enum):
    BASE_CALCULO = "base_calculo"
    PERCENTUAL_MINIMO = "percentual_minimo"
    PERCENTUAL_MAXIMO = "percentual_maximo"
    DISTRIBUICAO = "distribuicao"
    ELEGIBILIDADE = "elegibilidade"
    PRAZO = "prazo"
    OBRIGACAO_ACESSORIA = "obrigacao_acessoria"
    PENALIDADE = "penalidade"
    # calendário de redução do IPI, art. 4º da Lei 8.248
    REDUCAO_TRIBUTARIA = "reducao_tributaria"


SIGLA_TIPO = {
    TipoRegra.BASE_CALCULO: "BASE",
    TipoRegra.PERCENTUAL_MINIMO: "PMIN",
    TipoRegra.PERCENTUAL_MAXIMO: "PMAX",
    TipoRegra.DISTRIBUICAO: "DIST",
    TipoRegra.ELEGIBILIDADE: "ELEG",
    TipoRegra.PRAZO: "PRAZ",
    TipoRegra.OBRIGACAO_ACESSORIA: "OBAC",
    TipoRegra.PENALIDADE: "PENA",
    TipoRegra.REDUCAO_TRIBUTARIA: "REDT",
}


class Categoria(str, Enum):
    INFORMATICA = "informatica"
    OUTRAS = "outras"


class Veredicto(str, Enum):
    APROVADA = "aprovada"
    REVISAR = "revisar"
    REJEITADA = "rejeitada"


class Severidade(str, Enum):
    BLOQUEANTE = "bloqueante"
    ALERTA = "alerta"
    INFORMATIVO = "informativo"


class DecisaoRevisor(str, Enum):
    CONCORDAR = "concordar"
    REJEITAR = "rejeitar"
    PEDIR_CONTEXTO = "pedir_mais_contexto"


class Dispositivo(BaseModel):
    norma_id: str
    caminho: str
    tipo: TipoDispositivo
    rotulo: str
    texto: str
    hash_texto: str
    pagina: int | None = None
    caminho_pai: str | None = None


class Norma(BaseModel):
    norma_id: str
    tipo: Literal["lei", "decreto", "portaria", "resolucao", "instrucao_normativa"]
    numero: str
    ano: int
    orgao: str
    ementa: str = ""
    data_publicacao: date | None = None
    url_fonte: str | None = None


class FundamentoLegal(BaseModel):
    norma_id: str
    caminho: str
    hash_texto: str
    trecho_literal: str


class Condicao(BaseModel):
    campo: str
    operador: Literal["eq", "neq", "in", "gte", "lte", "between"]
    valor: Any


class Regra(BaseModel):
    regra_id: str
    tipo: TipoRegra
    descricao: str
    aplicacao: str
    parametros: dict[str, Decimal | str | int | bool] = Field(default_factory=dict)
    condicoes: list[Condicao] = Field(default_factory=list)
    fundamento: list[FundamentoLegal] = Field(min_length=1)
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None
    precedencia: int = 1
    categoria: Categoria = Categoria.INFORMATICA
    subcategoria: str | None = None

    @field_validator("descricao", "aplicacao")
    @classmethod
    def _nao_vazio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("campo obrigatório vazio")
        return v.strip()


class RegraExtraida(BaseModel):
    regra: Regra
    confianca_extrator: float = Field(ge=0.0, le=1.0)
    observacao_extrator: str = ""


class FalhaDeterministica(BaseModel):
    codigo: str
    detalhe: str


class Julgamento(BaseModel):
    veredicto: Veredicto
    severidade: Severidade
    justificativa: str
    correcao_sugerida: str | None = None
    criterios_reprovados: list[str] = Field(default_factory=list)


class RevisaoHumana(BaseModel):
    decisao: DecisaoRevisor
    revisor: str
    nota: str = ""
    revisado_em: str


class RegistroIteracao(BaseModel):
    iteracao: int
    veredicto: Veredicto
    criterios_reprovados: list[str]
    hash_regra: str


class RegraJulgada(BaseModel):
    regra: Regra
    confianca_extrator: float
    observacao_extrator: str = ""
    falhas_deterministicas: list[FalhaDeterministica] = Field(default_factory=list)
    julgamento: Julgamento | None = None
    revisao_humana: RevisaoHumana | None = None
    historico: list[RegistroIteracao] = Field(default_factory=list)
    modelo_extrator: str
    modelo_validador: str | None = None
    motivo_encerramento: str = ""

    @property
    def aprovada(self) -> bool:
        if self.revisao_humana is not None:
            return self.revisao_humana.decisao == DecisaoRevisor.CONCORDAR
        return (not self.falhas_deterministicas
                and self.julgamento is not None
                and self.julgamento.veredicto == Veredicto.APROVADA)

    @property
    def pendente_revisao(self) -> bool:
        return self.revisao_humana is None


class ResultadoExtracao(BaseModel):
    norma: Norma
    executado_em: str
    modelo_extrator: str
    modelo_validador: str
    total_dispositivos: int
    dispositivos_com_regra: int
    regras: list[RegraJulgada]

    @property
    def aprovadas(self) -> list[RegraJulgada]:
        return [r for r in self.regras if r.aprovada]

    @property
    def para_revisao(self) -> list[RegraJulgada]:
        return [r for r in self.regras if not r.aprovada]