# Протокол тестирования и реестр дефектов — «FinGate IAM»

## 1. Сводный протокол автоматизированного тестирования

- **Дата финального прогона:** 2026-12-24
- **Окружение:** Windows (Python 3.12.10, PostgreSQL 17.12, Node.js 26.15.1 / React 18 / TypeScript, Microsoft Edge + Selenium, Allure 2.46.2)
- **Команда запуска:** `pytest -v --junitxml=reports/junit.xml --clean-alluredir --alluredir=reports/allure-results --cov=backend/app --cov-branch --cov-report=term-missing --cov-report=html:reports/coverage-html`
- **Итог прогона:** **82 / 82 PASSED (0 failed, 0 skipped)** за `70.66s` (`1m10s`)
- **Покрытие кода (Statement + Branch Coverage):** **94.19%** (`1764` statements, `268` branches; порог ≥ 80% выполнен; отчёт: `reports/coverage-html/index.html`)
- **Протокол JUnit XML:** `reports/junit.xml`
- **Интерактивный отчёт Allure:** `reports/allure-report/index.html` (`allure generate`)
- **Статический анализ и сборка:**
  - `ruff check backend tests`: **0 errors**
  - `pyright backend/app tests`: **0 errors, 0 warnings**
  - `tsc --noEmit` & `eslint src` & `vite build`: **0 errors** (`243.01 kB` JS, `33.10 kB` CSS)

### Распределение по уровням пирамиды тестирования

| Уровень | Назначение | Кол-во запусков | Статус |
|---|---|---|---|
| **Unit (`tests/unit/`)** | Датасеты `password_bva.json` (10 кейсов + сильный пароль), `rbac_decision_table.json` (21 кейс), `step_up_bva.json` (4 `BANK` + 6 `CRYPTO` кейсов), `QaWorkbenchService` (3 теста), Argon2id, JWT TTL & `alg: none`, MFA TOTP/recovery, BOLA/Sanitizer/Config | 56 | **56 PASSED** |
| **Integration + Security (`tests/integration/`)** | Живой PostgreSQL 17: 152-ФЗ, Mass Assignment (`security_payloads.json`), `HttpOnly`/CSRF, Brute-Force Lockout + `ClockProvider`, Refresh Rotation + Reuse Detection, Race Condition (`asyncio.gather`), 2FA/Recovery, RBAC/BOLA/Step-Up (`BANK` + `CRYPTO`), `REVOKE UPDATE/DELETE audit_logs`, `/api/auth/policy`, `/api/auth/demo-*` (dev-only), `/api/qa/*` | 21 | **21 PASSED** |
| **E2E UI (`tests/e2e/`, Selenium Edge)** | Регистрация 152-ФЗ и пустой `localStorage`/`sessionStorage`, блокировка 423 в UI, настройка и вход по 2FA TOTP, отзыв 2-й сессии в двух окнах Edge, 4 вкладки («1. Вход и роли», «2. Тесты и покрытие» + симулятор, «3. Безопасность ИБ», «4. Пример: Банк и Крипто»), Step-Up (`BANK` + `CRYPTO`), быстрое переключение на `Compliance` в шапке и адаптив `390×844` | 5 | **5 PASSED** |
| **Всего** | | **82** | **82 PASSED** |

---

## 2. Покейсовый протокол выполнения (`TC-AUTH-001`..`TC-AUTH-022`)

