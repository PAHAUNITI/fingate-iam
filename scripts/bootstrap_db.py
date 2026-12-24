from __future__ import annotations

import asyncio
import os
import pathlib
import secrets
import subprocess
import tempfile

import asyncpg


def extract_pg_password(url: str, username: str) -> str:
    prefix = f"{username}:"
    return url.split(prefix, 1)[1].split("@", 1)[0]


async def setup_roles_and_databases(admin_pw: str, app_pw: str) -> None:
    conn = await asyncpg.connect(
        host="127.0.0.1", port=5432, user="postgres", password=admin_pw, database="postgres"
    )
    try:
        role_exists = await conn.fetchval(
            "SELECT 1 FROM pg_roles WHERE rolname = 'fingate_app'"
        )
        if not role_exists:
            escaped_pw = app_pw.replace("'", "''")
            await conn.execute(f"CREATE ROLE fingate_app LOGIN PASSWORD '{escaped_pw}'")
        for dbname in ("fingate_iam", "fingate_iam_test"):
            exists = await conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1", dbname
            )
            if not exists:
                await conn.execute(f'CREATE DATABASE "{dbname}"')
    finally:
        await conn.close()


async def enforce_least_privilege(admin_pw: str, dbname: str) -> None:
    conn = await asyncpg.connect(
        host="127.0.0.1", port=5432, user="postgres", password=admin_pw, database=dbname
    )
    try:
        await conn.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO fingate_app"
        )
        await conn.execute(
            "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO fingate_app"
        )
        await conn.execute("REVOKE UPDATE, DELETE ON audit_logs FROM fingate_app")
        await conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    finally:
        await conn.close()


def main() -> None:
    root = pathlib.Path(__file__).resolve().parents[1]
    pg_bin = root / "tools" / "pgsql" / "bin"
    pg_data = root / "pgdata"
    pg_log = root / "reports" / "postgres.log"
    pg_log.parent.mkdir(parents=True, exist_ok=True)
    env_path = root / ".env"

    if env_path.exists():
        lines = dict(
            line.split("=", 1)
            for line in env_path.read_text(encoding="utf-8").splitlines()
            if "=" in line and not line.strip().startswith("#")
        )
        admin_pw = extract_pg_password(lines["MIGRATION_DATABASE_URL"], "postgres")
        app_pw = extract_pg_password(lines["DATABASE_URL"], "fingate_app")
    else:
        admin_pw = secrets.token_urlsafe(24)
        app_pw = secrets.token_urlsafe(24)
        jwt_secret = secrets.token_urlsafe(48)
        env_path.write_text(
            "\n".join(
                [
                    "APP_ENV=development",
                    "APP_HOST=127.0.0.1",
                    "APP_PORT=8000",
                    "APP_BASE_URL=http://127.0.0.1:8000",
                    f"DATABASE_URL=postgresql+asyncpg://fingate_app:{app_pw}@127.0.0.1:5432/fingate_iam",
                    f"TEST_DATABASE_URL=postgresql+asyncpg://fingate_app:{app_pw}@127.0.0.1:5432/fingate_iam_test",
                    f"MIGRATION_DATABASE_URL=postgresql+asyncpg://postgres:{admin_pw}@127.0.0.1:5432/fingate_iam",
                    f"JWT_SECRET_KEY={jwt_secret}",
                    "JWT_ALGORITHM=HS256",
                    "ACCESS_TOKEN_TTL_SECONDS=900",
                    "REFRESH_TOKEN_TTL_SECONDS=604800",
                    "MFA_CHALLENGE_TTL_SECONDS=300",
                    "COOKIE_SECURE=false",
                    "COOKIE_SAMESITE=strict",
                    "LOCKOUT_MAX_ATTEMPTS=5",
                    "LOCKOUT_DURATION_SECONDS=300",
                    "STEP_UP_AMOUNT_THRESHOLD=50000.00",
                    "STEP_UP_WINDOW_SECONDS=300",
                    "CORS_ALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173",
                    "",
                ]
            ),
            encoding="utf-8",
        )

    if not (pg_data / "PG_VERSION").exists():
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as tf:
            tf.write(admin_pw)
            pwfile = tf.name
        try:
            subprocess.run(
                [
                    str(pg_bin / "initdb.exe"),
                    "-D",
                    str(pg_data),
                    "-U",
                    "postgres",
                    "-E",
                    "UTF8",
                    "--locale=C",
                    "--auth=scram-sha-256",
                    f"--pwfile={pwfile}",
                ],
                check=True,
            )
        finally:
            os.unlink(pwfile)
        (pg_data / "pg_hba.conf").write_text(
            "host all all 127.0.0.1/32 scram-sha-256\nhost all all ::1/128 scram-sha-256\n",
            encoding="utf-8",
        )

    status = subprocess.run(
        [str(pg_bin / "pg_ctl.exe"), "-D", str(pg_data), "status"],
        capture_output=True,
        encoding="cp866",
        errors="replace",
    )
    if status.returncode != 0:
        subprocess.run(
            [
                str(pg_bin / "pg_ctl.exe"),
                "-D",
                str(pg_data),
                "-l",
                str(pg_log),
                "-o",
                "-h 127.0.0.1 -p 5432",
                "start",
            ],
            check=True,
        )

    asyncio.run(setup_roles_and_databases(admin_pw, app_pw))

    alembic_exe = str(root / ".venv" / "Scripts" / "alembic.exe")
    for dbname in ("fingate_iam", "fingate_iam_test"):
        mig_env = os.environ.copy()
        mig_env["MIGRATION_DATABASE_URL"] = (
            f"postgresql+asyncpg://postgres:{admin_pw}@127.0.0.1:5432/{dbname}"
        )
        subprocess.run(
            [alembic_exe, "-c", str(root / "backend" / "alembic.ini"), "upgrade", "head"],
            cwd=str(root),
            env=mig_env,
            check=True,
        )
        asyncio.run(enforce_least_privilege(admin_pw, dbname))

    print("BOOTSTRAP_POSTGRES_AND_ALEMBIC_OK")


if __name__ == "__main__":
    main()
