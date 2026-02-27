# app/auth_utils.py
# Utilitários de autenticação: hash de senha, JWT e extração de usuário da sessão
#
# NOTA: passlib 1.7.4 é incompatível com bcrypt >= 4.0.0.
# Usamos bcrypt diretamente para evitar a incompatibilidade.

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt
from fastapi import Request

from app.config import get_settings
from app.repositories import users as users_repo

logger = logging.getLogger(__name__)

# ─ Funções de hash de senha (bcrypt nativo, sem passlib) ─────────────────────

def hash_password(password: str) -> str:
    """
    Gera o hash bcrypt da senha.
    Usa bcrypt diretamente (compatível com bcrypt >= 4.0).
    """
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=10)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """
    Verifica se a senha corresponde ao hash bcrypt.
    Compatível com bcrypt >= 4.0.
    """
    try:
        password_bytes = password.encode("utf-8")
        hashed_bytes = hashed.encode("utf-8") if isinstance(hashed, str) else hashed
        return bcrypt.checkpw(password_bytes, hashed_bytes)
    except Exception as exc:
        logger.warning("Erro ao verificar senha: %s", exc)
        return False


# ─ JWT ────────────────────────────────────────────────────────────────────────

def criar_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Cria um token JWT assinado com a SECRET_KEY.
    O payload inclui o campo `exp` (expiração).
    """
    cfg = get_settings()
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=cfg.access_token_expire_minutes)
    )
    to_encode["exp"] = expire
    return jwt.encode(to_encode, cfg.secret_key, algorithm=cfg.algorithm)


def decodificar_token(token: str) -> Optional[dict]:
    """
    Decodifica e valida um JWT.
    Retorna None se inválido ou expirado.
    """
    cfg = get_settings()
    try:
        payload = jwt.decode(token, cfg.secret_key, algorithms=[cfg.algorithm])
        return payload
    except JWTError as exc:
        logger.debug("Token inválido: %s", exc)
        return None


# ─ Sessão via cookie ─────────────────────────────────────────────────────────

COOKIE_NAME = "fmp_session"


def obter_usuario_atual(request: Request) -> Optional[dict]:
    """
    Extrai o usuário autenticado a partir do cookie de sessão JWT.
    Retorna o dicionário do usuário ou None se não autenticado.
    """
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    payload = decodificar_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    try:
        usuario = users_repo.buscar_por_id(int(user_id))
        return usuario
    except Exception as exc:
        logger.warning("Erro ao buscar usuário do token: %s", exc)
        return None
