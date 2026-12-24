# Архитектура модуля авторизации и точки интеграции «FinGate IAM»

## 1. Общая структурная схема (4-уровневый модульный монолит)

```text
+-------------------------------------------------------------------+
| 1. Уровень представления (Frontend SPA — React 18 + TypeScript)    |
|    - Auth Portal (Login, Register 152-ФЗ, 2FA Challenge)          |
|    - Модуль Auth (политика, матрица RBAC) + QA-полигон (тест-наборы)|
|    - Security & Sessions Center, Step-Up Modal, Audit Log View    |
|    - Демо-интеграция (SUT): Банковские (RUB/USD/EUR) и Крипто- (USDT/BTC/ETH) переводы |
|    - Транспорт: Same-Origin Fetch + HttpOnly Cookies + X-CSRF     |
+---------------------------------+---------------------------------+
                                  | HTTP/JSON (OpenAPI 3.1)
                                  v
+-------------------------------------------------------------------+
| 2. Уровень API и защиты периметра (FastAPI Routers & Middleware)  |
|    - SecurityHeadersMiddleware, RequestID & LogSanitizer          |
|    - CSRFProtectionMiddleware (Double-Submit Cookie)              |
|    - Pydantic v2 Strict DTO (extra='forbid')                      |
|    - Auth & RBAC Dependencies (require_user, require_permission)  |
+---------------------------------+---------------------------------+
                                  | Domain Use Cases
                                  v
+-------------------------------------------------------------------+
| 3. Уровень домена и бизнес-логики (Vertical Slices)               |
|    - modules/auth      (Login, Register, Refresh Rotation, MFA)   |
|    - modules/rbac      (Roles, Permissions Matrix, Policies)      |
|    - modules/sessions  (Device list, Revoke, Family Burn)         |
|    - modules/operations(Bank/Crypto demo ops, AML >= threshold, BOLA)|
|    - modules/qa        (Scenarios, Datasets, Live Policy Evaluator)|
|    - modules/users     (Admin governance, Lock/Unlock, Step-Up)   |
|    - modules/audit     (Immutable Audit Trail + Masking)          |
+---------------------------------+---------------------------------+
                                  | Ports & Adapters
                                  v
+-------------------------------------------------------------------+
| 4. Уровень данных и внешних портов (Infrastructure Adapters)      |
|    - PostgreSQL 17 (SQLAlchemy 2.0 Async + Alembic, схема 3НФ)    |
|    - ClockProvider Port (SystemClock / FrozenTestClock)           |
|    - Notification Port (Outbox / DevPreview / TestCapture)        |
+-------------------------------------------------------------------+
```

## 2. Точки интеграции модуля авторизации

1. **Точка 1 — Граница браузера (UI ↔ API Gateway):**
   - SPA не хранит токены в JS-памяти/Storage; куки `fg_access`, `fg_refresh`, `fg_mfa` имеют флаг `HttpOnly`, а `fg_csrf` читается JS и дублируется в заголовке `X-CSRF-Token`.
2. **Точка 2 — Граница входа в API (Middleware ↔ FastAPI Routers):**
   - Извлечение `fg_access` → проверка подписи `HS256` и TTL через `ClockProvider` → проверка отсутствия `jti` в `revoked_access_tokens` → загрузка актуального статуса пользователя и прав из PostgreSQL.
3. **Точка 3 — Граница бизнес-домена (Auth ↔ Operations / Users):**
   - Доменные политики (`OperationPolicy`, `UserGovernancePolicy`) проверяют владение объектом (BOLA), роль/права (RBAC) и наличие валидного **Step-Up** подтверждения перед критическим действием.
4. **Точка 4 — Граница персистентности (Services ↔ PostgreSQL):**
   - Ротация refresh-токена выполняется под `SELECT ... FOR UPDATE` для исключения Race Conditions;
   - Привилегии роли `fingate_app` в БД ограничены: для `audit_logs` разрешены только `SELECT, INSERT` (`UPDATE/DELETE` запрещены на уровне СУБД).
5. **Точка 5 — Внешние порты (Ports & Adapters):**
   - `ClockProvider`: позволяет детерминированно проверять истечение Access/Refresh/Lockout в тестах без `sleep()`.

## 3. Схема базы данных PostgreSQL (3НФ)

- `roles` (`id`, `code` UNIQUE, `name`, `description`)
- `permissions` (`id`, `code` UNIQUE, `description`)
- `role_permissions` (`role_id` FK, `permission_id` FK, PK `(role_id, permission_id)`)
- `users` (`id` UUID PK, `email` VARCHAR(254) UNIQUE, `full_name` VARCHAR(120), `password_hash` TEXT, `role_id` FK, `status` ENUM/CHECK, `failed_login_attempts` INT, `locked_until` TIMESTAMPTZ, `totp_secret` VARCHAR(64), `totp_enabled` BOOL, `pdn_consent_at` TIMESTAMPTZ, `marketing_consent_at` TIMESTAMPTZ, `created_at`, `updated_at`)
- `user_recovery_codes` (`id` UUID PK, `user_id` FK, `code_hash` VARCHAR(64), `used_at` TIMESTAMPTZ, `created_at`)
- `auth_sessions` (`id` UUID PK, `user_id` FK, `family_id` UUID, `refresh_token_hash` VARCHAR(64) UNIQUE, `access_jti` UUID, `device_label` VARCHAR(160), `ip_address` VARCHAR(45), `expires_at` TIMESTAMPTZ, `used_at` TIMESTAMPTZ, `revoked_at` TIMESTAMPTZ, `revoke_reason` VARCHAR(64), `created_at`)
- `revoked_access_tokens` (`jti` UUID PK, `user_id` FK, `expires_at` TIMESTAMPTZ, `revoked_at` TIMESTAMPTZ)
- `fintech_operations` (`id` UUID PK, `owner_user_id` FK, `transfer_rail` VARCHAR(16), `recipient_account` VARCHAR(96), `amount` NUMERIC(18,6), `currency` VARCHAR(8), `status` VARCHAR(24), `requires_step_up` BOOL, `step_up_verified_at` TIMESTAMPTZ, `reviewed_by_id` FK, `review_note` VARCHAR(255), `created_at`)
- `audit_logs` (`id` BIGSERIAL PK, `actor_user_id` FK nullable, `event_type` VARCHAR(64), `outcome` VARCHAR(16), `ip_address` VARCHAR(45), `user_agent` VARCHAR(255), `request_id` VARCHAR(64), `details` JSONB, `created_at` TIMESTAMPTZ)
