# syntax=docker/dockerfile:1

# ---------- 前端构建 ----------
FROM node:22-bookworm-slim AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- 运行时：ONNX Runtime，小体积 CPU 镜像 ----------
FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/app/.cache/ultralytics \
    MPLCONFIGDIR=/app/.cache/matplotlib

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements-docker.txt backend/requirements-docker.txt
RUN pip install --no-cache-dir -r backend/requirements-docker.txt

COPY backend/app ./backend/app
COPY ml/weights/*.onnx ./ml/weights/

# 系统信息页需要的小体积指标文件（不打包数据集）
COPY ml/datasets/combined/stats.json ./ml/datasets/combined/stats.json
COPY ml/datasets/cyclist/stats.json ./ml/datasets/cyclist/stats.json
COPY ml/datasets/bicycle/stats.json ./ml/datasets/bicycle/stats.json
COPY ml/runs/compare.json \
     ml/runs/eval_*_metrics.json \
     ./ml/runs/
COPY ml/runs/combined_yolo26n/confusion_matrix.png \
     ml/runs/combined_yolo26n/confusion_matrix_normalized.png \
     ml/runs/combined_yolo26n/BoxPR_curve.png \
     ml/runs/combined_yolo26n/BoxF1_curve.png \
     ml/runs/combined_yolo26n/results.png \
     ./ml/runs/combined_yolo26n/
COPY ml/runs/cyclist_yolo26n/confusion_matrix.png \
     ml/runs/cyclist_yolo26n/BoxPR_curve.png \
     ml/runs/cyclist_yolo26n/results.png \
     ./ml/runs/cyclist_yolo26n/

COPY --from=frontend /build/frontend/dist ./frontend/dist

RUN useradd --create-home --uid 1000 app \
    && mkdir -p backend/data .cache \
    && chown -R app:app /app
USER app

ENV YOLO_APP_DEVICE=cpu \
    YOLO_APP_MODEL_PATH=/app/ml/weights/combined_yolo26n_best.onnx

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

WORKDIR /app/backend
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
