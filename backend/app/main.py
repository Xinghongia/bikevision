"""FastAPI 入口：应用装配、生命周期、静态资源、SPA 托管、可选安全加固。"""

from __future__ import annotations

import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .core.config import ACTIVE_MODEL_FILE, CONF_FILE, DATA_DIR, PROJECT_ROOT, settings
from .core.database import init_db, mark_stale_jobs_failed
from .routers import dataset, detect, history, models, stats, system
from .services.detector import init_detector

RUNS_DIR = PROJECT_ROOT / "ml" / "runs"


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

    detector = init_detector(model_path)
    if CONF_FILE.exists():
        try:
            detector.set_conf(float(CONF_FILE.read_text(encoding="utf-8").strip()))
        except ValueError:
            pass
    yield


app = FastAPI(
    title="基于 YOLO 的自行车检测系统",
    description="YOLO26n 微调 + FastAPI + React 的自行车检测课程设计",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------- 可选安全加固 ----------------------------
# 默认都不启用（api_key 为空、upload_rate_limit 为 0），本机演示行为不变。

_RATE_LOCK = threading.Lock()
_RATE_WINDOW: dict[str, deque[float]] = {}
_RATE_PATHS = (
    "/api/detect/image",
    "/api/detect/batch",
    "/api/detect/video",
    "/api/detect/frame",
)
_PUBLIC_API_PATHS = ("/api/health",)


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _rate_limited(request: Request) -> bool:
    limit = settings.upload_rate_limit
    if limit <= 0:
        return False
    key = _client_key(request)
    now = time.monotonic()
    with _RATE_LOCK:
        window = _RATE_WINDOW.setdefault(key, deque())
        while window and now - window[0] > 60.0:
            window.popleft()
        if len(window) >= limit:
            return True
        window.append(now)
    return False


@app.middleware("http")
async def security_guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path not in _PUBLIC_API_PATHS:
        if settings.api_key:
            provided = request.headers.get("x-api-key") or request.query_params.get("api_key")
            if provided != settings.api_key:
                return JSONResponse(status_code=401, content={"detail": "需要有效的 API Key"})
        if request.method == "POST" and any(path.startswith(prefix) for prefix in _RATE_PATHS):
            if _rate_limited(request):
                return JSONResponse(
                    status_code=429, content={"detail": "请求过于频繁，请稍后再试"}
                )
    return await call_next(request)


app.include_router(detect.router)
app.include_router(history.router)
app.include_router(stats.router)
app.include_router(models.router)
app.include_router(system.router)
app.include_router(dataset.router)

app.mount("/media", StaticFiles(directory=DATA_DIR), name="media")
if RUNS_DIR.exists():
    # 模型评估页展示的混淆矩阵、PR 曲线等训练产物
    app.mount("/evaluation-assets", StaticFiles(directory=RUNS_DIR), name="evaluation-assets")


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
