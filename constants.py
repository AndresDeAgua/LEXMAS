from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SKILLS_DIR = RAIZ / "skills"


@dataclass(frozen=True)
class Modelo:
    nome: str
    temperatura: float = 0.0
    max_tokens: int = 8000
    quantizacao: str | None = None
    familia: str | None = None
    pensa: bool = False
    host: str | None = None
    keep_alive: int | str = 0
    contexto: int = 8192


# host nulo usa OLLAMA_HOST ou localhost
RESIDENCIA = "40m"
CONTEXTO = 12288
ORCAMENTO = 3000

REGISTRO: dict[str, Modelo] = {
    "qwen35-9b":   Modelo("qwen3.5:9b", familia="qwen", contexto=CONTEXTO,
                          max_tokens=ORCAMENTO, keep_alive=RESIDENCIA),
    "qwen35-27b":  Modelo("qwen3.5:27b", familia="qwen", contexto=CONTEXTO,
                          max_tokens=ORCAMENTO, keep_alive=RESIDENCIA),
    "gemma3-27b":  Modelo("gemma3:27b", familia="gemma", contexto=CONTEXTO,
                          max_tokens=ORCAMENTO, keep_alive=RESIDENCIA),
    "llama33-70b": Modelo("llama3.3:70b", familia="llama", contexto=CONTEXTO,
                          max_tokens=ORCAMENTO, keep_alive=RESIDENCIA),
}

VALIDADOR_PADRAO = "llama33-70b"
EXTRATORES_ABLACAO = ["qwen35-9b", "qwen35-27b", "gemma3-27b"]

MAX_ITERACOES = 12
CONFIANCA_MINIMA = 0.70
