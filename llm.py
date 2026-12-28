from __future__ import annotations

import json
import os
import re
import time

import requests

from constants import Modelo


class ErroModelo(RuntimeError):
    pass


def _host(m: Modelo | None = None) -> str:
    if m is not None and m.host:
        return m.host.rstrip("/")
    return os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")


def extrair_json(bruto: str) -> dict | list:
    """Recupera JSON mesmo quando o modelo envolve em cerca de código."""
    t = bruto.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    for abre, fecha in (("[", "]"), ("{", "}")):
        i, j = t.find(abre), t.rfind(fecha)
        if i != -1 and j > i:
            try:
                return json.loads(t[i:j + 1])
            except json.JSONDecodeError:
                continue
    raise ErroModelo(f"resposta não é JSON válido: {bruto[:300]}")


def _post(m: Modelo, sistema: str, usuario: str,
          pensa: bool, orcamento: int) -> dict:
    corpo = {
        "model": m.nome,
        "stream": False,
        "format": "json",
        "think": pensa,
        "keep_alive": m.keep_alive,
        "options": {"temperature": m.temperatura,
                    "num_predict": orcamento,
                    "num_ctx": m.contexto},
        "messages": [{"role": "system", "content": sistema},
                     {"role": "user", "content": usuario}],
    }
    try:
        r = requests.post(f"{_host(m)}/api/chat", timeout=(5, 900), json=corpo)
    except requests.ConnectionError as e:
        raise ErroModelo(
            f"Ollama inacessível em {_host(m)}. Suba o serviço ou ajuste o host."
        ) from e

    # Servidor antigo ou modelo sem suporte a raciocínio recusa o campo "think".
    if r.status_code == 400 and "think" in r.text.lower():
        corpo.pop("think")
        r = requests.post(f"{_host(m)}/api/chat", timeout=(5, 900), json=corpo)

    if r.status_code == 404:
        raise ErroModelo(
            f"modelo '{m.nome}' não está no Ollama de {_host(m)}.")
    r.raise_for_status()
    return r.json()


def chamar(m: Modelo, sistema: str, usuario: str) -> dict | list:
    payload = _post(m, sistema, usuario, m.pensa, m.max_tokens)
    conteudo = payload.get("message", {}).get("content", "")

    if not conteudo.strip():
        # pensamento e resposta dividem o orçamento de tokens
        pensamento = payload.get("message", {}).get("thinking") or ""
        motivo = payload.get("done_reason", "?")
        print(f"    [vazio] {m.nome}: content vazio "
              f"(done_reason={motivo}, thinking={len(pensamento)} chars). "
              "Repetindo sem raciocínio e com orçamento dobrado.")
        payload = _post(m, sistema, usuario, False, m.max_tokens * 2)
        conteudo = payload.get("message", {}).get("content", "")

    if not conteudo.strip():
        raise ErroModelo(
            f"{m.nome} devolveu content vazio duas vezes "
            f"(done_reason={payload.get('done_reason')}). "
            "Aumente max_tokens em constants.py ou troque de modelo.")

    return extrair_json(conteudo)


def residentes(host: str | None = None) -> dict[str, int]:
    """Modelos na VRAM agora, com o tamanho que ocupam."""
    alvo = host or _host()
    try:
        r = requests.get(f"{alvo}/api/ps", timeout=(5, 10))
        r.raise_for_status()
        return {m["name"]: m.get("size_vram", m.get("size", 0))
                for m in r.json().get("models", [])}
    except Exception:
        return {}


def fora_da_vram(host: str | None = None) -> list[tuple[str, float]]:
    alvo = host or _host()
    try:
        r = requests.get(f"{alvo}/api/ps", timeout=(5, 10))
        r.raise_for_status()
        fora = []
        for m in r.json().get("models", []):
            total, vram = m.get("size", 0), m.get("size_vram", 0)
            if total and vram < total:
                fora.append((m["name"], 1 - vram / total))
        return fora
    except Exception:
        return []


def carregar(m: Modelo) -> float:
    t = time.time()
    r = requests.post(f"{_host(m)}/api/generate", timeout=(5, 1800),
                      json={"model": m.nome, "prompt": "",
                            "keep_alive": m.keep_alive})
    r.raise_for_status()
    return time.time() - t


def descarregar(nome: str, host: str | None = None) -> None:
    alvo = host or _host()
    try:
        requests.post(f"{alvo}/api/generate", timeout=(5, 300),
                      json={"model": nome, "prompt": "", "keep_alive": 0})
    except Exception as e:  # noqa: BLE001
        print(f"    [vram] não liberou {nome}: {type(e).__name__}")


def liberar_vram(manter: set[str], host: str | None = None) -> list[str]:
    """Descarrega todo modelo residente que não esteja em uso nesta etapa."""
    alvo = host or _host()
    soltos = [n for n in residentes(alvo)
              if not any(n == k or n.startswith(k + ":") for k in manter)]
    for n in soltos:
        descarregar(n, alvo)
    return soltos


def modelos_disponiveis(host: str | None = None) -> set[str]:
    """Tags instaladas no Ollama. Conjunto vazio se o serviço não responder."""
    alvo = host or _host()
    try:
        r = requests.get(f"{alvo}/api/tags", timeout=(5, 10))
        r.raise_for_status()
        return {m["name"] for m in r.json().get("models", [])}
    except Exception:
        return set()


def _instalado(nome: str, tags: set[str]) -> bool:
    return any(t == nome or t.startswith(nome + ":") or t.startswith(nome + "-")
               for t in tags)


def exigir_modelos_distintos(extrator: Modelo, validador: Modelo) -> None:
    if extrator.nome == validador.nome:
        raise ErroModelo(
            "extrator e validador precisam ser modelos distintos; "
            f"ambos estão configurados como {extrator.nome}")

    if extrator.familia and extrator.familia == validador.familia:
        print(
            f"\n  AVISO: extrator ({extrator.nome}) e validador ({validador.nome}) "
            f"são da família '{extrator.familia}'.\n"
            "  O par exercita o pipeline, mas não serve para medir qualidade:\n"
            "  modelos da mesma linhagem compartilham vieses de leitura, e o\n"
            "  validador tende a aprovar o que o extrator errou.\n"
        )


def conferir_instalacao(*modelos: Modelo) -> None:
    """Confere se os modelos estão instalados no host."""
    por_host: dict[str, list[Modelo]] = {}
    for m in modelos:
        por_host.setdefault(_host(m), []).append(m)

    faltando: list[str] = []
    for host, ms in por_host.items():
        instalados = modelos_disponiveis(host)
        if not instalados:
            raise ErroModelo(f"Ollama não respondeu em {host}. Verifique o serviço.")
        for m in ms:
            if not _instalado(m.nome, instalados):
                faltando.append(f"{m.nome} (host {host})")

    if faltando:
        raise ErroModelo("modelos ausentes no Ollama:\n  " + "\n  ".join(faltando))