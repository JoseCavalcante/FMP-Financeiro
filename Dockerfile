# ─ Imagem base leve com Python 3.11 ─────────────────────────────────────────
FROM python:3.11-slim

# Variáveis de ambiente para não gerar arquivos .pyc e logs sem buffer
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Diretório de trabalho dentro do container
WORKDIR /workspace

# Instalar dependências do sistema necessárias para bcrypt
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Copiar apenas o requirements.txt primeiro (aproveitar cache de camadas)
COPY requirements.txt .

# Instalar pacotes Python
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copiar o restante do código-fonte
COPY . .

# Expor a porta padrão (substituível via APP_PORT)
EXPOSE 8000

# Comando de inicialização — usa APP_PORT com fallback 8000
CMD uvicorn app.main:app --host 0.0.0.0 --port ${APP_PORT:-8000}
