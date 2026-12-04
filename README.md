# AuditFlow AI
pruébalo tu mismo: https://auditflow-ai-one.vercel.app
Copiloto de auditoría y extracción financiera: sube facturas (PDF o imágenes), extrae datos estructurados con IA, detecta duplicados y anomalías tributarias, y visualiza métricas con exportación a CSV/Excel.

> **Estado:** MVP funcional — extracción con IA (o modo Demo sin clave), auditoría de duplicados y anomalías, dashboard, y autenticación JWT con datos aislados por usuario. La pantalla de acceso (`/login`) incluye un botón de modo Demo que entra sin registro.

## Stack

- **Frontend:** Next.js 15 (App Router), TypeScript, Tailwind CSS
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy (async)
- **Base de datos:** PostgreSQL
- **IA / OCR:** Anthropic Claude API (con modo Demo si no hay clave)
- **Infraestructura:** Docker + Docker Compose

## Puesta en marcha con Docker

```bash
cp .env.example .env      # y edita JWT_SECRET (y ANTHROPIC_API_KEY si la tienes)
docker compose up --build
```

| Servicio | URL |
| --- | --- |
| Frontend | http://localhost:3000 |
| Backend (health) | http://localhost:8000/health |
| Backend (docs) | http://localhost:8000/docs |
| PostgreSQL | localhost:5432 |

## Desarrollo local sin Docker

**Backend** (requiere `DATABASE_URL` y `JWT_SECRET` en `.env`):

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
pytest
```

**Frontend:**

```bash
cd frontend
npm install
npm run dev
```

## Estructura

```
backend/
  app/
    api/v1/      # Endpoints (auth, invoices, analytics)
    core/        # Config, seguridad, conexión DB
    models/      # Modelos SQLAlchemy
    schemas/     # Esquemas Pydantic
    services/    # Lógica de negocio
    main.py
  tests/         # Pytest
frontend/
  src/
    app/         # Rutas Next.js
    components/  # Componentes UI
    lib/         # Cliente API y utilidades
docker-compose.yml
.env.example
```

## Variables de entorno

Todas están documentadas en [.env.example](.env.example). Las imprescindibles son `DATABASE_URL`, `JWT_SECRET` y, opcionalmente, `ANTHROPIC_API_KEY`.
