from __future__ import annotations

from enum import StrEnum


class RoleCode(StrEnum):
    CLIENT = "Client"
    OPERATOR = "Operator"
    COMPLIANCE = "Compliance"
    ADMIN = "Admin"


class AccountStatus(StrEnum):
    ACTIVE = "ACTIVE"
    LOCKED = "LOCKED"
    DISABLED = "DISABLED"


class PermissionCode(StrEnum):
    OPERATIONS_CREATE = "operations:create"
    OPERATIONS_READ_OWN = "operations:read_own"
    OPERATIONS_READ_ALL = "operations:read_all"
    OPERATIONS_REVIEW_STANDARD = "operations:review_standard"
    OPERATIONS_REVIEW_FLAGGED = "operations:review_flagged"
    SESSIONS_MANAGE_OWN = "sessions:manage_own"
    SESSIONS_READ_ANY = "sessions:read_any"
    SESSIONS_REVOKE_ANY = "sessions:revoke_any"
    MFA_MANAGE_OWN = "mfa:manage_own"
    AUDIT_READ = "audit:read"
    USERS_READ = "users:read"
    USERS_MANAGE = "users:manage"
    ROLES_ASSIGN = "roles:assign"


ROLE_PERMISSIONS_MATRIX: dict[RoleCode, frozenset[PermissionCode]] = {
    RoleCode.CLIENT: frozenset(
        {
            PermissionCode.OPERATIONS_CREATE,
            PermissionCode.OPERATIONS_READ_OWN,
            PermissionCode.SESSIONS_MANAGE_OWN,
            PermissionCode.MFA_MANAGE_OWN,
        }
    ),
    RoleCode.OPERATOR: frozenset(
        {
            PermissionCode.OPERATIONS_READ_ALL,
            PermissionCode.OPERATIONS_REVIEW_STANDARD,
            PermissionCode.SESSIONS_MANAGE_OWN,
            PermissionCode.MFA_MANAGE_OWN,
        }
    ),
    RoleCode.COMPLIANCE: frozenset(
        {
            PermissionCode.OPERATIONS_READ_ALL,
            PermissionCode.OPERATIONS_REVIEW_FLAGGED,
            PermissionCode.AUDIT_READ,
            PermissionCode.SESSIONS_READ_ANY,
            PermissionCode.SESSIONS_MANAGE_OWN,
            PermissionCode.MFA_MANAGE_OWN,
        }
    ),
    RoleCode.ADMIN: frozenset(
        {
            PermissionCode.USERS_READ,
            PermissionCode.USERS_MANAGE,
            PermissionCode.ROLES_ASSIGN,
            PermissionCode.SESSIONS_READ_ANY,
            PermissionCode.SESSIONS_REVOKE_ANY,
            PermissionCode.SESSIONS_MANAGE_OWN,
            PermissionCode.MFA_MANAGE_OWN,
            PermissionCode.AUDIT_READ,
        }
    ),
}

ROLE_DESCRIPTIONS: dict[RoleCode, tuple[str, str]] = {
    RoleCode.CLIENT: ("Клиент", "Создание финтех-операций и управление личной безопасностью"),
    RoleCode.OPERATOR: ("Оператор", "Обработка стандартных клиентских заявок"),
    RoleCode.COMPLIANCE: ("Комплаенс-офицер", "Проверка AML-флагов и аудит инцидентов ИБ"),
    RoleCode.ADMIN: ("Администратор IAM", "Управление ролями, статусами и сессиями пользователей"),
}

PERMISSION_DESCRIPTIONS: dict[PermissionCode, str] = {
    PermissionCode.OPERATIONS_CREATE: "Создание заявок на финтех-перевод",
    PermissionCode.OPERATIONS_READ_OWN: "Просмотр собственных операций",
    PermissionCode.OPERATIONS_READ_ALL: "Просмотр всех клиентских операций",
    PermissionCode.OPERATIONS_REVIEW_STANDARD: "Одобрение/отклонение стандартных заявок",
    PermissionCode.OPERATIONS_REVIEW_FLAGGED: "Рассмотрение подозрительных AML-операций",
    PermissionCode.SESSIONS_MANAGE_OWN: "Просмотр и отзыв своих активных сессий",
    PermissionCode.SESSIONS_READ_ANY: "Просмотр сессий пользователей для расследований",
    PermissionCode.SESSIONS_REVOKE_ANY: "Принудительный отзыв сессий любого пользователя",
    PermissionCode.MFA_MANAGE_OWN: "Настройка и отключение 2FA (TOTP)",
    PermissionCode.AUDIT_READ: "Чтение системного журнала аудита",
    PermissionCode.USERS_READ: "Просмотр реестра учётных записей",
    PermissionCode.USERS_MANAGE: "Блокировка и разблокировка учётных записей",
    PermissionCode.ROLES_ASSIGN: "Изменение ролей пользователей",
}
