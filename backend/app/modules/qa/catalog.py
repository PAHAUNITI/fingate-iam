from __future__ import annotations

from app.modules.qa.schemas import QaIntegrationPoint, QaScenarioItem, QaTestCaseItem

INTEGRATION_POINTS: tuple[QaIntegrationPoint, ...] = (
    QaIntegrationPoint(
        layer="1. Входной периметр",
        component="SecurityHeadersMiddleware + CsrfProtectionMiddleware",
        contract="CSP, X-Frame-Options: DENY, Cache-Control: no-store, X-CSRF-Token ↔ fg_csrf",
        protects="Блокировка Clickjacking, XSS-векторов, кеширования токенов и CSRF-атак",
    ),
    QaIntegrationPoint(
        layer="2. Аутентификация",
        component="AuthService + Crypto (Argon2id / HS256 JWT) + ClockProvider",
        contract="HttpOnly SameSite=Strict Cookies, Access (15m), Refresh (7d), Lockout (5/300s)",
        protects="Брутфорс 423 Locked, подмена JWT alg:none, утечка токенов из localStorage",
    ),
    QaIntegrationPoint(
        layer="3. Ротация и 2FA",
        component="MfaFlowService (PyOTP) + Revocation + AuthSessions (FOR UPDATE)",
        contract="TOTP QR + 8 single-use recovery codes, refresh family reuse detection",
        protects="Повторный вход по украденному refresh-токену и гонки параллельного обновления",
    ),
    QaIntegrationPoint(
        layer="4. Контроль доступа",
        component="RbacPolicy + OperationPolicy + StepUpVerifier",
        contract="4 роли × 13 разрешений, BOLA owner_user_id, Step-Up на критичных действиях",
        protects="IDOR/BOLA, обход Separation of Duties, несанкционированная смена ролей",
    ),
    QaIntegrationPoint(
        layer="5. Неизменяемый аудит",
        component="AuditService + Sanitizer + PostgreSQL LEAST PRIVILEGE",
        contract="Маскирование [REDACTED] + REVOKE UPDATE, DELETE ON audit_logs FROM fingate_app",
        protects="Сохранность криминалистического следа и защита от утечки секретов в логах",
    ),
)

SCENARIOS: tuple[QaScenarioItem, ...] = (
    QaScenarioItem(
        id="TS-01",
        title="Онбординг, парольная политика, 152-ФЗ и Anti-Mass-Assignment",
        actor="Новый пользователь / Атакующий",
        linked_cases=[
            "TC-AUTH-001",
            "TC-AUTH-002",
            "TC-AUTH-003",
            "TC-AUTH-004",
            "TC-AUTH-005",
        ],
        integration_points="UI ↔ Strict DTO (extra='forbid') ↔ PasswordPolicy ↔ Argon2id ↔ users",
        summary=(
            "Проверка чекбоксов 152-ФЗ, BVA длины пароля (7/8/64/65), "
            "словаря слабых паролей и отказа на role=Admin."
        ),
    ),
    QaScenarioItem(
        id="TS-02",
        title="Брутфорс-атака, блокировка 423 Locked и таймер ClockProvider",
        actor="Атакующий / Клиент",
        linked_cases=["TC-AUTH-011"],
        integration_points="UI/API ↔ AuthService (FOR UPDATE) ↔ ClockProvider ↔ audit_logs",
        summary=(
            "4 неверных попытки → 401; 5-я → 423 Locked + Retry-After; "
            "6-я в окне 300s → 423; после 300s → вход."
        ),
    ),
    QaScenarioItem(
        id="TS-03",
        title="Жизненный цикл JWT, CSRF, ротация Refresh и Reuse Detection",
        actor="Клиент / Перехватчик токена",
        linked_cases=[
            "TC-AUTH-008",
            "TC-AUTH-009",
            "TC-AUTH-010",
            "TC-AUTH-012",
            "TC-AUTH-013",
        ],
        integration_points="CsrfMiddleware ↔ TokenService ↔ auth_sessions ↔ revoked_access_tokens",
        summary=(
            "TTL 899s/900s, отказ 403 без CSRF, отзыв всей family_id "
            "и ALERT при повторном предъявлении refresh."
        ),
    ),
    QaScenarioItem(
        id="TS-04",
        title="Двухфакторная защита (2FA TOTP), Recovery-коды и мультисессии",
        actor="Клиент (2 браузера Edge)",
        linked_cases=["TC-AUTH-015", "TC-AUTH-016", "TC-AUTH-017"],
        integration_points="UI ↔ MfaFlowService (PyOTP) ↔ user_recovery_codes ↔ SessionsService",
        summary="QR Setup, одноразовые recovery-коды, отзыв 2-го браузера и мгновенный выход.",
    ),
    QaScenarioItem(
        id="TS-05",
        title="Матрица RBAC, BOLA/IDOR, Separation of Duties и Step-Up Auth",
        actor="Client, Operator, Compliance, Admin",
        linked_cases=["TC-AUTH-018", "TC-AUTH-019", "TC-AUTH-020", "TC-AUTH-023"],
        integration_points="RbacGuard ↔ OperationPolicy (Bank/Crypto) ↔ StepUp ↔ Users",
        summary=(
            "Разграничение 4 ролей, BOLA 404 на чужих заявках, "
            "Step-Up пороги для банковских и криптопереводов."
        ),
    ),
    QaScenarioItem(
        id="TS-06",
        title="Неизменяемость аудита, маскирование и HTTP-периметр",
        actor="Система / Аудитор ИБ",
        linked_cases=["TC-AUTH-021", "TC-AUTH-022"],
        integration_points="SecurityHeadersMiddleware ↔ sanitizer.py ↔ PostgreSQL Roles",
        summary="Запрет UPDATE/DELETE на audit_logs, [REDACTED] и проверка security-заголовков.",
    ),
)

