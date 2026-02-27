#!/usr/bin/env python
# scripts/reset_password.py
# Redefine a senha de um usuário pelo e-mail
#
# Uso:
#   python scripts/reset_password.py <email> <nova_senha>
#
# Exemplo:
#   python scripts/reset_password.py jcavalcante720@gmail.com nova123

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from app.d1_client import fetch_one, execute
import bcrypt


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def reset_password(email: str, nova_senha: str):
    if len(nova_senha) < 6:
        print("❌ A senha deve ter no mínimo 6 caracteres.")
        return

    usuario = fetch_one("SELECT id, email, is_admin FROM users WHERE email = ?", [email])
    if not usuario:
        print(f"❌ Usuário '{email}' não encontrado.")
        return

    novo_hash = hash_password(nova_senha)
    execute("UPDATE users SET password_hash = ? WHERE id = ?", [novo_hash, usuario["id"]])

    tipo = "ADMIN" if usuario.get("is_admin") else "user"
    print(f"\n✅ Senha atualizada com sucesso!")
    print(f"   ID     : {usuario['id']}")
    print(f"   E-mail : {email}")
    print(f"   Tipo   : {tipo}")
    print(f"   Hash   : {novo_hash[:30]}...\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Uso: python scripts/reset_password.py <email> <nova_senha>")
        sys.exit(1)

    reset_password(email=sys.argv[1], nova_senha=sys.argv[2])
