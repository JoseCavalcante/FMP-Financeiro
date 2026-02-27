# app/config.py
# Configurações centralizadas via variáveis de ambiente

import os
import secrets
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Configurações da aplicação carregadas de variáveis de ambiente ou arquivo .env.
    Valores com `default` são apenas fallbacks para desenvolvimento.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Cloudflare D1 ────────────────────────────────────────────────────────
    cf_account_id: str = ""
    cf_d1_db_id: str = ""
    cf_d1_token: str = ""

    # ── Redis ────────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"

    # ── Financial Modeling Prep ──────────────────────────────────────────────
    fmp_api_key: str = ""

    # ── Aplicação ────────────────────────────────────────────────────────────
    app_port: int = 8000
    app_env: str = "dev"

    # ── Admin padrão ─────────────────────────────────────────────────────────
    app_admin_mail: str = "admin@admin.com"
    app_admin_pass: str = "admin123"

    # ── JWT / Segurança ──────────────────────────────────────────────────────
    secret_key: str = secrets.token_hex(32)
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 8  # 8 horas

    # ── Rate Limit de Login ──────────────────────────────────────────────────
    login_max_attempts: int = 5
    login_window_seconds: int = 900  # 15 minutos

    @property
    def is_dev(self) -> bool:
        return self.app_env.lower() == "dev"


@lru_cache
def get_settings() -> Settings:
    """
    Retorna instância única (singleton) das configurações.
    O `lru_cache` garante que o .env seja lido apenas uma vez.
    """
    return Settings()
