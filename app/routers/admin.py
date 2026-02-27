# app/routers/admin.py
# Painel administrativo: aprovação/rejeição de usuários

import logging

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth_utils import obter_usuario_atual
from app.repositories import users as users_repo

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])
templates = Jinja2Templates(directory="app/templates")


def _exigir_admin(request: Request):
    """Retorna o usuário admin ou redireciona para login.
    Nota: D1 retorna is_admin como inteiro 0/1, não bool Python.
    """
    usuario = obter_usuario_atual(request)
    if not usuario:
        return None, RedirectResponse("/auth/login", status_code=302)
    # Conversão explícita int→bool pois D1 retorna 0/1
    if not bool(usuario.get("is_admin", 0)):
        return None, RedirectResponse("/dashboard", status_code=302)
    return usuario, None


# ─ Painel principal ───────────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse)
async def painel_admin(request: Request):
    """Página principal do painel administrativo."""
    usuario, redir = _exigir_admin(request)
    if redir:
        return redir

    pendentes = users_repo.listar_pendentes()
    todos = users_repo.listar_todos()

    return templates.TemplateResponse(
        "admin/index.html",
        {
            "request": request,
            "usuario": usuario,
            "pendentes": pendentes,
            "todos": todos,
            "mensagem": request.query_params.get("msg"),
        },
    )


# ─ Aprovar usuário ────────────────────────────────────────────────────────────

@router.post("/aprovar/{user_id}")
async def aprovar(request: Request, user_id: int):
    """Aprova um usuário pendente."""
    _, redir = _exigir_admin(request)
    if redir:
        return redir

    users_repo.aprovar_usuario(user_id)
    logger.info("Usuário %d aprovado.", user_id)
    return RedirectResponse("/admin/?msg=Usuário+aprovado+com+sucesso", status_code=303)


# ─ Rejeitar / remover usuário ─────────────────────────────────────────────────

@router.post("/rejeitar/{user_id}")
async def rejeitar(request: Request, user_id: int):
    """Remove um usuário não-admin (rejeição)."""
    _, redir = _exigir_admin(request)
    if redir:
        return redir

    users_repo.rejeitar_usuario(user_id)
    logger.info("Usuário %d rejeitado/removido.", user_id)
    return RedirectResponse("/admin/?msg=Usuário+removido", status_code=303)