| ID кейса | Сценарий | Входной набор / условия | Ожидаемый результат | Фактический результат | Статус |
|---|---|---|---|---|---|
| **TC-AUTH-001** | TS-01 | Валидный email, `V@ultFinGate#2026!`, `pdn_consent=true` | `201 Created`, роль `Client`, высокий score | Создан `Client`, `strength_score >= 4`, аудит `USER_REGISTERED` | **PASS** |
| **TC-AUTH-002** | TS-01 | `password_bva.json`: длины `7, 8, 64, 65` | `7` и `65` → отказ (`422`); `8` и `64` → приняты | Все 4 границы (`PW-BVA-01..04`) совпали с ожиданием | **PASS** |
| **TC-AUTH-003** | TS-01 | `password_bva.json`: `PW-EP-01..06` (классы и словарь) | Отказ `422 PASSWORD_POLICY_VIOLATION` с кодами нарушений | Все 6 классов и дубликат email (`409`) отработаны точно | **PASS** |
| **TC-AUTH-004** | TS-01 | `pdn_consent=false`, проверка предвыбора чекбоксов в UI | Кнопка/API блокирует регистрацию с отсылкой к 152-ФЗ | В UI чекбоксы не предвыбраны, без согласия возвращена ошибка | **PASS** |
| **TC-AUTH-005** | TS-01 | `security_payloads.json`: `"role": "Admin"`, `"status"`, `"is_admin"` | Строгий отказ `422 extra_forbidden` | Все 3 Mass Assignment-пейлоада отклонены с `422` | **PASS** |
| **TC-AUTH-006** | TS-01 | Хэш пароля Argon2id и сверка токенов | Префикс `$argon2id$`, constant-time сравнение | Подтверждено `hash/verify` и `hmac.compare_digest` | **PASS** |
| **TC-AUTH-007** | TS-01 | Вход в API и браузере (`Edge`) | `fg_access`/`fg_refresh` в `HttpOnly; SameSite=Strict`, `localStorage == 0` | Токенов в JSON/Storage нет, куки не видны `document.cookie` | **PASS** |
| **TC-AUTH-008** | TS-03 | Границы TTL JWT `899s`, `900s`, `901s` через `ClockProvider` | `899s` → `200`; `900s` и `901s` → `401 TOKEN_EXPIRED` | Все 3 границы подтверждены и в Unit, и по HTTP | **PASS** |
| **TC-AUTH-009** | TS-03 | Токены из `security_payloads.json` (`alg: none`, подменённая подпись) | `401` / `ValueError` | Все невалидные и `alg: none` токены отклонены | **PASS** |
| **TC-AUTH-010** | TS-03 | `POST /api/operations` без `X-CSRF-Token` или с чужим токеном | `403 CSRF_VALIDATION_FAILED` | Оба запроса отклонены с `403` | **PASS** |
| **TC-AUTH-011** | TS-02 | 4 неверных входа → 5-й → 6-й (верный) → сдвиг `299s` / `+1s` | 1..4 → `401`; 5..6 → `423` (`Retry-After`); на `300s` → `200` | Подтверждено в PostgreSQL и в UI баннером `423 Locked` | **PASS** |
| **TC-AUTH-012** | TS-03 | Ротация refresh, затем replay старого refresh злоумышленником | Старый refresh → `401 TOKEN_REUSE_DETECTED`, сжигание семьи + `ALERT` | Семья `family_id` отозвана, запись `ALERT` в `audit_logs` | **PASS** |
| **TC-AUTH-013** | TS-03 | Два параллельных `POST /api/auth/refresh` (`asyncio.gather`) | Ровно `[200, 401]` без двойной выдачи | Статусы `[200, 401]`, блокировка `FOR UPDATE` сработала | **PASS** |
| **TC-AUTH-014** | TS-03 | `POST /api/auth/logout` и повторный запрос со старым JWT | Мгновенный `401 TOKEN_REVOKED` до истечения TTL | `jti` записан в `revoked_access_tokens`, запрос отклонён | **PASS** |
| **TC-AUTH-015** | TS-04 | Две параллельные сессии в 2 браузерах Edge → отзыв второй | 2-й браузер при обновлении немедленно теряет сессию | Вытеснение 2-го браузера на экран входа и `revoke-all` прошли | **PASS** |
| **TC-AUTH-016** | TS-04 | Попытка `Client B` удалить сессию `Client A` | `404 SESSION_NOT_FOUND` (BOLA-изоляция) | Возвращён `404`, сессия `Client A` осталась активной | **PASS** |
| **TC-AUTH-017** | TS-04 | Настройка TOTP, 8 recovery-кодов, блок повторного `/mfa/setup` | Вход через `MFA_CHALLENGE`, 1-разовый recovery, `409` на повторный setup | Все переходы, recovery-код и запрет повторного setup прошли | **PASS** |
| **TC-AUTH-018** | TS-05 | `rbac_decision_table.json` (18 прав + 3 статуса) + 4 роли в API/UI | Чёткое разделение `Client/Operator/Compliance/Admin`, отзыв сессий при смене роли | Все 21 unit-случай + API/UI проверки пройдены | **PASS** |
| **TC-AUTH-019** | TS-05 | `Client B` запрашивает `GET /api/operations/{id_of_A}` и `/review` | `404` на чтение чужого ID; единый `403` на `/review` без oracle | Чужие операции скрыты, status oracle закрыт | **PASS** |
| **TC-AUTH-020** | TS-05 | `step_up_bva.json` (`0.01`, `49999.99`, `50000.00`, `50000.01`) + модал в UI | `<50000` → `PENDING`; `>=50000` без Step-Up → `403`, со Step-Up → `REVIEW` | Границы подтверждены в Unit, Integration и Selenium E2E | **PASS** |
| **TC-AUTH-021** | TS-06 | `DELETE FROM audit_logs` от `fingate_app`, вложенные секреты | Отказ СУБД, `cvv`/`snils`/`password`/`jwt_secret_key` → `[REDACTED]` | `DELETE` отклонён БД, секреты замаскированы | **PASS** |
| **TC-AUTH-022** | TS-06 | Заголовки безопасности, `Settings(prod)` и `/api/auth/policy` | `DENY`, `nosniff`, `no-store`, запрет `COOKIE_SECURE=false`, матрица из 4 ролей | Все заголовки и эндпоинт `/api/auth/policy` подтверждены | **PASS** |
| **TC-AUTH-023** | TS-05 | `CRYPTO` канал (`0.0099/0.01 BTC`, `500 USDT`, `BANK+BTC` микс, `<script>` в кошельке) | Валидация форматов EVM/BTC/TRON, `422` на инъекцию и микс каналов, Step-Up `>= threshold`, BOLA `404` | Подтверждено в `step_up_bva.json` (`SU-CRYPTO-01..06`), Integration API и Selenium E2E (`500.00 USDT`) | **PASS** |
| **TC-QA-001..005** | TS-01..06 | `GET /api/qa/overview` & `POST /api/qa/evaluate` | Доступ строго под авторизацией, CSRF-защита, выдача 6 сценариев, 4 датасетов и реальная оценка политик | Подтверждено 5 тестами в `test_qa_service.py` / `test_qa_endpoints.py` и Selenium E2E | **PASS** |
| **TC-AUTH-024** | TS-05 | `GET /api/auth/demo-status` и `POST /api/auth/demo-login` в `test` и `production` | В `development`/`test` — вход и выдача `HttpOnly` cookies для 4 ролей; в `production` — строгий отказ `404` | Подтверждено 2 тестами в `test_demo_login.py` и E2E переключателем ролей | **PASS** |

