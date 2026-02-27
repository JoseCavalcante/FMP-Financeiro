# app/repositories/users.py
# Operações de banco de dados para a tabela `users`

import logging
from datetime import datetime, timezone
from typing import Optional

from app import d1_client as db

logger = logging.getLogger(__name__)


def criar_usuario(
    email: str,
    password_hash: str,
    is_admin: bool = False,
    is_approved: bool = False,
) -> Optional[dict]:
    """
    Insere um novo usuário no banco D1.
    Retorna o usuário recém-criado ou None em caso de e-mail duplicado.
    """
    agora = datetime.now(timezone.utc).isoformat()
    try:
        db.execute(
            """
            INSERT INTO users (email, password_hash, is_admin, is_approved, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            [email, password_hash, int(is_admin), int(is_approved), agora],
        )
        return buscar_por_email(email)
    except RuntimeError as exc:
        if "UNIQUE constraint failed" in str(exc):
            return None
        raise


def buscar_por_email(email: str) -> Optional[dict]:
    """Busca um usuário pelo e-mail. Retorna None se não encontrado."""
    return db.fetch_one(
        "SELECT * FROM users WHERE email = ?",
        [email],
    )


def buscar_por_id(user_id: int) -> Optional[dict]:
    """Busca um usuário pelo ID. Retorna None se não encontrado."""
    return db.fetch_one(
        "SELECT * FROM users WHERE id = ?",
        [user_id],
    )


def listar_pendentes() -> list[dict]:
    """Retorna todos os usuários com `is_approved = 0` e que não são admin."""
    return db.fetch_all(
        "SELECT id, email, is_admin, is_approved, created_at FROM users WHERE is_approved = 0 AND is_admin = 0 ORDER BY created_at DESC"
    )


def listar_todos() -> list[dict]:
    """Retorna todos os usuários (excluindo o campo de hash de senha)."""
    return db.fetch_all(
        "SELECT id, email, is_admin, is_approved, created_at FROM users ORDER BY created_at DESC"
    )


def aprovar_usuario(user_id: int) -> None:
    """Aprova um usuário definindo `is_approved = 1`."""
    db.execute(
        "UPDATE users SET is_approved = 1 WHERE id = ?",
        [user_id],
    )


def rejeitar_usuario(user_id: int) -> None:
    """Remove um usuário do banco (rejeição = exclusão)."""
    db.execute(
        "DELETE FROM users WHERE id = ? AND is_admin = 0",
        [user_id],
    )


def atualizar_senha(user_id: int, novo_hash: str) -> None:
    """Atualiza o hash de senha de um usuário."""
    db.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        [novo_hash, user_id],
    )
