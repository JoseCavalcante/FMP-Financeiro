# FMP Financial CloudFlame

Plataforma de análise financeira construída com **FastAPI**, **Cloudflare D1**, **Redis** e **Chart.js**.

---

## Funcionalidades

- **Autenticação** com e-mail/senha (bcrypt + JWT via cookie)
- **Rate limiting** de login via Redis (5 tentativas / 15 min por IP e e-mail)
- **Painel Admin** para aprovação/rejeição de usuários
- **Dashboard** com gráficos de linha normalizados (base=100) usando Chart.js
- **Dados financeiros** da [Financial Modeling Prep](https://financialmodelingprep.com) persistidos no Cloudflare D1
- **Atualização diária** automática de preços (at most 1 chamada de API por dia por símbolo)

---

## Pré-requisitos

| Requisito | Versão |
|-----------|--------|
| Python | 3.11+ |
| Docker + Docker Compose | qualquer versão recente |
| Conta Cloudflare D1 | com banco criado |
| Chave FMP API | [financialmodelingprep.com](https://financialmodelingprep.com) |

---

## Configuração

### 1. Copiar o arquivo de variáveis de ambiente

```bash
cp .env.example .env
```

Edite `.env` e preencha:

```env
CF_ACCOUNT_ID=seu_account_id
CF_D1_DB_ID=id_do_banco_d1
CF_D1_TOKEN=token_de_acesso_d1
FMP_API_KEY=sua_chave_fmp
APP_ADMIN_MAIL=admin@admin.com
APP_ADMIN_PASS=senha_forte_aqui
SECRET_KEY=chave_jwt_aleatoria_longa
```

> **Como gerar SECRET_KEY:**
> ```bash
> python -c "import secrets; print(secrets.token_hex(32))"
> ```

> **Como obter o CF_D1_TOKEN:**
> No painel Cloudflare → My Profile → API Tokens → Create Token → permissão `D1 Edit`.

---

## Como rodar

### Opção 1 — Uvicorn local (desenvolvimento)

```bash
# Instalar dependências
pip install -r requirements.txt

# Usar .env local (garanta que o arquivo existe)
uvicorn app.main:app --reload --port 8000
```

Acesse: http://localhost:8000

### Opção 2 — Python direto

```bash
python app/main.py
```

### Opção 3 — Docker Compose (recomendado)

```bash
# Build e subida completa (app + redis)
docker-compose up --build

# Em segundo plano:
docker-compose up --build -d

# Ver logs:
docker-compose logs -f app
```

Acesse: http://localhost:8000

---

## Estrutura do Projeto

```
FMP_Financial_CloudFlame/
├── app/
│   ├── main.py                 # Ponto de entrada FastAPI
│   ├── config.py               # Configurações via pydantic-settings
│   ├── auth_utils.py           # bcrypt, JWT, extração de sessão
│   ├── d1_client.py            # Cliente REST para Cloudflare D1
│   ├── rate_limit.py           # Rate limiting via Redis
│   ├── repositories/
│   │   ├── users.py            # CRUD de usuários
│   │   └── prices.py           # CRUD de preços
│   ├── services/
│   │   └── prices.py           # Integração FMP + lógica de cache D1
│   ├── routers/
│   │   ├── auth.py             # /auth/register, /auth/login, /auth/logout
│   │   ├── admin.py            # /admin/*
│   │   └── dashboard.py        # /dashboard, /api/prices
│   ├── templates/
│   │   ├── base.html
│   │   ├── auth/
│   │   │   ├── login.html
│   │   │   └── register.html
│   │   ├── admin/
│   │   │   └── index.html
│   │   └── dashboard/
│   │       └── index.html
│   └── static/
│       ├── css/style.css
│       └── js/dashboard.js
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

---

## Sessão / Autenticação

A autenticação usa **JWT armazenado em cookie HTTP-only** (`fmp_session`).

- Em desenvolvimento (`APP_ENV=dev`): cookie sem flag `Secure` (funciona sem HTTPS).
- Em produção (`APP_ENV=prod`): cookie com flag `Secure` (exige HTTPS).
- Expiração padrão: **8 horas** (configurável em `config.py`).

---

## Símbolos Suportados

| Categoria | Símbolos |
|-----------|---------|
| Ações | AAPL, AMZN, MSFT, TSLA |
| Câmbio (FX) | EURUSD, GBPUSD, USDCAD |
| Criptomoedas | BTCUSD, ETHUSD, USDTUSD |

---

## Admin padrão

Na primeira inicialização, o sistema cria automaticamente o usuário admin definido nas variáveis:

- **E-mail**: `APP_ADMIN_MAIL` (padrão: `admin@admin.com`)
- **Senha**: `APP_ADMIN_PASS` (padrão: `admin123`)

> **Troque a senha no `.env` antes de subir em produção!**

---

## Rate Limiting

- **5 tentativas** de login em até **15 minutos** por IP ou e-mail.
- Em caso de bloqueio: mensagem amigável com tempo restante.
- Redis é o backend de estado (reinício do container limpa os contadores).

---

## Variáveis de Ambiente

| Variável | Descrição | Obrigatória |
|----------|-----------|-------------|
| `CF_ACCOUNT_ID` | ID da conta Cloudflare | ✅ |
| `CF_D1_DB_ID` | ID do banco D1 | ✅ |
| `CF_D1_TOKEN` | Token de acesso ao D1 | ✅ |
| `REDIS_URL` | URL do Redis | ✅ |
| `FMP_API_KEY` | Chave da API Financial Modeling Prep | ✅ |
| `APP_PORT` | Porta do Uvicorn (padrão: 8000) | ❌ |
| `APP_ENV` | `dev` ou `prod` (padrão: `dev`) | ❌ |
| `APP_ADMIN_MAIL` | E-mail do admin padrão | ❌ |
| `APP_ADMIN_PASS` | Senha do admin padrão | ❌ |
| `SECRET_KEY` | Chave para assinar JWTs | ✅ em prod |