---

## 3. Реестр выявленных и устранённых дефектов (Bug Reports)

| ID | Серьёзность | Компонент | Суть дефекта и шаги воспроизведения | Причина и исправление | Статус |
|---|---|---|---|---|---|
| **BUG-001** | Medium | `TokenService` (`crypto.py`) | При передаче инжектируемого `MutableTestClock` (смещённого вперёд относительно системных часов) `jwt.decode` падал с `ImmatureSignatureError` раньше ручной проверки `TTL`. | PyJWT по умолчанию валидирует `iat` по `time.time()`. Отключён системный `verify_iat`, добавлена детерминированная сверка `iat <= now < exp` по `ClockProvider`. | **Fixed & Verified** |
| **BUG-002** | Low | `Test Data / EmailStr` | Тестовые и демо-адреса вида `*@fingate.local` отклонялись с `422` библиотекой `email-validator`. | TLD `.local` зарезервирован RFC 6762. Домен переведён на стандартный `@fingate.ru`, строгая RFC-валидация сохранена. | **Fixed & Verified** |
| **BUG-003** | Critical (Blocker) | `AuthService.setup_mfa` (`mfa_flow.py`) | Повторный вызов `POST /api/auth/mfa/setup` при уже активной 2FA сбрасывал `totp_enabled=False` без проверки пароля и TOTP-кода (обход 2FA). | Добавлена жёсткая блокировка `409 MFA_ALREADY_ENABLED` при `totp_enabled=True` и аудит `MFA_SETUP_INITIATED`. | **Fixed & Verified** |
| **BUG-004** | High (Blocker) | `revocation.py`, `auth/service.py` | Проверка `SELECT` перед `INSERT` при добавлении `access_jti` в чёрный список и отсутствие `.with_for_update()` при логине/отзыве создавали гонки TOCTOU (CWE-362). | Переведено на атомарный `INSERT ... ON CONFLICT (jti) DO NOTHING`; добавлено `.with_for_update()` в логине, отзыве сессий, сжигании семьи токенов и recovery-кодах. | **Fixed & Verified** |
| **BUG-005** | High (Blocker) | `OperationsService.review_operation` | Роли `Client`/`Admin` при обращении к `/api/operations/{id}/review` получали разные ответы (`404` vs `403` со статусом) — Status/Existence Oracle. | Проверка ролевых прав `OPERATIONS_REVIEW_*` вынесена ДО запроса в БД, запрещён self-review, убрана утечка статуса из ошибки. | **Fixed & Verified** |
| **BUG-006** | Medium (Blocker) | `config.py`, `security_headers.py` | В конфигурации `COOKIE_SECURE` по умолчанию был `False` без запрета на `production`, отсутствовал заголовок `Strict-Transport-Security`. | Введён fail-fast валидатор `COOKIE_SECURE=True` для `production`, запрет `CORS="*"` и выдача `HSTS` для HTTPS/production. | **Fixed & Verified** |
| **BUG-007** | Medium | `main.py` (SPA Routing) | Catch-all маршрут `/{full_path:path}` при собранном `frontend/dist` перехватывал несуществующие `/api/*` вызовы и возвращал `200 index.html`. | Добавлен guard `if full_path == "api" or full_path.startswith("api/"): raise AppError(..., 404)`. | **Fixed & Verified** |
| **BUG-008** | Medium | `UsersService.update_role` | При изменении роли пользователя администратором ранее выданные refresh/access сессии оставались активными до конца TTL. | В `update_role()` добавлен принудительный отзыв всех сессий целевого пользователя (`ADMIN_ROLE_CHANGED`) и чёрный список `access_jti`. | **Fixed & Verified** |
| **BUG-009** | Medium | `App.tsx`, `OperationsPanel`, `AdminUsersPanel`, `AuditPanel` | При проверке на мобильной ширине `390×844` вкладки навигации обрезались справа под скроллбаром, а таблицы прятали кнопки действий за горизонтальным скроллом. | Добавлен перенос вкладок (`flex-wrap`) и выделен адаптивный карточный вид (`md:hidden`) для операций, аудита, политики RBAC и реестра пользователей. | **Fixed & Verified** |
