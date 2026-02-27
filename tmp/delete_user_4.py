import sys
import os

# Adiciona a raiz do projeto ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from app.d1_client import execute

def delete_user(user_id):
    sql = "DELETE FROM users WHERE id = ?"
    try:
        meta = execute(sql, [user_id])
        print(f"Usuário com ID {user_id} apagado com sucesso.")
        print(f"Meta: {meta}")
    except Exception as e:
        print(f"Erro ao apagar usuário: {e}")

if __name__ == "__main__":
    delete_user(4)