TEST_CASES: tuple[QaTestCaseItem, ...] = (
    QaTestCaseItem(
        id="TC-AUTH-001",
        requirement_id="REQ-AUTH-01",
        technique="EP / Positive",
        level="Unit + Int + E2E",
        title="Регистрация клиента с валидным паролем и pdn_consent=true → 201, роль Client",
    ),
    QaTestCaseItem(
        id="TC-AUTH-002",
        requirement_id="REQ-AUTH-01",
        technique="BVA (7, 8, 64, 65)",
        level="Unit + Int",
        title="Граничные значения длины пароля: 7 и 65 отклоняются, 8 и 64 принимаются",
    ),
    QaTestCaseItem(
        id="TC-AUTH-003",
        requirement_id="REQ-AUTH-01",
        technique="EP / Negative",
        level="Unit + Int",
        title="Отсутствие класса символов или словарный пароль → 422",
    ),
    QaTestCaseItem(
        id="TC-AUTH-004",
        requirement_id="REQ-AUTH-01",
        technique="Negative (152-ФЗ)",
        level="Int + E2E",
        title="Регистрация без согласия 152-ФЗ (pdn_consent=false) отклоняется",
    ),
    QaTestCaseItem(
        id="TC-AUTH-005",
        requirement_id="REQ-AUTH-01",
        technique="Security (Mass Assign)",
        level="Int",
        title="Передача role=Admin или status=DISABLED → 422 extra_forbidden",
    ),
    QaTestCaseItem(
        id="TC-AUTH-006",
        requirement_id="REQ-AUTH-02",
        technique="Security / Crypto",
        level="Unit",
        title="Хеширование Argon2id ($argon2id$) и константное сравнение",
    ),
    QaTestCaseItem(
        id="TC-AUTH-007",
        requirement_id="REQ-AUTH-03",
        technique="Positive / Cookies",
        level="Int + E2E",
        title="HttpOnly + SameSite=Strict cookies; пустые localStorage и sessionStorage",
    ),
    QaTestCaseItem(
        id="TC-AUTH-008",
        requirement_id="REQ-AUTH-03",
        technique="BVA (TTL -1s/0s/+1s)",
        level="Unit + Int",
        title="Access JWT: 899s валиден, 900s и 901s → 401 через ClockProvider",
    ),
    QaTestCaseItem(
        id="TC-AUTH-009",
        requirement_id="REQ-AUTH-03",
        technique="Security (JWT)",
        level="Unit + Int",
        title="Подделка подписи или alg: none отклоняются (401)",
    ),
    QaTestCaseItem(
        id="TC-AUTH-010",
        requirement_id="REQ-AUTH-03",
        technique="Security (CSRF)",
        level="Int",
        title="POST-мутация без X-CSRF-Token или с чужим значением → 403",
    ),
    QaTestCaseItem(
        id="TC-AUTH-011",
        requirement_id="REQ-AUTH-04",
        technique="BVA + State Transition",
        level="Int + E2E",
        title="4 попытки → 401; 5-я → 423 Locked; 6-я в окне 300s → 423",
    ),
    QaTestCaseItem(
        id="TC-AUTH-012",
        requirement_id="REQ-AUTH-05",
        technique="State Transition",
        level="Int",
        title="Ротация Refresh и сжигание всей family_id при reuse detection",
    ),
    QaTestCaseItem(
        id="TC-AUTH-013",
        requirement_id="REQ-AUTH-05",
        technique="Concurrency (Race)",
        level="Int",
        title="Два параллельных POST /refresh: ровно 1 успех (200) и 1 отказ (401)",
    ),
    QaTestCaseItem(
        id="TC-AUTH-014",
        requirement_id="REQ-AUTH-06",
        technique="State Transition",
        level="Int",
        title="После /logout access_jti попадает в revoked_access_tokens → 401",
    ),
    QaTestCaseItem(
        id="TC-AUTH-015",
        requirement_id="REQ-AUTH-07",
        technique="Positive + E2E",
        level="Int + E2E",
        title="Мультисессии в 2 окнах Edge: отзыв 2-й сессии мгновенно выбивает её",
    ),
    QaTestCaseItem(
        id="TC-AUTH-016",
        requirement_id="REQ-AUTH-07",
        technique="Security (BOLA)",
        level="Int",
        title="Отзыв чужой сессии от Client A → 404/403",
    ),
    QaTestCaseItem(
        id="TC-AUTH-017",
        requirement_id="REQ-AUTH-08",
        technique="State Transition (2FA)",
        level="Int + E2E",
        title="Подключение TOTP, 8 одноразовых recovery-кодов, MFA_CHALLENGE вход",
    ),
    QaTestCaseItem(
        id="TC-AUTH-018",
        requirement_id="REQ-AUTH-09",
        technique="Decision Table (RBAC)",
        level="Int + E2E",
        title="Таблица решений 4 ролей × 13 разрешений + блокировка DISABLED",
    ),
    QaTestCaseItem(
        id="TC-AUTH-019",
        requirement_id="REQ-AUTH-10",
        technique="Security (BOLA/IDOR)",
        level="Int",
        title="Запрос чужой заявки GET /api/operations/{id} → 404",
    ),
    QaTestCaseItem(
        id="TC-AUTH-020",
        requirement_id="REQ-AUTH-11",
        technique="BVA + Step-Up Auth",
        level="Int + E2E",
        title="BANK 49999.99 без Step-Up → PENDING; 50000.00 со Step-Up → REVIEW",
    ),
    QaTestCaseItem(
        id="TC-AUTH-021",
        requirement_id="REQ-AUTH-12",
        technique="Security (Audit & DB)",
        level="Int",
        title="Маскирование [REDACTED] и запрет DELETE/UPDATE на audit_logs",
    ),
    QaTestCaseItem(
        id="TC-AUTH-022",
        requirement_id="REQ-AUTH-13",
        technique="Security Headers",
        level="Int",
        title="X-Frame-Options: DENY, nosniff, CSP, no-store на /api/auth/*",
    ),
    QaTestCaseItem(
        id="TC-AUTH-023",
        requirement_id="REQ-AUTH-11",
        technique="BVA + Negative (Crypto)",
        level="Unit + Int + E2E",
        title="Криптоперевод (BTC/ETH/USDT): валидация кошелька, BVA порогов и Step-Up",
    ),
)

DATASET_CATALOG: tuple[tuple[str, str, str, str], ...] = (
    (
        "password_bva",
        "password_bva.json",
        "Граничные значения и классы паролей",
        "BVA (7/8/64/65) + Equivalence Partitioning",
    ),
    (
        "rbac_decision",
        "rbac_decision_table.json",
        "Матрица ролей, прав и статусов аккаунта",
        "Decision Table (4 роли × разрешения × статусы)",
    ),
    (
        "step_up_bva",
        "step_up_bva.json",
        "Пороги Step-Up (Банк и Крипто)",
        "BVA (ниже порога / на пороге / выше порога)",
    ),
    (
        "security_payloads",
        "security_payloads.json",
        "Негативные векторы XSS/SQLi/Mass Assignment/JWT",
        "Error Guessing + Security Abuse Vectors",
    ),
)
