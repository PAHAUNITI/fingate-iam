# Проектирование тестовых сценариев (Test Design) — «FinGate IAM»

> Документ определяет техники тест-дизайна, тестовые модели и тестовые наборы для модуля авторизации (ПК 2.1, ПК 2.3, ПК 2.4).

---

## 1. Классы эквивалентности (EP) и граничные значения (BVA)

### 1.1. Политика паролей (`PasswordPolicy`)
Правило: длина **8–64 символа**, минимум 1 заглавная латинская/кириллическая буква, 1 строчная, 1 цифра, 1 спецсимвол (`!@#$%^&*()-_=+[]{}|;:,.<>?/`), отсутствие в словаре слабых паролей.

| Параметр | Классы эквивалентности (EP) | Граничные значения (BVA) | Ожидаемый исход |
|---|---|---|---|
| Длина пароля | `< 8` (невал.), `8..64` (вал.), `> 64` (невал.) | `7`, `8`, `64`, `65` символов | `7` и `65` → `422` (`PASSWORD_POLICY_VIOLATION`); `8` и `64` → `201` |
| Набор классов | Отсутствует хотя бы 1 из 4 классов / слабый словарь | Только строчные+цифры; без спецсимвола; `Password1!` (словарный) | `422` с явным перечнем нарушенных правил |

### 1.2. Блокировка при подборе пароля (`BruteForcePolicy`)
Правило: `LOCKOUT_MAX_ATTEMPTS = 5`, `LOCKOUT_DURATION_SECONDS = 300`.

| Параметр | Классы эквивалентности (EP) | Граничные значения (BVA) | Ожидаемый исход |
|---|---|---|---|
| Неудачные попытки входа | `1..4` (ошибка учётных данных), `>= 5` (блокировка) | Попытка `4`, `5`, `6` | 4-я → `401` (`attempts_left=1`); 5-я → `423 Locked` + `Retry-After`; 6-я (даже с верным паролем!) → `423` |
| Время до разблокировки | `t < locked_until` (заблокирован), `t >= locked_until` (истекла) | `locked_until - 1s`, `locked_until`, `locked_until + 1s` | `-1s` → `423`; `>= locked_until` с верным паролем → `200`, счётчик `0` |

### 1.3. Срок жизни Access JWT (`ACCESS_TOKEN_TTL_SECONDS = 900`)
| Параметр | Граничные значения (BVA через `ClockProvider`) | Ожидаемый исход |
|---|---|---|
| Возраст токена | `899s` (`TTL - 1s`), `900s` (`TTL`), `901s` (`TTL + 1s`) | `899s` → `200 OK`; `900s` и `901s` → `401 Unauthorized` (`TOKEN_EXPIRED`) |

### 1.4. Финтех-операция и порог Step-Up (`STEP_UP_AMOUNT_THRESHOLD = 50000.00`)
| Сумма операции | Граничные значения (BVA) | Ожидаемый исход |
|---|---|---|
| Сумма `amount` | `-0.01`, `0.00`, `0.01`, `49999.99`, `50000.00`, `50000.01` | `<= 0` → `422`; `0.01 / 49999.99` → создание без Step-Up (`PENDING`); `50000.00 / 50000.01` → без Step-Up `403 STEP_UP_REQUIRED`, со Step-Up → `REVIEW` |

---

## 2. Таблица решений (Decision Table) — RBAC, статус и Step-Up

