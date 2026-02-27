# app/repositories/prices.py
# Operações de banco de dados para a tabela `prices`

import logging
from datetime import datetime, timezone
from typing import Optional

from app import d1_client as db

logger = logging.getLogger(__name__)


def ultima_data_gravada(symbol: str) -> Optional[str]:
    """
    Retorna a data mais recente gravada para o símbolo, ou None se não houver dados.
    """
    row = db.fetch_one(
        "SELECT MAX(date) AS ultima FROM prices WHERE symbol = ?",
        [symbol],
    )
    return row["ultima"] if row else None


def inserir_precos(registros: list[dict]) -> int:
    """
    Insere uma lista de registros {symbol, date, close} na tabela prices.
    Ignora conflitos de (symbol, date) para evitar duplicatas.
    Retorna a quantidade de registros inseridos com sucesso.
    """
    agora = datetime.now(timezone.utc).isoformat()
    inseridos = 0
    for r in registros:
        try:
            db.execute(
                """
                INSERT OR IGNORE INTO prices (symbol, date, close, created_at)
                VALUES (?, ?, ?, ?)
                """,
                [r["symbol"], r["date"], r["close"], agora],
            )
            inseridos += 1
        except RuntimeError as exc:
            logger.warning("Falha ao inserir preço %s/%s: %s", r["symbol"], r["date"], exc)
    return inseridos


def buscar_serie(symbol: str, dias: int = 365) -> list[dict]:
    """
    Retorna a série histórica de preços para o símbolo, ordenada por data crescente,
    limitada aos últimos `dias` registros.
    """
    return db.fetch_all(
        """
        SELECT date, close
        FROM prices
        WHERE symbol = ?
        ORDER BY date ASC
        LIMIT ?
        """,
        [symbol, dias],
    )


def buscar_ultima_serie(symbol: str) -> Optional[dict]:
    """Retorna o registro mais recente para o símbolo."""
    return db.fetch_one(
        "SELECT date, close FROM prices WHERE symbol = ? ORDER BY date DESC LIMIT 1",
        [symbol],
    )
