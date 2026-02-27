# app/rate_limit.py
# Rate limiting de login usando Redis
# Limita tentativas por IP e por e-mail separadamente

import logging
import time

import redis as redis_lib

from app.config import get_settings

logger = logging.getLogger(__name__)


def _get_redis() -> redis_lib.Redis:
    """Cria e retorna um cliente Redis a partir da URL configurada."""
    cfg = get_settings()
    return redis_lib.from_url(cfg.redis_url, decode_responses=True)


def _make_key(prefix: str, identifier: str) -> str:
    """Monta a chave Redis para rate limiting."""
    return f"rate_limit:{prefix}:{identifier}"


def registrar_tentativa(ip: str, email: str) -> None:
    """
    Registra uma tentativa de login malsucedida para o IP e e-mail fornecidos.
    Usa INCR com EXPIRE para implementar janela deslizante simples.
    """
    cfg = get_settings()
    r = _get_redis()
    janela = cfg.login_window_seconds

    for key in [_make_key("ip", ip), _make_key("email", email)]:
        try:
            pipe = r.pipeline()
            pipe.incr(key)
            pipe.expire(key, janela)
            pipe.execute()
        except redis_lib.RedisError as exc:
            # Não bloquear o login se o Redis estiver indisponível
            logger.warning("Redis indisponível ao registrar tentativa: %s", exc)


def checar_bloqueio(ip: str, email: str) -> tuple[bool, int]:
    """
    Verifica se o IP ou e-mail estão bloqueados por excesso de tentativas.

    Returns:
        (bloqueado: bool, segundos_restantes: int)
        Se `bloqueado` for True, `segundos_restantes` indica quanto tempo falta.
    """
    cfg = get_settings()
    r = _get_redis()
    max_tentativas = cfg.login_max_attempts

    for prefix, identifier in [("ip", ip), ("email", email)]:
        key = _make_key(prefix, identifier)
        try:
            valor = r.get(key)
            tentativas = int(valor) if valor else 0
            if tentativas >= max_tentativas:
                ttl = r.ttl(key)
                segundos = max(ttl, 0)
                logger.warning(
                    "Acesso bloqueado para %s=%s (%d tentativas, %ds restantes)",
                    prefix, identifier, tentativas, segundos,
                )
                return True, segundos
        except redis_lib.RedisError as exc:
            # Em caso de falha do Redis, permite o acesso (fail-open)
            logger.warning("Redis indisponível ao checar bloqueio: %s", exc)

    return False, 0


def resetar_tentativas(ip: str, email: str) -> None:
    """
    Remove os contadores de tentativas após login bem-sucedido.
    """
    r = _get_redis()
    keys = [_make_key("ip", ip), _make_key("email", email)]
    try:
        r.delete(*keys)
    except redis_lib.RedisError as exc:
        logger.warning("Redis indisponível ao resetar tentativas: %s", exc)


def tempo_restante(ip: str, email: str) -> int:
    """
    Retorna o tempo restante de bloqueio em segundos (0 se não bloqueado).
    """
    _, segundos = checar_bloqueio(ip, email)
    return segundos
