# Proyecto: AuditFlow AI — Copiloto de Auditoría y Extracción Financiera

## Objetivo del Sistema
Plataforma SaaS Full-Stack donde empresas y freelancers suben facturas (PDF o imágenes), extraen automáticamente datos estructurados mediante IA, detectan gastos duplicados o anomalías tributarias, y visualizan métricas financieras con exportación a CSV/Excel.

## Stack Tecnológico (Estándar de Producción)
- **Frontend:** Next.js 15 (App Router), TypeScript, Tailwind CSS, Shadcn/ui, Lucide Icons, Recharts.
- **Backend:** Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy (Async).
- **Base de Datos:** PostgreSQL (Neon/Supabase en la nube para portabilidad entre PCs).
- **IA / OCR:** Anthropic Claude API (Structured Outputs / JSON estricto) con fallback a modo Demo con datos precargados.
- **Infraestructura:** Docker y `docker-compose.yml` para despliegue reproducible.

## Arquitectura de Carpetas
/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # Endpoints (auth, invoices, analytics)
│   │   ├── core/            # Config, seguridad, conexión DB
│   │   ├── models/          # Modelos SQLAlchemy
│   │   ├── schemas/         # Esquemas Pydantic (validación estricta)
│   │   ├── services/        # Lógica de negocio (ai_extractor.py, anomaly_detector.py)
│   │   └── main.py
│   ├── tests/               # Pruebas unitarias con Pytest
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/             # Rutas Next.js (dashboard, upload, invoices)
│   │   ├── components/      # Componentes UI reutilizables
│   │   └── lib/             # Cliente API y utilidades
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── .env.example
└── README.md

## Reglas de Desarrollo
1. **Calidad de Producción:** Código tipado estrictamente (TypeScript en frontend, type hints + Pydantic en backend).
2. **Seguridad:** Nunca hardcodear API Keys; usar siempre variables de entorno (`.env`) y mantener `.env.example` actualizado.
3. **Commits Atómicos:** Cada módulo terminado debe quedar listo para hacer commits limpios siguiendo Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`).
4. **Portabilidad:** Todo debe funcionar levantando el backend y frontend con comandos claros documentados en `README.md`.
