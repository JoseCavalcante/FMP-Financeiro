# app/routers/dashboard.py
# Painel do usuário + endpoints JSON para gráficos

import asyncio
import logging
from functools import partial

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth_utils import obter_usuario_atual
from app.services.prices import TODOS_SYMBOLS, SYMBOLS_ACOES, SYMBOLS_FX, SYMBOLS_CRIPTO, obter_serie, obter_series_multiplas

logger = logging.getLogger(__name__)

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="app/templates")


def _exigir_usuario_aprovado(request: Request):
    """Retorna (usuario, None) ou (None, redirect).
    Nota: D1 retorna is_approved e is_admin como inteiros 0/1.
    """
    usuario = obter_usuario_atual(request)
    if not usuario:
        return None, RedirectResponse("/auth/login", status_code=302)
    # Converter valores D1 (int 0/1) para bool explicitamente
    is_admin = bool(usuario.get("is_admin", 0))
    is_approved = bool(usuario.get("is_approved", 0))
    if not is_approved and not is_admin:
        return None, RedirectResponse(
            "/auth/login?msg=aguardando_aprovacao", status_code=302
        )
    return usuario, None


# ─ Painel principal ───────────────────────────────────────────────────────────

@router.get("/dashboard", response_class=HTMLResponse)
async def pagina_dashboard(request: Request):
    """Renderiza o dashboard do usuário."""
    usuario, redir = _exigir_usuario_aprovado(request)
    if redir:
        return redir

    return templates.TemplateResponse(
        "dashboard/index.html",
        {
            "request": request,
            "usuario": usuario,
            "symbols_acoes": SYMBOLS_ACOES,
            "symbols_fx": SYMBOLS_FX,
            "symbols_cripto": SYMBOLS_CRIPTO,
            "todos_symbols": TODOS_SYMBOLS,
        },
    )


# ─ API JSON: série de um único símbolo ────────────────────────────────────────

@router.get("/api/prices")
async def api_precos(request: Request, symbol: str, dias: int = 365):
    """
    Endpoint JSON para obter a série de preços normalizada (base=100).
    Exemplo: GET /api/prices?symbol=AAPL&dias=365
    """
    usuario, redir = _exigir_usuario_aprovado(request)
    if redir:
        return JSONResponse({"erro": "Não autorizado"}, status_code=401)

    if symbol not in TODOS_SYMBOLS:
        return JSONResponse({"erro": f"Símbolo '{symbol}' não suportado."}, status_code=400)

    try:
        loop = asyncio.get_event_loop()
        serie = await loop.run_in_executor(None, partial(obter_serie, symbol, dias))
        return JSONResponse({"symbol": symbol, "serie": serie})
    except Exception as exc:
        logger.error("Erro ao obter série de %s: %s", symbol, exc)
        return JSONResponse({"erro": str(exc)}, status_code=500)


# ─ API JSON: múltiplos símbolos ───────────────────────────────────────────────

@router.get("/api/prices/multi")
async def api_precos_multi(request: Request, symbols: str, dias: int = 365):
    """
    Endpoint JSON para comparação entre múltiplos símbolos.
    Exemplo: GET /api/prices/multi?symbols=AAPL,MSFT,TSLA&dias=365
    """
    usuario, redir = _exigir_usuario_aprovado(request)
    if redir:
        return JSONResponse({"erro": "Não autorizado"}, status_code=401)

    lista = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    invalidos = [s for s in lista if s not in TODOS_SYMBOLS]
    if invalidos:
        return JSONResponse(
            {"erro": f"Símbolos não suportados: {', '.join(invalidos)}"}, status_code=400
        )

    try:
        loop = asyncio.get_event_loop()
        series = await loop.run_in_executor(
            None, partial(obter_series_multiplas, lista, dias)
        )
        return JSONResponse({"series": series})
    except Exception as exc:
        logger.error("Erro ao obter séries múltiplas: %s", exc)
        return JSONResponse({"erro": str(exc)}, status_code=500)


# ─ Rota raiz: redireciona para dashboard ou login ─────────────────────────────

@router.get("/", response_class=HTMLResponse)
async def raiz(request: Request):
    """Redireciona para o dashboard se logado, senão para o login."""
    usuario = obter_usuario_atual(request)
    if usuario:
        if usuario.get("is_admin"):
            return RedirectResponse("/admin/", status_code=302)
        return RedirectResponse("/dashboard", status_code=302)
    return RedirectResponse("/auth/login", status_code=302)
