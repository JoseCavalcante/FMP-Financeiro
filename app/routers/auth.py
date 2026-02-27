# app/routers/auth.py
# Rotas de autenticação: registro, login e logout

import logging

from fastapi import APIRouter, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth_utils import (
    COOKIE_NAME,
    criar_token,
    hash_password,
    obter_usuario_atual,
    verify_password,
)
from app.config import get_settings
from app.rate_limit import checar_bloqueio, registrar_tentativa, resetar_tentativas
from app.repositories import users as users_repo

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])
templates = Jinja2Templates(directory="app/templates")


# ─ REGISTRO ──────────────────────────────────────────────────────────────────

@router.get("/register", response_class=HTMLResponse)
async def page_register(request: Request):
    """Página de cadastro de novo usuário."""
    usuario = obter_usuario_atual(request)
    if usuario:
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(
        "auth/register.html", {"request": request, "erro": None}
    )


@router.post("/register", response_class=HTMLResponse)
async def post_register(
    request: Request,
    email: str = Form(...),
    senha: str = Form(...),
    confirmacao: str = Form(...),
):
    """Processa o cadastro: valida, faz hash e salva no D1."""
    erro = None

    if senha != confirmacao:
        erro = "As senhas não coincidem."
    elif len(senha) < 6:
        erro = "A senha deve ter no mínimo 6 caracteres."
    else:
        phash = hash_password(senha)
        usuario = users_repo.criar_usuario(email=email, password_hash=phash)
        if usuario is None:
            erro = "E-mail já cadastrado."
        else:
            logger.info("Novo usuário cadastrado: %s", email)
            return templates.TemplateResponse(
                "auth/register.html",
                {
                    "request": request,
                    "erro": None,
                    "sucesso": "Cadastro realizado! Aguarde aprovação do administrador.",
                },
            )

    return templates.TemplateResponse(
        "auth/register.html", {"request": request, "erro": erro}
    )


# ─ LOGIN ─────────────────────────────────────────────────────────────────────

@router.get("/login", response_class=HTMLResponse)
async def page_login(request: Request):
    """Página de login."""
    usuario = obter_usuario_atual(request)
    if usuario:
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(
        "auth/login.html", {"request": request, "erro": None}
    )


@router.post("/login", response_class=HTMLResponse)
async def post_login(
    request: Request,
    response: Response,
    email: str = Form(...),
    senha: str = Form(...),
):
    """
    Processa o login com rate limiting por IP e e-mail.
    Define cookie JWT em caso de sucesso.
    """
    ip = request.client.host if request.client else "unknown"

    # 1. Verificar bloqueio por rate limit
    bloqueado, segundos = checar_bloqueio(ip=ip, email=email)
    if bloqueado:
        minutos = segundos // 60 + 1
        erro = (
            f"Muitas tentativas de login. "
            f"Tente novamente em {minutos} minuto(s)."
        )
        return templates.TemplateResponse(
            "auth/login.html", {"request": request, "erro": erro}
        )

    # 2. Buscar usuário
    usuario = users_repo.buscar_por_email(email)

    # 3. Validar senha
    if not usuario or not verify_password(senha, usuario["password_hash"]):
        registrar_tentativa(ip=ip, email=email)
        cfg = get_settings()
        tentativas_restantes = max(0, cfg.login_max_attempts - 1)
        erro = f"E-mail ou senha incorretos. ({tentativas_restantes} tentativas restantes)"
        return templates.TemplateResponse(
            "auth/login.html", {"request": request, "erro": erro}
        )

    # 4. Verificar aprovação (admin sempre entra)
    # Nota: D1 retorna is_admin e is_approved como int 0/1
    if not bool(usuario.get("is_admin", 0)) and not bool(usuario.get("is_approved", 0)):
        return templates.TemplateResponse(
            "auth/login.html",
            {
                "request": request,
                "erro": "Sua conta ainda não foi aprovada pelo administrador.",
            },
        )

    # 5. Login OK — resetar rate limit e criar token
    resetar_tentativas(ip=ip, email=email)
    token = criar_token({"sub": str(usuario["id"])})

    cfg = get_settings()
    redirect_to = "/admin/" if usuario["is_admin"] else "/dashboard"
    resp = RedirectResponse(redirect_to, status_code=302)
    resp.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=not cfg.is_dev,
        max_age=cfg.access_token_expire_minutes * 60,
    )
    logger.info("Login bem-sucedido: %s (admin=%s)", email, usuario["is_admin"])
    return resp


# ─ LOGOUT ────────────────────────────────────────────────────────────────────

@router.get("/logout")
async def logout():
    """Remove o cookie de sessão e redireciona para o login."""
    resp = RedirectResponse("/auth/login", status_code=302)
    resp.delete_cookie(COOKIE_NAME)
    return resp
