# Контракт REST API «FinGate IAM» (SSOT)

Все эндпоинты принимают/возвращают `application/json`.
Токены (`fg_access`, `fg_refresh`, `fg_mfa`) передаются **исключительно** в `HttpOnly; SameSite=Strict` cookies.
Мутирующие запросы (`POST`, `PATCH`, `DELETE`, кроме `login`/`register`) требуют заголовок `X-CSRF-Token`, совпадающий с cookie `fg_csrf`.

## 1. Аутентификация (`/api/auth`)
- `POST /api/auth/register` → `201 Created` (`UserProfileResponse`) | `409 EMAIL_EXISTS` | `422` (Policy / 152-ФЗ / Mass Assignment)
- `POST /api/auth/login` → `200 OK` (`AuthOutcomeResponse`, либо `mfa_required=true` + `fg_mfa` cookie) | `401 INVALID_CREDENTIALS` | `423 ACCOUNT_LOCKED` (`Retry-After`)
- `POST /api/auth/mfa/verify` → `200 OK` (`AuthOutcomeResponse` после TOTP/recovery-кода) | `401 INVALID_MFA_CODE`
- `POST /api/auth/refresh` → `200 OK` (ротация `fg_refresh` + новый `fg_access`) | `401 TOKEN_REUSE_DETECTED` (сжигание семьи)
- `POST /api/auth/logout` → `200 OK` (отзыв сессии и `access_jti`)
- `GET /api/auth/me` → `200 OK` (`UserProfileResponse`) | `401`
- `GET /api/auth/policy` → `200 OK` (`AuthPolicySummaryResponse`: параметры TTL/Lockout/Step-Up и матрица RBAC) | `401`
- `GET /api/auth/demo-status` → `200 OK` (`DemoStatusResponse`: `enabled=true` только вне `production`)
- `POST /api/auth/demo-login` → `200 OK` (`AuthOutcomeResponse` для демо-ролей в `development`/`test`) | `404` в `production`
- `POST /api/auth/mfa/setup` → `200 OK` (`MfaSetupResponse`: secret + `otpauth_uri` + `qr_svg`)
- `POST /api/auth/mfa/confirm` → `200 OK` (`MfaEnableConfirmResponse` + 8 recovery-кодов)
- `POST /api/auth/mfa/disable` → `200 OK` (требует пароль + TOTP/recovery)

## 2. Сессии (`/api/sessions`)
- `GET /api/sessions` → `200 OK` (`list[SessionItemResponse]`)
- `DELETE /api/sessions/{session_id}` → `200 OK` (`RevokeResultResponse`) | `404` (BOLA изоляция)
- `POST /api/sessions/revoke-all` → `200 OK` (`RevokeResultResponse`)

## 3. Демо-интеграция: Банковские и криптопереводы (`/api/operations`)
- `POST /api/operations` → `201 Created` (`OperationResponse` с `transfer_rail`: `BANK` | `CRYPTO`; порог Step-Up: `>= 50000.00` для `BANK` и `>= 500 USDT / 0.25 ETH / 0.01 BTC` для `CRYPTO`) | `403 STEP_UP_REQUIRED`
- `GET /api/operations` → `200 OK` (`Client` — только свои; `Operator`/`Compliance` — все)
- `GET /api/operations/{operation_id}` → `200 OK` | `404` (BOLA для `Client`)
- `POST /api/operations/{operation_id}/review` → `200 OK` (`Operator` только `PENDING`; `Compliance` только `REVIEW`) | `403`

## 4. Администрирование IAM (`/api/admin/users`) — только `Admin`
- `GET /api/admin/users` → `200 OK` (`list[AdminUserResponse]`)
- `PATCH /api/admin/users/{user_id}/role` → `200 OK` (при выдаче/снятии `Admin` требуется Step-Up) | `403 STEP_UP_REQUIRED`
- `PATCH /api/admin/users/{user_id}/status` → `200 OK` (требует Step-Up)
- `POST /api/admin/users/{user_id}/revoke-sessions` → `200 OK` (`RevokeResultResponse`)

## 5. Аудит (`/api/audit-logs`) — `Compliance`, `Admin` (Read-Only)
- `GET /api/audit-logs` → `200 OK` (`list[AuditLogResponse]`) | `403` для `Client` и `Operator`

## 6. QA-полигон и интерактивная верификация (`/api/qa`)
- `GET /api/qa/overview` → `200 OK` (`QaOverviewResponse`: 5 интеграционных швов, 6 сценариев `TS-01..06`, 23 кейса `TC-AUTH-*`, 4 датасета, живые метрики из `reports/junit.xml`, `coverage-html` и `allure-report`)
- `POST /api/qa/evaluate` → `200 OK` (`EvaluatePolicyResponse`: stateless-проверка `PasswordPolicy`, `RbacPolicy`, `OperationPolicy` без записи в БД)
