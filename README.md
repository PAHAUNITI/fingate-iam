# AuthGate IAM · QA Lab

Курсовой проект по дисциплине **МДК.02.01 «Технология разработки программного обеспечения»** (специальность 09.02.07).  
**Тема 2:** *«Проектирование тестовых сценариев и тестовых наборов для модуля авторизации пользователей»*.

---

## О чём проект

1. **Надёжный модуль авторизации** (`backend/app/modules/auth`, `rbac`, `sessions`, `audit`, `users`):
   - Регистрация с обязательным согласием 152-ФЗ, парольной политикой (длина 8–64, 4 класса символов, словарь слабых паролей) и защитой от Mass Assignment (`extra='forbid'`).
   - Хеширование паролей алгоритмом **Argon2id**, сессионные **JWT + Refresh Token** строго в `HttpOnly; SameSite=Strict` cookies (без токенов в `localStorage`).
   - Защита от перебора (**Brute-Force Lockout**: 5 попыток → `423 Locked` на 300 с), CSRF Double-Submit Cookie, ротация Refresh-токенов с обнаружением повторного использования (`TOKEN_REUSE_DETECTED`), **2FA TOTP** с 8 одноразовыми recovery-кодами, отзыв сессий и неизменяемый журнал аудита (`REVOKE UPDATE, DELETE` на уровне PostgreSQL).
   - Ролевая матрица RBAC: **`Client`**, **`Operator`**, **`Compliance`**, **`Admin`** (13 гранулярных разрешений).
2. **Встроенный QA-полигон** (`backend/app/modules/qa` + вкладка `2. Тесты и покрытие`):
   - Отображает 5 точек интеграции модуля Auth, 6 сквозных сценариев (`TS-01..06`), 23 тест-кейса (`TC-AUTH-001..023`), 4 Data-Driven JSON-набора из `tests/datasets/` и живые метрики покрытия (`coverage`, `JUnit XML`, `Allure`).
   - Содержит интерактивный тестер политик пароля, матрицы RBAC и порогов Step-Up.
3. **Прикладная демонстрация интеграции («4. Пример: Банк и Крипто»):**
   - Наглядно показывает работу одного и того же модуля авторизации на банковских (`RUB / USD / EUR`, Step-Up от `50 000.00`) и криптовалютных (`USDT / BTC / ETH`, Step-Up от `500 USDT` / `0.25 ETH` / `0.01 BTC`) переводах с изоляцией объектов (`BOLA`), Step-Up подтверждением и разделением обязанностей (`Operator` ↔ `Compliance`).

---

## Технологический стек

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (Async), Alembic, Argon2id, PyJWT, PyOTP
- **База данных:** PostgreSQL 17 (схема в 3НФ, разграничение привилегий роли `fingate_app`)
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS v4, Lucide Icons
- **Тестирование и отчётность:** `PyTest`, `pytest-cov` (Branch Coverage), `Selenium WebDriver` (Microsoft Edge), `Allure`, `JUnit XML`, Postman v3 YAML (`postman/`)

---

## Быстрый старт (Windows)

```powershell
# 1. Инициализировать локальную PostgreSQL 17 и накатить миграции (fingate_iam + fingate_iam_test)
.\.venv\Scripts\python.exe scripts\bootstrap_db.py

# 2. Заполнить демо-аккаунты (Client, Operator, Compliance, Admin)
.\.venv\Scripts\python.exe scripts\seed_demo.py

# 3. Запустить единый сервер (FastAPI API + собранный React SPA)
.\start.ps1
```

После запуска откройте в браузере `http://127.0.0.1:8000`.  
Для демонстрации на защите в локальном `development`-режиме доступна **смена демо-ролей в 1 клик** прямо на экране входа и в верхней шапке (маршрут `/api/auth/demo-login` жёстко отключается в `production` с ответом `404`).

---

## Запуск автотестов, анализаторов и отчётов

```powershell
# Статический анализ Backend и Frontend
.\.venv\Scripts\ruff.exe check backend tests
.\.venv\Scripts\pyright.exe backend\app tests
cd frontend ; npm.cmd run typecheck ; npm.cmd run lint ; npm.cmd run build ; cd ..

# Полный прогон PyTest (Unit + Integration + Security + Selenium Edge E2E) с JUnit XML, Coverage и Allure
.\.venv\Scripts\pytest.exe -v --junitxml=reports/junit.xml --clean-alluredir --alluredir=reports/allure-results --cov=backend/app --cov-branch --cov-report=term-missing --cov-report=html:reports/coverage-html
.\tools\allure\allure-2.46.2\bin\allure.bat generate reports/allure-results --clean -o reports/allure-report
```

Текущие показатели после финальной сборки: **82 / 82 автотестов пройдены (`56` Unit, `21` Integration/Security, `5` Selenium Edge E2E)**, ветвевое покрытие кода: **94.19%**.

---

## Документация проекта

- Требования к модулю: [`docs/qa/requirements.md`](docs/qa/requirements.md)
- Архитектура и точки интеграции: [`docs/architecture/architecture-spec.md`](docs/architecture/architecture-spec.md)
- Контракт REST API и OpenAPI: [`docs/architecture/api-contract.md`](docs/architecture/api-contract.md), [`docs/architecture/openapi.json`](docs/architecture/openapi.json)
- Методика тест-дизайна, сценарии, кейсы, датасеты и RTM: [`docs/qa/`](docs/qa/)
- Протокол тестирования и реестр дефектов: [`docs/qa/test-protocol-and-defects.md`](docs/qa/test-protocol-and-defects.md)
- Ручной чек-лист: [`docs/qa/manual-checklist.md`](docs/qa/manual-checklist.md)
