from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import PermissionModel, RoleModel, RolePermissionModel
from app.modules.rbac.constants import (
    PERMISSION_DESCRIPTIONS,
    ROLE_DESCRIPTIONS,
    ROLE_PERMISSIONS_MATRIX,
    PermissionCode,
    RoleCode,
)


async def seed_rbac_and_demo_users(session: AsyncSession) -> None:
    """Idempotently populate roles, permissions, and role_permissions links."""
    existing_perms = {
        perm.code: perm for perm in (await session.execute(select(PermissionModel))).scalars().all()
    }
    for perm_code in PermissionCode:
        if perm_code.value not in existing_perms:
            perm = PermissionModel(
                code=perm_code.value,
                description=PERMISSION_DESCRIPTIONS[perm_code],
            )
            session.add(perm)
            existing_perms[perm_code.value] = perm
    await session.flush()

    existing_roles = {
        role.code: role for role in (await session.execute(select(RoleModel))).scalars().all()
    }
    for role_code in RoleCode:
        if role_code.value not in existing_roles:
            name, desc = ROLE_DESCRIPTIONS[role_code]
            role = RoleModel(code=role_code.value, name=name, description=desc)
            session.add(role)
            existing_roles[role_code.value] = role
    await session.flush()

    existing_links = {
        (link.role_id, link.permission_id)
        for link in (await session.execute(select(RolePermissionModel))).scalars().all()
    }
    for role_code, perms in ROLE_PERMISSIONS_MATRIX.items():
        role_id = existing_roles[role_code.value].id
        for perm_code in perms:
            perm_id = existing_perms[perm_code.value].id
            if (role_id, perm_id) not in existing_links:
                session.add(RolePermissionModel(role_id=role_id, permission_id=perm_id))
    await session.flush()
