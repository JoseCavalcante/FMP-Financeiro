#!/usr/bin/env python
# scripts/list_users.py
# Script utilitário para listar usuários cadastrados no Cloudflare D1
#
# Uso:
#   .\venv\Scripts\python scripts/list_users.py
#   .\venv\Scripts\python scripts/list_users.py --pendentes

import sys
import os
import argparse

# Adicionar raiz do projeto ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from app.d1_client import fetch_all


def listar_usuarios(apenas_pendentes: bool = False):
    if apenas_pendentes:
        sql = "SELECT id, email, password_hash, is_admin, is_approved, created_at FROM users WHERE is_approved = 0 AND is_admin = 0 ORDER BY id"
        titulo = "USUÁRIOS PENDENTES DE APROVAÇÃO"
    else:
        sql = "SELECT id, email, password_hash, is_admin, is_approved, created_at FROM users ORDER BY id"
        titulo = "TODOS OS USUÁRIOS"

    print(f"\n{'='*80}")
    print(f"  {titulo}")
    print(f"{'='*80}")

    rows = fetch_all(sql)

    if not rows:
        print("  Nenhum usuário encontrado.")
        print(f"{'='*80}\n")
        return

    for u in rows:
        uid    = u.get("id", "?")
        email  = u.get("email", "?")
        tipo   = "ADMIN" if u.get("is_admin") else "user"
        status = "aprovado" if u.get("is_approved") else "pendente"
        criado = str(u.get("created_at", "—"))[:19]
        phash  = u.get("password_hash", "—")

        if u.get("is_admin"):
            cor = "\033[95m"
        elif not u.get("is_approved"):
            cor = "\033[93m"
        else:
            cor = "\033[92m"
        reset = "\033[0m"

        print(f"\n  {cor}ID      : {uid}")
        print(f"  E-mail  : {email}")
        print(f"  Tipo    : {tipo}  |  Status: {status}  |  Criado: {criado}")
        print(f"  Senha   : {phash}{reset}")
        print(f"  {'-'*76}")

    print(f"\n  Total: {len(rows)} usuário(s)\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Lista usuários do Cloudflare D1")
    parser.add_argument("--pendentes", action="store_true", help="Mostrar apenas usuários pendentes")
    args = parser.parse_args()
    listar_usuarios(apenas_pendentes=args.pendentes)
