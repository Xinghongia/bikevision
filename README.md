# BikeVision · 基于 YOLO 的自行车检测系统

课程设计项目：用 YOLO26 检测图片 / 视频中的自行车，包含完整前后端、训练流水线、历史记录与统计看板。

## 功能

- **图片检测**：原图叠加检测框、逐框明细、置信度分级筛选、下载标注图、复制 JSON
- **批量检测**：一次最多 12 张，合并成单次推理
- **视频检测**：后台异步任务、进度轮询、可取消，输出浏览器可播放的 H.264
- **历史记录**：搜索、筛选、排序、批量删除、详情查看、CSV 导出
- **统计看板**：今天 / 7 / 14 / 30 天 / 自定义区间，趋势、置信度、每图数量、模型对比
- **模型中心**：多权重切换，带适用场景与准确率
- **界面**：深浅色主题、侧栏收缩、命令面板（Ctrl+K）

## 技术栈

| 层 | 技术 |
|---|---|
| 模型 | Ultralytics YOLO26n（微调） |
| 推理 | 本地 `.pt` 走 PyTorch；Docker 走 ONNX Runtime（同一权重导出） |
| 后端 | FastAPI + Uvicorn + SQLite（分层：core / repositories / services / routers） |
| 前端 | Vite + React 19 + TypeScript + Ant Design 6 + ECharts 6 |
| 视频 | OpenCV + imageio-ffmpeg |

## 模型效果

| 测试集 | mAP50 | mAP50-95 |
|---|---:|---:|
| 骑行者 test（1,367 张） | 0.9225 | 0.7493 |
| COCO 普通照片（149 张） | 0.5291 | 0.2905 |
| 合并 test（1,516 张） | 0.8803 | 0.6977 |

与 COCO 官方基线在普通照片上的对比（同协议）：F1 0.686 → 0.726，AP50 0.516 → 0.540。

## 快速启动

前置：Python 3.12、Node 20+、NVIDIA GPU（可选，无 GPU 自动回落 CPU）。

```powershell
# 1. 创建虚拟环境并安装依赖
python -m venv .venv
. .\scripts\env.ps1
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
pip install -r backend\requirements.txt

# 2. 前端依赖
cd frontend; npm install; cd ..

# 3. 模型权重放到 ml/weights/
#    yolo26n.pt（官方）或训练好的 best.pt

# 4. 启动（两个窗口）
.\scripts\dev-backend.ps1     # http://127.0.0.1:8000/docs
.\scripts\dev-frontend.ps1    # http://localhost:5173
```

## Docker 部署（2C2G 小机器）

镜像由 GitHub Actions 自动构建并推送到 GHCR：`ghcr.io/xinghongia/bikevision:latest`。
运行时用 ONNX Runtime（不装 PyTorch），镜像约 300–400MB，空载内存约 200–300MB，2 核 2G 可跑。

```bash
# 服务器上：拉取并启动
docker compose pull
docker compose up -d

# 或不用 compose
docker run -d --name bikevision -p 8000:8000 \
  -v bikevision-data:/app/backend/data \
  --restart unless-stopped \
  ghcr.io/xinghongia/bikevision:latest
```

访问 `http://服务器IP:8000`。SQLite、上传文件和检测结果都保存在 `bikevision-data` 卷里。

- 如果 GHCR 包还是私有，先 `docker login ghcr.io -u Xinghongia`，密码用带 `read:packages` 权限的 GitHub PAT。
- 更新镜像：`docker compose pull && docker compose up -d`。
- 手动触发构建：GitHub 仓库 Actions → Build Docker Image → Run workflow。
- 本地开发仍用 `.pt` + PyTorch；Docker 镜像只带 `ml/weights/*.onnx`。

## 训练

```powershell
. .\scripts\env.ps1

# 1. 下载骑行者数据集（2.2GB，无需账号）
python ml/scripts/download_cyclist_dataset.py
python ml/scripts/prepare_cyclist_dataset.py

# 2. 抽取 COCO train2017 中的自行车图（约 3,252 张）
python ml/scripts/prepare_hf_coco_bicycle.py --source val
python ml/scripts/prepare_hf_coco_bicycle.py --source train --delete-shards

# 3. 合并两套数据
python ml/scripts/build_combined_dataset.py

# 4. 微调（8GB 显存建议 batch 8、workers 0）
python ml/scripts/train.py `
  --data ml/datasets/combined/data.yaml `
  --epochs 30 --batch 8 --workers 0 --name combined_yolo26n

# 5. 评估与对比
python ml/scripts/evaluate.py --weights ml/weights/combined_yolo26n_best.pt `
  --data ml/datasets/combined/data.yaml --split test
python ml/scripts/eval_compare.py
python ml/scripts/summarize_training.py --run ml/runs/combined_yolo26n
```

## 数据集

| 用途 | 来源 | 规模 |
|---|---|---|
| 训练（街景） | Kaggle Tsinghua-Daimler Cyclist Detection | 13,674 张 / 22,173 框 |
| 训练（普通照片） | COCO train2017 自行车子集 | 3,252 张 / 7,113 框 |
| 跨领域测试 | COCO val2017 自行车子集 | 149 张 / 314 框 |

数据集不随仓库分发，按上面脚本重新下载生成。

## 目录

```
docs/        项目文档（中文，按时间命名）
ml/          scripts 数据与训练脚本、datasets 数据集、weights 权重、runs 训练输出
backend/     FastAPI 应用（app/core、repositories、services、routers）
frontend/    React + TS 前端（components、features、layout、pages、styles）
scripts/     环境与启动脚本
```

## 说明

- 虚拟环境、缓存、数据集、训练输出均在项目目录内，不占用 C 盘。
- 仓库只保留两份正式权重：`combined_yolo26n_best.pt`（默认）与 `cyclist_yolo26n_best.pt`（对照组）。
- YOLO26 采用 AGPL-3.0 许可证，课设使用请注明。
