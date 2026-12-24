# Спроектированные тестовые наборы данных (Test Datasets) — «FinGate IAM»

> Машиночитаемые наборы размещены в [tests/datasets](file:///C:/Users/paha2/.gemini/antigravity/scratch/fingate-iam/tests/datasets) и напрямую загружаются параметризованными тестами `PyTest`.

## Набор 1. Граничные значения и классы парольной политики (`tests/datasets/password_bva.json`)
| ID данных | Техника | Входное значение | Ожидаемый исход |
|---|---|---|---|
| `PW-BVA-01` | BVA (`min - 1`) | `Aa1!aaa` (7 симв.) | `valid=false` (`TOO_SHORT`) |
| `PW-BVA-02` | BVA (`min`) | `Aa1!aaaa` (8 симв.) | `valid=true` |
| `PW-BVA-03` | BVA (`max`) | `Aa1!` + `x * 60` (64 симв.) | `valid=true` |
| `PW-BVA-04` | BVA (`max + 1`) | `Aa1!` + `x * 61` (65 симв.) | `valid=false` (`TOO_LONG`) |
| `PW-EP-01` | EP (нет заглавной) | `lowercase1!` | `MISSING_UPPERCASE` |
| `PW-EP-02` | EP (нет строчной) | `UPPERCASE1!` | `MISSING_LOWERCASE` |
| `PW-EP-03` | EP (нет цифры) | `NoDigitsHere!` | `MISSING_DIGIT` |
| `PW-EP-04` | EP (нет спецсимвола) | `NoSpecial123` | `MISSING_SPECIAL` |
| `PW-EP-05` | EP (словарный) | `Password1!` | `COMMON_WEAK_PASSWORD` |
| `PW-EP-06` | EP (словарный) | `Qwerty123!` | `COMMON_WEAK_PASSWORD` |

## Набор 2. Таблица решений RBAC и статусов (`tests/datasets/rbac_decision_table.json`)
Содержит 18 комбинаций `Роль × Разрешение` (положительные и отрицательные проверки Separation of Duties для `Client`, `Operator`, `Compliance`, `Admin`) и 3 состояния аккаунта (`ACTIVE`, `LOCKED`, `DISABLED`).

## Набор 3. Границы порога Step-Up (`tests/datasets/step_up_bva.json`)
| ID данных | Канал / Валюта | Сумма | Требует Step-Up | Итоговый статус операции |
|---|---|---|---|---|
| `SU-BVA-01` | `BANK / RUB` | `0.01` | `false` | `PENDING` |
| `SU-BVA-02` | `BANK / RUB` | `49999.99` | `false` | `PENDING` |
| `SU-BVA-03` | `BANK / RUB` | `50000.00` | `true` | `REVIEW` |
| `SU-BVA-04` | `BANK / RUB` | `50000.01` | `true` | `REVIEW` |
| `SU-CRYPTO-01` | `CRYPTO / USDT` | `499.99` | `false` | `PENDING` |
| `SU-CRYPTO-02` | `CRYPTO / USDT` | `500.00` | `true` | `REVIEW` |
| `SU-CRYPTO-03` | `CRYPTO / BTC` | `0.0099` | `false` | `PENDING` |
| `SU-CRYPTO-04` | `CRYPTO / BTC` | `0.0100` | `true` | `REVIEW` |
| `SU-CRYPTO-05` | `CRYPTO / ETH` | `0.2499` | `false` | `PENDING` |
| `SU-CRYPTO-06` | `CRYPTO / ETH` | `0.2500` | `true` | `REVIEW` |

## Набор 4. Security-пейлоады (`tests/datasets/security_payloads.json`)
- **Инъекции (XSS / SQLi / SSTI):** `<script>alert(1)</script> ' OR 1=1 --`, `{{7*7}}; DROP TABLE users; --`
- **Mass Assignment:** `{"role": "Admin"}`, `{"status": "DISABLED"}`, `{"is_admin": true}`
- **Невалидные JWT:** `"not.a.jwt"`, неподписанный `alg: none` токен
