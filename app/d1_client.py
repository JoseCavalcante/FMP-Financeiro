# app/d1_client.py
# Cliente HTTP para a REST API do Cloudflare D1
# Documentação: https://developers.cloudflare.com/api/operations/cloudflare-d1-query-database

import logging
from typing import Any

import requests

from app.config import get_settings

logger = logging.getLogger(__name__)


def _base_url() -> str:
    """Monta a URL base do endpoint D1 para o banco configurado."""
    cfg = get_settings()
    return (
        f"https://api.cloudflare.com/client/v4"
        f"/accounts/{cfg.cf_account_id}"
        f"/d1/database/{cfg.cf_d1_db_id}/query"
    )


def _headers() -> dict:
    """Cabeçalhos de autenticação para o D1."""
    cfg = get_settings()
    return {
        "Authorization": f"Bearer {cfg.cf_d1_token}",
        "Content-Type": "application/json",
    }


# Sessão HTTP compartilhada — reutiliza conexões TCP (keep-alive)
# Reduz ~200-400ms de handshake a cada chamada
_session: requests.Session | None = None


def _get_session() -> requests.Session:
    """Retorna (ou cria) a sessão HTTP compartilhada."""
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update(_headers())
    else:
        # Atualiza token caso tenha mudado
        _session.headers["Authorization"] = f"Bearer {get_settings().cf_d1_token}"
    return _session


def execute_sql(sql: str, params: list | None = None) -> dict:
    """
    Executa uma query SQL no Cloudflare D1 via REST API.

    Args:
        sql: Instrução SQL com placeholders `?` para parâmetros.
        params: Lista de valores a substituir nos placeholders (evita SQL injection).

    Returns:
        Dicionário com as chaves `results` (lista de linhas) e `meta` (metadados).

    Raises:
        RuntimeError: Em caso de erro retornado pela API ou falha HTTP.
    """
    payload: dict[str, Any] = {"sql": sql}
    if params:
        payload["params"] = params

    try:
        resp = _get_session().post(
            _base_url(),
            json=payload,
            timeout=30,
        )
        resp.raise_for_status()
    except requests.exceptions.RequestException as exc:
        logger.error("Erro ao chamar D1 REST API: %s", exc)
        raise RuntimeError(f"Falha na conexão com o D1: {exc}") from exc

    data = resp.json()

    # A API retorna {"success": false, "errors": [...]} em casos de erro lógico
    if not data.get("success", False):
        errors = data.get("errors", [])
        msg = "; ".join(str(e) for e in errors) if errors else "Erro desconhecido do D1"
        logger.error("D1 retornou erro: %s | SQL: %s", msg, sql)
        raise RuntimeError(f"Erro D1: {msg}")

    # Resultado vem dentro de data["result"][0]
    result_block = data.get("result", [{}])
    first = result_block[0] if result_block else {}
    return {
        "results": first.get("results", []),
        "meta": first.get("meta", {}),
    }


# ─ Helpers de conveniência ───────────────────────────────────────────────────

def fetch_all(sql: str, params: list | None = None) -> list[dict]:
    """Retorna todas as linhas de uma SELECT."""
    return execute_sql(sql, params).get("results", [])


def fetch_one(sql: str, params: list | None = None) -> dict | None:
    """Retorna a primeira linha ou None."""
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: list | None = None) -> dict:
    """Executa INSERT/UPDATE/DELETE e retorna metadados."""
    return execute_sql(sql, params).get("meta", {})


# ─ Inicialização das tabelas ─────────────────────────────────────────────────

INIT_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0,
    is_approved   INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);"""

INIT_SQL_PRICES = """
CREATE TABLE IF NOT EXISTS prices (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol     TEXT NOT NULL,
    date       TEXT NOT NULL,
    close      REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(symbol, date)
);"""


def init_db() -> None:
    """
    Cria as tabelas necessárias no D1 (idempotente).
    Usa uma sessão HTTP com keep-alive para as chamadas sequenciais,
    reduzindo o overhead de conexão.
    """
    cfg = get_settings()
    url = _base_url()
    headers = _headers()

    logger.info("Inicializando tabelas no Cloudflare D1...")
    try:
        # Sessão reutilizada para as 2 queries — keep-alive reduz latência
        with requests.Session() as s:
            s.headers.update(headers)
            for sql in [INIT_SQL, INIT_SQL_PRICES]:
                resp = s.post(url, json={"sql": sql}, timeout=30)
                resp.raise_for_status()
                data = resp.json()
                if not data.get("success", False):
                    errors = data.get("errors", [])
                    msg = "; ".join(str(e) for e in errors)
                    raise RuntimeError(f"Erro D1: {msg}")
        logger.info("Tabelas 'users' e 'prices' garantidas no D1.")
    except Exception as exc:
        logger.error("Falha ao inicializar tabelas D1: %s", exc)
        raise