| # | Роль актора | Статус аккаунта | Действие / Эндпоинт | Step-Up подтверждён | Свой объект (Owner) | Ожидаемый HTTP / Итог |
|---|---|---|---|---|---|---|
| R1 | `Client` | `ACTIVE` | `POST /api/operations` (`1000.00`) | Нет | Да | `201 Created` (`PENDING`) |
| R2 | `Client` | `ACTIVE` | `POST /api/operations` (`50000.00`) | Нет | Да | `403` (`STEP_UP_REQUIRED`) |
| R3 | `Client` | `ACTIVE` | `POST /api/operations` (`50000.00`) | Да | Да | `201 Created` (`REVIEW`) |
| R4 | `Client` | `ACTIVE` | `GET /api/operations/{other_id}` | — | **Нет (BOLA)** | `404 Not Found` (изоляция объекта) |
| R5 | `Client` | `ACTIVE` | `GET /api/audit-logs` | — | — | `403 Forbidden` |
| R6 | `Operator` | `ACTIVE` | `POST /api/operations/{id}/review` (статус `PENDING`) | — | — | `200 OK` (`APPROVED`/`REJECTED`) |
| R7 | `Operator` | `ACTIVE` | `POST /api/operations/{id}/review` (статус `REVIEW` / AML) | — | — | `403 Forbidden` (только `Compliance`) |
| R8 | `Compliance` | `ACTIVE` | `POST /api/operations/{id}/review` (статус `REVIEW` / AML) | — | — | `200 OK` |
| R9 | `Compliance` | `ACTIVE` | `GET /api/audit-logs` | — | — | `200 OK` (Read-Only) |
| R10 | `Compliance` | `ACTIVE` | `PATCH /api/admin/users/{id}/role` | — | — | `403 Forbidden` (Separation of Duties) |
| R11 | `Admin` | `ACTIVE` | `PATCH /api/admin/users/{id}/role` (на `Admin`) | Нет | — | `403` (`STEP_UP_REQUIRED`) |
| R12 | `Admin` | `ACTIVE` | `PATCH /api/admin/users/{id}/role` (на `Admin`) | Да | — | `200 OK` + запись `ROLE_CHANGED` в `audit_logs` |
| R13 | Любая | `DISABLED` / `LOCKED` | Любой защищённый маршрут (даже с неистекшим JWT) | — | — | `401/423` (`ACCOUNT_INACTIVE`) |

---

## 3. Диаграмма переходов состояний (State Transition)

### 3.1. Жизненный цикл учётной записи и входа
```text
[ACTIVE] --(5 неверных паролей)--> [LOCKED] --(TTL 300s истёк ИЛИ Admin Unlock)--> [ACTIVE]
   |                                                                                  ^
   +--(Admin Disable)-------------------------> [DISABLED] --(Admin Enable)-----------+

Поток аутентификации:
[UNAUTHENTICATED] --(POST /login, 2FA off)--> [AUTHENTICATED]
[UNAUTHENTICATED] --(POST /login, 2FA on) --> [MFA_CHALLENGE] --(TOTP / Recovery)--> [AUTHENTICATED]
```

### 3.2. Жизненный цикл Refresh-сессии (Rotation & Reuse Detection)
```text
[ISSUED (used_at=NULL, revoked_at=NULL)]
   |--(POST /auth/refresh 1-й раз)--> [ROTATED (used_at=T1)] + выпуск новой сессии в том же family_id
   |--(POST /auth/logout / revoke)---> [REVOKED] + access_jti в revoked_access_tokens
   
[ROTATED] --(Повторный POST /auth/refresh тем же токеном!)--> [COMPROMISED]
   ==> Сжигается вся цепочка family_id + отзыв access_jti + Audit ALERT (TOKEN_REUSE_DETECTED)
```

---

## 4. Негативные и Security-наборы данных (OWASP Top 10 / 152-ФЗ)

1. **JWT Tampering:** токен с `{"alg": "none"}`, изменённым `role: "Admin"` без переподписи, неверным секретом.
2. **Mass Assignment:** тело регистрации/обновления профиля с лишними полями `{"role": "Admin"}`, `{"status": "ACTIVE"}`, `{"is_admin": true}` → строгий отказ `422` (`extra='forbid'`).
3. **152-ФЗ:** регистрация с `pdn_consent: false` → отказ `422`; независимое сохранение `marketing_consent: false` при `pdn_consent: true`.
4. **CSRF:** `POST/PATCH/DELETE` с валидными cookies, но без заголовка `X-CSRF-Token` или с подменённым значением → `403 CSRF_VALIDATION_FAILED`.
5. **Race Condition (Concurrency):** два одновременных `POST /api/auth/refresh` с одним валидным refresh-токеном → ровно один получает `200`, второй — `401` (атомарность `SELECT ... FOR UPDATE`).
6. **Injection Payloads:** `' OR 1=1 --`, `<script>alert(1)</script>`, `{{7*7}}` в полях email, `full_name`, `review_note` → параметризация SQLAlchemy + безопасный рендер в React без `dangerouslySetInnerHTML`.
7. **Storage & Secret Hygiene:** проверка через Selenium, что `window.localStorage.length === 0` и `window.sessionStorage` не содержит токенов; проверка логов и `audit_logs` на маскирование `[REDACTED]`.
