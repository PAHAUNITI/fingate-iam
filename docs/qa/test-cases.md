# Реестр тест-кейсов и тестовых наборов «FinGate IAM»

| ID | Связь REQ | Техника тест-дизайна | Уровень | Название сценария и ожидаемый результат |
|---|---|---|---|---|
| **TC-AUTH-001** | REQ-AUTH-01 | EP / Positive | Unit + Int + E2E | Успешная регистрация клиента с валидным паролем и `pdn_consent=true`, `marketing_consent=false` → `201`, роль принудительно `Client`. |
| **TC-AUTH-002** | REQ-AUTH-01 | BVA (7, 8, 64, 65) | Unit + Int | Проверка границ длины пароля: 7 и 65 отклоняются (`422`), 8 и 64 принимаются. |
| **TC-AUTH-003** | REQ-AUTH-01 | EP / Negative | Unit + Int | Отсутствие класса символов (нет цифры/спецсимвола/заглавной) или словарный пароль → `422`. |
| **TC-AUTH-004** | REQ-AUTH-01 | Negative (152-ФЗ) | Int + E2E | Регистрация с `pdn_consent=false` отклоняется (`422` / кнопка блокируется или ошибка формы). |
| **TC-AUTH-005** | REQ-AUTH-01 | Security (Mass Assign) | Int | Передача `"role": "Admin"` или `"status": "DISABLED"` в `POST /api/auth/register` → `422 extra_forbidden`. |
| **TC-AUTH-006** | REQ-AUTH-02 | Security / Crypto | Unit | Пароль хранится в Argon2id (`$argon2id$`), верификация не хранит открытый текст, сравнение токенов константное. |
| **TC-AUTH-007** | REQ-AUTH-03 | Positive / Cookies | Int + E2E | Успешный вход выставляет `fg_access`, `fg_refresh` (`HttpOnly`, `SameSite=Strict`) и `fg_csrf`; `localStorage` и `sessionStorage` не содержат токенов. |
| **TC-AUTH-008** | REQ-AUTH-03 | BVA (TTL -1s/0s/+1s) | Unit + Int | Access JWT принимается на `899s` и отклоняется (`401`) на `900s` и `901s` при сдвиге `ClockProvider`. |
| **TC-AUTH-009** | REQ-AUTH-03 | Security (JWT) | Unit + Int | Подделка подписи, `alg: none`, неверный алгоритм отклоняются (`401`). |
| **TC-AUTH-010** | REQ-AUTH-03 | Security (CSRF) | Int | `POST /api/operations` без заголовка `X-CSRF-Token` или с чужим значением → `403`. |
| **TC-AUTH-011** | REQ-AUTH-04 | BVA + State Transition | Int + E2E | 4 неверных попытки → `401`; 5-я → `423 Locked` + `Retry-After`; 6-я даже с верным паролем → `423`; после истечения `300s` вход успешен. |
| **TC-AUTH-012** | REQ-AUTH-05 | State Transition | Int | Ротация Refresh-токена: старый токен помечается `used_at`, новый работает; повторное предъявление старого токена отзывает всю `family_id` и пишет `TOKEN_REUSE_DETECTED`. |
| **TC-AUTH-013** | REQ-AUTH-05 | Concurrency (Race) | Int | Два конкурентных `POST /api/auth/refresh` с одним refresh-токеном под PostgreSQL: 1 успех (`200`), 1 отказ (`401`), без двойной выдачи. |
| **TC-AUTH-014** | REQ-AUTH-06 | State Transition | Int | После `POST /api/auth/logout` текущий `access_jti` попадает в `revoked_access_tokens` и немедленно отклоняется (`401`), даже до истечения 15 минут. |
| **TC-AUTH-015** | REQ-AUTH-07 | Positive + Security | Int + E2E | Просмотр активных сессий, отзыв второй сессии (Selenium в двух окнах → второе окно теряет доступ) и `revoke-all`. |
| **TC-AUTH-016** | REQ-AUTH-07 | Security (BOLA) | Int | Попытка `Client A` отозвать сессию `Client B` → `404` / `403`, сессия `Client B` остаётся активной. |
| **TC-AUTH-017** | REQ-AUTH-08 | State Transition (2FA) | Int + E2E | Подключение 2FA TOTP, генерация 8 recovery-кодов, вход через `MFA_CHALLENGE`, вход по recovery-коду (повторное использование того же кода отклоняется). |
| **TC-AUTH-018** | REQ-AUTH-09 | Decision Table (RBAC) | Int + E2E | Проверка матрицы прав для `Client`, `Operator`, `Compliance`, `Admin` и блокировка `DISABLED` аккаунта. |
| **TC-AUTH-019** | REQ-AUTH-10 | Security (BOLA/IDOR) | Int | `Client A` пытается прочитать `GET /api/operations/{id_of_B}` → `404`. |
| **TC-AUTH-020** | REQ-AUTH-11 | BVA + Step-Up Auth | Int + E2E | Операция `49999.99` создаётся без Step-Up; `50000.00` требует Step-Up (пароль/TOTP); назначение роли `Admin` без Step-Up → `403`. |
| **TC-AUTH-021** | REQ-AUTH-12 | Security (Audit & DB) | Int | События пишутся в `audit_logs`, поля паролей/токенов маскируются на `[REDACTED]`, роль `fingate_app` не может выполнить `UPDATE/DELETE` на `audit_logs`. |
| **TC-AUTH-022** | REQ-AUTH-13 | Security Headers | Int | Проверка `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `CSP`, `Referrer-Policy`, `Cache-Control: no-store` на `/api/auth/*`. |
| **TC-AUTH-023** | REQ-AUTH-11 | BVA + Negative (Crypto) | Unit + Int + E2E | Криптоперевод (`USDT`/`BTC`/`ETH`): allowlist-валидация адреса кошелька, запрет смешения каналов `BANK`/`CRYPTO`, пороги Step-Up (`0.0099 BTC` → `PENDING`, `0.0100 BTC` / `500 USDT` → `Step-Up`). |
