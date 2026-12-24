# Спецификация требований к модулю авторизации «FinGate IAM»

> Документ составлен в рамках **МДК.02.01 ТРПО (Тема 2: «Проектирование тестовых сценариев и тестовых наборов для модуля авторизации пользователей»)** и стандартов **OWASP Top 10 / ASVS / 152-ФЗ**.

## 1. Бизнес-контекст и роли (RBAC)

Система **FinGate IAM** — защищённый финтех-кабинет лайт с четырьмя ролями и разделением обязанностей (Separation of Duties):

| Роль | Назначение | Ключевые права (`permissions`) | Ограничения (Negative Scope) |
|---|---|---|---|
| `Client` | Клиент финтех-кабинета | `operations:create`, `operations:read_own`, `sessions:manage_own`, `mfa:manage_own` | Не видит чужие заявки (BOLA), не видит `audit_logs`, не меняет роли |
| `Operator` | Оператор обработки заявок | `operations:read_all`, `operations:review_standard`, `sessions:manage_own`, `mfa:manage_own` | Не может одобрять подозрительные AML-операции (`flagged`), не видит системный `audit_logs`, не управляет пользователями |
| `Compliance` | Офицер комплаенс и ИБ | `operations:read_all`, `operations:review_flagged`, `audit:read`, `sessions:read_any`, `sessions:manage_own` | Не может создавать/удалять пользователей, менять роли или редактировать `audit_logs` |
| `Admin` | Администратор IAM-системы | `users:read`, `users:manage`, `roles:assign`, `sessions:read_any`, `sessions:revoke_any`, `audit:read` | Назначение роли `Admin` или блокировка/разблокировка требуют **Step-Up подтверждения**; не может редактировать или удалять записи `audit_logs` |

## 2. Функциональные и нефункциональные требования (REQ)

| ID | Категория | Формулировка требования и критерии приёмки | Точка интеграции |
|---|---|---|---|
| **REQ-AUTH-01** | Регистрация и 152-ФЗ | Регистрация по уникальному `email` и паролю (`8..64` символов: ≥1 верхний, ≥1 нижний регистр, ≥1 цифра, ≥1 спецсимвол, запрет слабых словарных паролей). Обязательный чекбокс согласия на ПДн (`pdn_consent=true`) и опциональный на уведомления (`marketing_consent`). Запрет Mass Assignment: лишние поля в JSON (`role`, `status`) отвергаются (`422`). | `UI Register -> POST /api/auth/register -> Pydantic Strict DTO -> UserRepo -> PostgreSQL` |
| **REQ-AUTH-02** | Криптография | Пароли хэшируются только **Argon2id** (`m=65536, t=3, p=4`). Секреты (CSRF, recovery-коды, хеши токенов) сравниваются через `hmac.compare_digest` в константном времени. | `PasswordHasher / CryptoService` |
| **REQ-AUTH-03** | Токены и Cookies | При успешном входе выдаётся Access JWT (`HS256`, TTL `900s`, `jti`, `sub`, `role`, `ver`) и непрозрачный Refresh-токен (TTL `604800s`, в БД хранится только SHA-256 хеш). Оба токена передаются строго в **`HttpOnly; SameSite=Strict`** cookies; в `localStorage`/`sessionStorage` токены не хранятся. Мутирующие запросы (`POST/PATCH/DELETE`) требуют заголовок `X-CSRF-Token`, совпадающий с `csrf_token` cookie. | `AuthRouter -> CookieManager -> CSRFMiddleware -> Browser/Client` |
| **REQ-AUTH-04** | Brute-Force Lockout | После **5** подряд неверных попыток входа аккаунт переводится в состояние `LOCKED` на `300s` (HTTP `423 Locked` + `Retry-After`). Во время блокировки даже верный пароль отклоняется (`423`). По истечении `locked_until` (через `ClockProvider`) или при снятии блокировки админом счётчик сбрасывается и вход разрешается. | `AuthService -> ClockProvider -> PostgreSQL users` |
| **REQ-AUTH-05** | Refresh Rotation & Reuse Detection | При `POST /api/auth/refresh` запись `auth_sessions` блокируется `SELECT ... FOR UPDATE`. Одноразовый refresh-токен помечается `used_at`, выпускается новый в том же `family_id`. При предъявлении **уже использованного** refresh-токена вся семья `family_id` отзывается (`COMPROMISED`), текущий `access_jti` добавляется в `revoked_access_tokens`, а в `audit_logs` пишется событие `TOKEN_REUSE_DETECTED` (`ALERT`). | `SessionService -> PostgreSQL (FOR UPDATE) -> AuditService` |
| **REQ-AUTH-06** | Немедленный Logout | `POST /api/auth/logout` отзывает текущую refresh-сессию и заносит `access_jti` в `revoked_access_tokens`. После выхода даже неистекший Access JWT немедленно отклоняется (`401`). | `AuthRouter -> TokenBlacklist -> AuthGuard` |
| **REQ-AUTH-07** | Активные сессии | Пользователь видит список своих активных сессий (устройство, IP, время) и может отозвать конкретную сессию или все сразу (`POST /api/sessions/revoke-all`). Попытка отозвать чужую сессию возвращает `404`/`403` (BOLA защита). | `SessionsRouter -> SessionRepo` |
| **REQ-AUTH-08** | 2FA (TOTP + Recovery) | Настройка TOTP (`pyotp`) с QR-кодом и подтверждением первым 6-значным кодом. Выдаётся 8 одноразовых recovery-кодов (в БД только хеши). При активном 2FA вход по паролю выдаёт краткоживущую `mfa_challenge` cookie (`300s`), а полная сессия открывается только после `POST /api/auth/mfa/verify`. | `MfaService -> PyOTP -> UserRecoveryCodes` |
| **REQ-AUTH-09** | RBAC и Guard | Все защищённые маршруты проверяют `Depends(require_permission(...))` и статус аккаунта (`ACTIVE`). `DISABLED` или `LOCKED` аккаунты отклоняются даже при наличии ранее выданного токена. | `RBACGuard -> RolePermissions` |
| **REQ-AUTH-10** | Защита BOLA/IDOR | Доступ к финтех-операции `/api/operations/{id}` для роли `Client` жёстко фильтруется по `owner_user_id == current_user.id`. Попытка доступа к чужой операции отклоняется. | `OperationsService -> PostgreSQL` |
| **REQ-AUTH-11** | Step-Up Auth | Финтех-перевод `Client` на сумму `>= 50 000.00` и изменение роли / статуса пользователя со стороны `Admin` требуют свежего подтверждения (текущий пароль или актуальный TOTP-код в рамках Step-Up). При отсутствии/ошибке Step-Up операция блокируется (`403` / `401`). | `StepUpVerifier -> Operations/AdminRouter` |
| **REQ-AUTH-12** | Audit Log & Masking | Все значимые auth- и бизнес-события пишутся в append-only таблицу `audit_logs` с `request_id`, `actor_user_id`, `ip`, `outcome`. На уровне ролей PostgreSQL у приложения `fingate_app` отозваны `UPDATE` и `DELETE` на `audit_logs`. Пароли, токены и TOTP-секреты маскируются на `[REDACTED]`. | `AuditService -> Sanitizer -> PostgreSQL` |
| **REQ-AUTH-13** | Security Headers & CORS | Сервер отдаёт `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Content-Security-Policy` и `Cache-Control: no-store` на `/api/auth/*`. CORS разрешает только явный whitelist. | `SecurityHeadersMiddleware` |
