# Локальные правила проекта: FinGate IAM (Курсовая ТРПО Тема 2)

## Стек и команды
- **Стек:** Python 3.12 + FastAPI + SQLAlchemy 2.0 (asyncpg) + Alembic + PostgreSQL 17 + React/TS (Vite + Tailwind) + PyTest + Selenium (Edge) + Allure.
- **Python venv:** `.venv\Scripts\python.exe`
- **БД (PostgreSQL 17):** локальный кластер в `pgdata/` через `tools\pgsql\bin\pg_ctl.exe`, порт `5432`, БД `fingate_iam` и `fingate_iam_test`.
- **Запуск (prod-like single origin):** `uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000` (`http://127.0.0.1:8000`).
- **Запуск (dev UI):** `npm --prefix frontend run dev` (`http://127.0.0.1:5173`).
- **Линт и типы:** `.venv\Scripts\ruff.exe check backend tests`, `.venv\Scripts\pyright.exe`, `npm --prefix frontend run typecheck`, `npm --prefix frontend run lint`.
- **Тесты и покрытие:** `.venv\Scripts\pytest.exe --cov=backend/app --cov-branch --cov-report=term-missing`.

## Контракт и структура (SSOT)
- Точки входа: `backend/app/main.py` и `frontend/src/main.tsx`.
- Архитектура: Vertical Slice (`backend/app/modules/{auth,users,rbac,sessions,audit,operations}`) + Ports & Adapters (`backend/app/ports/`).
- Контракты API: `postman/` и OpenAPI схема (`docs/architecture/openapi.json`).

## Специфичные ограничения проекта
- Пароли — только Argon2id; токены сессий — только в `HttpOnly; SameSite` cookies (запрет `localStorage`/`sessionStorage`), плюс `X-CSRF-Token`.
- Никогда не коммитить и не логировать `.env`, секреты, пароли, токены, TOTP-секреты.
- После правок UI проверять `http://127.0.0.1:8000` (или `:5173`) через `browser`-субагента (`flash`) на `1440x900` и `390x844`.
