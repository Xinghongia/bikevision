"""FastAPI 入口：应用装配、生命周期、静态资源、SPA 托管。"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .core.config import ACTIVE_MODEL_FILE, DATA_DIR, PROJECT_ROOT, settings
from .core.database import init_db, mark_stale_jobs_failed
from .routers import detect, history, models, stats, system
from .services.detector import init_detector


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    mark_stale_jobs_failed()

    model_path = settings.model_path
    # 显式设置 YOLO_APP_MODEL_PATH 时以环境变量为准（Docker 固定用 ONNX）；
    # 否则沿用页面里切换过的模型。
    if not os.environ.get("YOLO_APP_MODEL_PATH") and ACTIVE_MODEL_FILE.exists():
        saved = ACTIVE_MODEL_FILE.read_text(encoding="utf-8").strip()
        if saved and Path(saved).exists():
            model_path = saved

    init_detector(model_path)
    yield


app = FastAPI(
    title="基于 YOLO 的自行车检测系统",
    description="YOLO26n 微调 + FastAPI + React 的自行车检测课程设计",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(detect.router)
app.include_router(history.router)
app.include_router(stats.router)
app.include_router(models.router)
app.include_router(system.router)

app.mount("/media", StaticFiles(directory=DATA_DIR), name="media")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": app.version}


DIST_DIR = PROJECT_ROOT / "frontend" / "dist"
if DIST_DIR.exists():
    assets_dir = DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        """生产模式下由后端托管前端，未知路径回退到 index.html。"""
        candidate = (DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(DIST_DIR.resolve()):
            return FileResponse(candidate)
        return FileResponse(DIST_DIR / "index.html")
