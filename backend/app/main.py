from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, settings, validate_production_settings
from app.routers import admin as admin_router
from app.routers import auth as auth_router
from app.routers import cron as cron_router
from app.routers import student as student_router
from app.routers import teacher as teacher_router

DEV_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")


def _mount_frontend(app: FastAPI, dist_dir: Path) -> None:
    index = dist_dir / "index.html"
    if not index.is_file():
        return
    assets = dist_dir / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    root = dist_dir.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(404, "Not found")
        candidate = (root / full_path).resolve()
        if full_path and candidate.is_relative_to(root) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index)


def create_app(app_settings: Settings | None = None) -> FastAPI:
    cfg = app_settings or settings
    problems = validate_production_settings(cfg)
    if problems:
        raise RuntimeError("Refusing to start with unsafe production configuration: " + "; ".join(problems))

    app = FastAPI(title="ClassPulse — Student Performance Tracker", version="1.0.0")

    origins = list(cfg.CORS_ORIGINS)
    if not origins and not cfg.is_production:
        origins = list(DEV_CORS_ORIGINS)
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.include_router(auth_router.router, prefix="/api")
    app.include_router(teacher_router.router, prefix="/api")
    app.include_router(student_router.router, prefix="/api")
    app.include_router(admin_router.router, prefix="/api")
    app.include_router(cron_router.router, prefix="/api")

    @app.get("/api/health")
    def health():
        database = "sqlite" if cfg.DATABASE_URL.startswith("sqlite") else "postgresql"
        return {"status": "ok", "environment": cfg.ENVIRONMENT, "database": database}

    _mount_frontend(app, Path(cfg.FRONTEND_DIST))
    return app


app = create_app()
