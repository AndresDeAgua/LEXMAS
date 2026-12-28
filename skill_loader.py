from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from constants import SKILLS_DIR


AGENT_SKILLS: dict[str, list[str]] = {
    "extractor": [
        "segment-norma",           # determinística
        "extract-regra",
        "normalize-regra",         # determinística
        "format-regra-schema",
        "enforce-fundamentacao",
    ],
    "validator": [
        "check-ancoragem",
        "check-valores",
        "check-tipo",
        "check-aplicabilidade",
        "check-completude",
        "emit-feedback",
    ],
}

# skills de script determinístico, sem corpo enviado ao modelo
SKILLS_DETERMINISTICAS = {"segment-norma", "normalize-regra"}



RE_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)


@dataclass
class Skill:
    nome: str
    descricao: str
    corpo: str
    referencias: dict[str, str] = field(default_factory=dict)
    scripts: list[Path] = field(default_factory=list)

    @property
    def tamanho(self) -> int:
        return len(self.corpo) + sum(len(v) for v in self.referencias.values())

    def render(self) -> str:
        partes = [f"<skill name=\"{self.nome}\">", self.corpo]
        for arquivo, conteudo in sorted(self.referencias.items()):
            partes.append(f"\n<reference file=\"{arquivo}\">\n{conteudo}\n</reference>")
        partes.append("</skill>")
        return "\n".join(partes)


def _parse_frontmatter(texto: str) -> tuple[dict[str, str], str]:
    m = RE_FRONTMATTER.match(texto)
    if not m:
        raise ValueError("SKILL.md sem frontmatter YAML")
    meta: dict[str, str] = {}
    for linha in m.group(1).split("\n"):
        if ":" in linha:
            chave, _, valor = linha.partition(":")
            meta[chave.strip()] = valor.strip()
    return meta, texto[m.end():].strip()


def carregar_skill(nome: str) -> Skill:
    base = SKILLS_DIR / nome
    caminho = base / "SKILL.md"
    if not caminho.is_file():
        raise FileNotFoundError(f"skill ausente: {caminho}")

    meta, corpo = _parse_frontmatter(caminho.read_text(encoding="utf-8"))
    if meta.get("name") != nome:
        raise ValueError(f"frontmatter de {nome} declara name={meta.get('name')!r}")
    if not meta.get("description"):
        raise ValueError(f"skill {nome} sem description no frontmatter")

    referencias = {
        f.name: f.read_text(encoding="utf-8")
        for f in sorted((base / "references").glob("*.md"))
    } if (base / "references").is_dir() else {}

    scripts = sorted((base / "scripts").glob("*.py")) if (base / "scripts").is_dir() else []

    return Skill(nome=nome, descricao=meta["description"], corpo=corpo,
                 referencias=referencias, scripts=scripts)


def skills_for(papel: str) -> list[Skill]:
    """Skills que compõem o system prompt do papel, na ordem declarada."""
    if papel not in AGENT_SKILLS:
        raise KeyError(f"papel desconhecido: {papel}")
    return [
        carregar_skill(n)
        for n in AGENT_SKILLS[papel]
        if n not in SKILLS_DETERMINISTICAS
    ]


def contexto_para(papel: str) -> str:
    """Concatena os corpos das skills do papel em um bloco de system prompt."""
    return "\n\n".join(s.render() for s in skills_for(papel))


def relatorio_skills() -> str:
    """Tamanho do contexto de cada papel."""
    linhas = []
    for papel, nomes in AGENT_SKILLS.items():
        total = 0
        linhas.append(f"{papel}:")
        for n in nomes:
            s = carregar_skill(n)
            marca = " (determinística, fora do prompt)" if n in SKILLS_DETERMINISTICAS else ""
            linhas.append(f"  {n:<24} {s.tamanho:>6} chars{marca}")
            if n not in SKILLS_DETERMINISTICAS:
                total += s.tamanho
        linhas.append(f"  {'TOTAL NO PROMPT':<24} {total:>6} chars\n")
    return "\n".join(linhas)
