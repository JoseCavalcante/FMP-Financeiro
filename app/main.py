# app/main.py

import sys
import os
import time
import json


current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# ─ Importações do framework e módulos da aplicação ───────────────────────────
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_settings
from app.d1_client import init_db
from app.auth_utils import hash_password
from app.repositories import users as users_repo
from app.routers import auth, admin, dashboard

# ─ Configuração de logging ────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ─ Lifespan: inicialização e finalização da aplicação ────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Executado na inicialização (antes de receber requisições) e 
    no encerramento da aplicação.
    """
    cfg = get_settings()
    logger.info("=" * 60)
    logger.info("FMP Financial CloudFlame iniciando... (ENV=%s)", cfg.app_env)
    logger.info("=" * 60)

    # 1. Inicializar tabelas no D1
    try:
        init_db()
    except Exception as exc:
        logger.error("Falha ao inicializar D1 (aplicação continuará): %s", exc)

    # 2. Garantir usuário admin padrão no D1
    # Só atualiza o hash se estiver no formato passlib legado ($bcrypt-sha256)
    # — evita uma chamada D1 desnecessária a cada restart
    try:
        existing = users_repo.buscar_por_email(cfg.app_admin_mail)
        phash_atual = existing["password_hash"] if existing else ""
        precisa_atualizar = (
            not existing
            or not phash_atual.startswith("$2b$")   # formato passlib legado
        )
        if not existing:
            phash = hash_password(cfg.app_admin_pass)
            users_repo.criar_usuario(
                email=cfg.app_admin_mail,
                password_hash=phash,
                is_admin=True,
                is_approved=True,
            )
            logger.info("Usuário admin criado: %s", cfg.app_admin_mail)
        elif precisa_atualizar:
            phash = hash_password(cfg.app_admin_pass)
            users_repo.atualizar_senha(existing["id"], phash)
            logger.info("Hash do admin migrado para bcrypt nativo: %s", cfg.app_admin_mail)
        else:
            logger.info("Admin OK (sem atualização necessária): %s", cfg.app_admin_mail)
    except Exception as exc:
        logger.error("Falha ao garantir admin (aplicação continuará): %s", exc)

    logger.info("Aplicação pronta para receber requisições.")
    yield
    logger.info("Encerrando FMP Financial CloudFlame.")


# ─ Criação da instância FastAPI ───────────────────────────────────────────────
cfg = get_settings()

app = FastAPI(
    title="FMP Financial CloudFlame",
    description=(
        "Plataforma de análise financeira com dados da Financial Modeling Prep, "
        "persistência em Cloudflare D1 e rate limiting via Redis."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if cfg.is_dev else None,
    redoc_url="/redoc" if cfg.is_dev else None,
)

# ─ Arquivos estáticos ─────────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# ─ Registro de routers ───────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(dashboard.router)

# ─ Middleware de log de requisições ──────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Registra tempo de resposta de cada requisição."""
    inicio = time.time()
    response = await call_next(request)
    duracao = round((time.time() - inicio) * 1000, 1)
    logger.info(
        "%s %s → %d [%sms]",
        request.method,
        request.url.path,
        response.status_code,
        duracao,
    )
    return response


# ─ Ponto de entrada direto (python app/main.py) ───────────────────────────────
if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("APP_PORT", "8000"))
    reload = os.getenv("APP_ENV", "dev").lower() == "dev"

    logger.info("Iniciando Uvicorn na porta %d (reload=%s)...", port, reload)
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        reload=reload,
        log_level="info",
    )
