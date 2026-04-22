from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.settings import get_settings
from app.db.init_db import ensure_bootstrap_admin, init_db
from app.db.session import SessionLocal
from app.routes import (
    admin_dashboard_router,
    analytics_router,
    auth_router,
    menu_items_router,
    orders_router,
    payments_router,
    users_router,
    ws_orders_router,
)
from app.utils.errors import AppError


logger = logging.getLogger("app")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        version="0.1.0",
    )

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        @app.get("/pos", include_in_schema=False)
        def pos() -> FileResponse:
            return FileResponse(str(static_dir / "pos" / "index.html"))

        @app.get("/kitchen", include_in_schema=False)
        def kitchen() -> FileResponse:
            return FileResponse(str(static_dir / "kitchen" / "index.html"))

    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(menu_items_router)
    app.include_router(analytics_router)
    app.include_router(orders_router)
    app.include_router(payments_router)
    app.include_router(admin_dashboard_router)
    app.include_router(ws_orders_router)

    @app.get("/healthz", tags=["system"])
    def healthz() -> dict:
        return {"status": "ok", "environment": settings.environment}

    @app.on_event("startup")
    def on_startup() -> None:
        init_db()
        db = SessionLocal()
        try:
            ensure_bootstrap_admin(db)
        finally:
            db.close()

    return app


app = create_app()

