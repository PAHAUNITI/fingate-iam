from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.csrf import CsrfProtectionMiddleware
from app.core.errors import AppError
from app.core.security_headers import SecurityHeadersMiddleware
from app.db.seed import seed_rbac_and_demo_users
from app.db.session import create_engine_and_sessionmaker
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.operations.router import router as operations_router
from app.modules.qa.router import router as qa_router
from app.modules.rbac.dependencies import get_db
from app.modules.sessions.router import router as sessions_router
from app.modules.users.router import router as users_router
from app.ports.clock import ClockProvider, SystemClock

FRONTEND_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def _build_lifespan(cfg: Settings, session_factory: async_sessionmaker[AsyncSession] | None):
    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        if session_factory is not None:
            app_instance.state.session_factory = session_factory
            yield
            return

        engine, factory = create_engine_and_sessionmaker(cfg.DATABASE_URL)
        app_instance.state.session_factory = factory
        try:
            async with factory() as seed_session:
                await seed_rbac_and_demo_users(seed_session)
                await seed_session.commit()
            yield
        finally:
            await engine.dispose()

    return lifespan


def _configure_middlewares(app: FastAPI, cfg: Settings) -> None:
    app.add_middleware(CsrfProtectionMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
    )


def _configure_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_errors = [
            {"loc": list(err.get("loc", ())), "msg": err.get("msg"), "type": err.get("type")}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"detail": sanitized_errors},
        )


def _mount_routes_and_spa(app: FastAPI) -> None:
    @app.get("/api/health")
    async def health(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
        await db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "up"}

    app.include_router(auth_router)
    app.include_router(sessions_router)
    app.include_router(operations_router)
    app.include_router(qa_router)
    app.include_router(users_router)
    app.include_router(audit_router)

    if FRONTEND_DIST_DIR.exists():
        assets_dir = FRONTEND_DIST_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="spa-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str) -> FileResponse:
            if full_path == "api" or full_path.startswith("api/"):
                raise AppError("Endpoint not found", code="NOT_FOUND", status_code=404)
            return FileResponse(FRONTEND_DIST_DIR / "index.html")


def create_app(
    settings: Settings | None = None,
    clock: ClockProvider | None = None,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    app = FastAPI(
        title="FinGate IAM API",
        version="1.0.0",
        lifespan=_build_lifespan(cfg, session_factory),
        docs_url="/api/docs" if cfg.APP_ENV != "production" else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if cfg.APP_ENV != "production" else None,
    )
    app.state.settings = cfg
    app.state.clock = clock or SystemClock()
    if session_factory is not None:
        app.state.session_factory = session_factory

    _configure_middlewares(app, cfg)
    _configure_exception_handlers(app)
    _mount_routes_and_spa(app)
    return app


app = create_app()
