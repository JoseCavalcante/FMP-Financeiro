# app/services/prices.py
# Serviço responsável por buscar preços da API FMP e persistir no D1

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from threading import Lock

import requests

from app.config import get_settings
from app.repositories import prices as prices_repo

logger = logging.getLogger(__name__)

# ─ Cache in-memory diário para séries históricas ──────────────────────────────
# Formato da chave: (symbol, dias, "YYYY-MM-DD")
# O cache invalida automaticamente no próximo dia (nova data = nova key)
_cache: dict[tuple, list[dict]] = {}
_cache_lock = Lock()

# ─ Símbolos suportados ────────────────────────────────────────────────────────
SYMBOLS_ACOES = ["AAPL", "AMZN", "MSFT", "TSLA"]
SYMBOLS_FX    = ["EURUSD", "GBPUSD", "USDCAD"]
SYMBOLS_CRIPTO = ["BTCUSD", "ETHUSD", "USDTUSD"]
TODOS_SYMBOLS  = SYMBOLS_ACOES + SYMBOLS_FX + SYMBOLS_CRIPTO

FMP_BASE = "https://financialmodelingprep.com/stable/historical-price-eod/full"


def _hoje() -> str:
    """Retorna a data de hoje em formato ISO (YYYY-MM-DD)."""
    return date.today().isoformat()


def _buscar_fmp(symbol: str, days: int = 365) -> list[dict]:
    """
    Chama a API da Financial Modeling Prep e retorna lista de {symbol, date, close}.
    Lança RuntimeError em caso de falha.
    """
    cfg = get_settings()
    api_key = cfg.fmp_api_key

    if not api_key:
        raise RuntimeError("FMP_API_KEY não configurada.")

    try:
        resp = requests.get(
            FMP_BASE,
            params={"symbol": symbol, "timeseries": days, "apikey": api_key},
            timeout=30,
        )
        resp.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise RuntimeError(f"Falha ao chamar FMP para {symbol}: {exc}") from exc

    js = resp.json()
    # A resposta pode ser lista direta ou dicionário com "historical"
    hist = js if isinstance(js, list) else js.get("historical", [])

    resultado = []
    for item in hist:
        dt = item.get("date")
        close = item.get("close")
        if dt is None or close is None:
            continue
        resultado.append({"symbol": symbol, "date": str(dt), "close": float(close)})

    logger.info("FMP retornou %d pontos para %s.", len(resultado), symbol)
    return resultado


def _precisa_atualizar(symbol: str) -> bool:
    """
    Verifica se os dados do símbolo precisam ser atualizados.
    Regra: atualiza se a última data gravada for anterior a hoje.
    """
    ultima = prices_repo.ultima_data_gravada(symbol)
    if ultima is None:
        return True  # Sem dados: sempre precisa buscar
    return ultima < _hoje()


def obter_serie(symbol: str, dias: int = 365) -> list[dict]:
    """
    Retorna a série histórica normalizada (base=100) para o símbolo.

    Lógica:
    1. Verifica se há dados atualizados no D1.
    2. Se não houver, busca da API FMP e persiste.
    3. Busca a série do D1 e normaliza.

    Returns:
        Lista de {"date": str, "close": float, "normalizado": float}
    """
    if symbol not in TODOS_SYMBOLS:
        raise ValueError(f"Símbolo '{symbol}' não suportado.")

    # Atualizar dados se necessário (máximo 1 vez por dia)
    if _precisa_atualizar(symbol):
        logger.info("Atualizando dados para %s...", symbol)
        try:
            dados = _buscar_fmp(symbol, dias)
            if dados:
                inserted = prices_repo.inserir_precos(dados)
                logger.info("%d registros inseridos para %s.", inserted, symbol)
        except RuntimeError as exc:
            logger.error("Erro ao atualizar %s: %s", symbol, exc)
            # Continua com dados possivelmente desatualizados

    # Buscar série do D1
    serie = prices_repo.buscar_serie(symbol, dias)

    if not serie:
        return []

    # Normalizar: base 100 no primeiro ponto válido
    primeiro_close = serie[0]["close"]
    if primeiro_close == 0:
        return []

    return [
        {
            "date": row["date"],
            "close": row["close"],
            "normalizado": round((row["close"] / primeiro_close) * 100, 4),
        }
        for row in serie
    ]


def obter_series_multiplas(symbols: list[str], dias: int = 365) -> dict[str, list[dict]]:
    """
    Retorna séries normalizadas para múltiplos símbolos em PARALELO.
    Usa ThreadPoolExecutor para buscar todos os símbolos simultaneamente,
    reduzindo o tempo de N*T para ~T (tempo de um único símbolo).
    """
    resultado: dict[str, list[dict]] = {}
    max_workers = min(len(symbols), 5)  # até 5 símbolos em paralelo

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submeter todas as tarefas de uma vez
        future_para_sym = {
            executor.submit(obter_serie, sym, dias): sym
            for sym in symbols
        }
        for future in as_completed(future_para_sym):
            sym = future_para_sym[future]
            try:
                resultado[sym] = future.result()
            except Exception as exc:
                logger.warning("Falha ao obter série de %s: %s", sym, exc)
                resultado[sym] = []

    # Reordenar para manter a mesma ordem da lista de entrada
    return {sym: resultado.get(sym, []) for sym in symbols}
