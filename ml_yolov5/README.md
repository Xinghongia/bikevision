# ml_yolov5 —— 自行车 2 类 YOLOv5 独立训练目录

本目录与主项目 `ml/`（YOLO26n 单类自行车检测）独立，不改原项目。
任务：用 YOLOv5 做 2 类目标检测——`0: mountain_bike`（山地车）/ `1: road_city_bike`（公路 / 城市车）。

完整文档在 `ml_yolov5/docs/`：
- [`docs/2026-12-27-22-31-YOLOv5自行车分类训练代码讲解.md`](docs/2026-12-27-22-31-YOLOv5自行车分类训练代码讲解.md)：目录结构、算法讲解、批次结果解读
- [`docs/2026-12-28-08-52-YOLOv5训练记录-数据集过程代码与结果位置.md`](docs/2026-12-28-08-52-YOLOv5训练记录-数据集过程代码与结果位置.md)：训练记录——数据集、训练过程、训练代码、结果位置详解

本 README 是摘要与速查。

## 目录结构

```
ml_yolov5/
├── README.md                      本说明
├── docs/                          两份文档：训练代码与算法讲解、训练记录（数据集/过程/代码/结果位置）
├── build_dataset_full.py          全量建库：dataset/（971 张 / 1825 框，7:2:1 按图分层，seed=0）
├── build_balanced_train.py        山地车过采样：dataset_balanced/（train 1039 张，两类约 1:2）
├── train_2cls.py                  训练包装脚本（调 yolov5/train.py；默认 epochs 60 / patience 20；--hyp 可传超参）
├── demo_predict.py                演示脚本：少量 test 图推理 → 黑色检测框 + 黑底白字标签（类别 置信度）→ demo/
├── run_demo.bat                   演示一键启动脚本（双击即可，自动用项目根目录 .venv 的 Python）
├── demo/                          演示输出（2 张山地车 + 3 张公路城市车）：1_1109 / 1_283 / 1_152 / 1_178 / 1_1150 的 _demo.jpg + preview.jpg
├── hyps/hyp_2cls_bal_lowlr.yaml   批次 2 超参：lr0=0.001、warmup_epochs=1.0
├── weights/
│   ├── yolov5s.pt                 COCO 预训练权重（官方 v7.0 release）
│   ├── bike_yolov5s_2cls_best.pt  批次 0 最佳权重（主结果）
│   ├── bike_yolov5s_2cls_bal_best.pt  批次 1 最佳权重
│   └── bike_yolov5s_2cls_bal2_best.pt 批次 2 最佳权重
├── raw/samuel_bicycle/bicycle/    原始 971 张 jpg + labels/ 971 个原标签（只读）
├── labeling/
│   ├── make_sheets.py             生成 boxes.json + 46 页联系表
│   ├── boxes.json                 1825 个框：[{id, image, cx, cy, w, h, short_side}]
│   ├── sheets/sheet_00..45.jpg    46 页联系表（40 框/页，#0~#1824）
│   ├── labels_raw.txt             打标记录 sheet_00–07
│   ├── labels_part_08-17.txt      打标记录 sheet_08–17
│   ├── labels_part_18-27.txt      打标记录 sheet_18–27
│   ├── labels_part_28-36.txt      打标记录 sheet_28–36
│   ├── labels_part_37-45.txt      打标记录 sheet_37–45
│   └── labels_final.json          合并后的 1825 条最终标签
├── dataset/                       全量数据集（批次 0 用；批次 1、2 的 val/test）
│   ├── images/{train,val,test}/   679 / 195 / 97 张原图
│   ├── labels/{train,val,test}/   同名 txt：每行 cls cx cy w h
│   ├── data.yaml                  path / train / val / test / nc=2 / names
│   ├── manifest.csv               971 行逐图清单：filename, split, n_boxes, n_mountain, n_road
│   └── stats.json                 统计数字
├── dataset_balanced/              过采样数据集（批次 1、2 用）
│   ├── images/train/              1039 张（含山地车图×5 硬链接）
│   ├── labels/train/              1039 个同名 txt
│   └── data_bal.yaml              train=本目录；val/test=dataset/images/{val,test}
├── runs/
│   ├── train_log.txt              批次 0 训练日志
│   ├── train_bal_log.txt          批次 1 训练日志
│   ├── train_bal2_log.txt         批次 2 训练日志
│   ├── bike_yolov5s_2cls/         批次 0 训练输出（weights/、results.csv/png、曲线、混淆矩阵、batch 图）
│   ├── bike_yolov5s_2cls_bal/     批次 1 训练输出
│   ├── bike_yolov5s_2cls_bal2/    批次 2 训练输出
│   ├── val/best_on_test/          批次 0 在 test 上的评估输出
│   ├── val/bal_on_test/           批次 1 在 test 上的评估输出
│   ├── val/bal2_on_test/          批次 2 在 test 上的评估输出
│   ├── detect/test_pred/          批次 0 对 97 张 test 图的推理（97 jpg + labels/ 95 txt）
│   └── detect/bal_test_pred/      批次 1 对 97 张 test 图的推理
└── yolov5/                        官方 YOLOv5 源码（commit 34710d5，未改）
```

## 数据集

- 来源：Kaggle `samuelayman/bicycle`（971 张街景、1825 个框、Apache 2.0），原标注只有 1 类。
- 1825 个框逐框人工打标：`mountain_bike` 163 框（8.9%，103 张图）/ `road_city_bike` 1662 框（91.1%）。
- `dataset/` 全部使用 971 张 / 1825 框（不裁图不丢框），按图片分层 7:2:1：

| split | 图片 | 框 | 山地车框 | 公路城市车框 | 含山地车的图 |
|---|---|---|---|---|---|
| train | 679 | 1275 | 114 | 1161 | 72 |
| val | 195 | 378 | 35 | 343 | 21 |
| test | 97 | 172 | 14 | 158 | 10 |
| 合计 | 971 | 1825 | 163 | 1662 | 103 |

- `dataset_balanced/`：train 1039 张（山地车 684 框 / 公路城市车 1316 框 ≈ 1:2），val/test 同 `dataset/`。

## 训练批次

| 批次 | 名称 | 训练代码 / 命令 | 数据 | 起点权重 | 轮数 / 最佳 | val mAP50 | test mAP50 |
|---|---|---|---|---|---|---|---|
| 0 主结果 | `bike_yolov5s_2cls` | `train_2cls.py` 默认参数 | `dataset/data.yaml` | `weights/yolov5s.pt` | 47 轮 / ep26 | **0.432** | 0.428 |
| 1 过采样 | `bike_yolov5s_2cls_bal` | `yolov5/train.py --epochs 20 --patience 8` | `dataset_balanced/data_bal.yaml` | 批次 0 best.pt | 9 轮 / ep0 | 0.413 | 0.464 |
| 2 低学习率 | `bike_yolov5s_2cls_bal2` | 同上 + `--hyp hyps/hyp_2cls_bal_lowlr.yaml --epochs 15 --patience 5` | `dataset_balanced/data_bal.yaml` | 批次 0 best.pt | 7 轮 / ep1 | 0.420 | **0.466** |

test 逐类（97 张 / 172 框）：

| 批次 | all P / R / mAP50 / mAP50-95 | mountain_bike P / R / mAP50 | road_city_bike mAP50 |
|---|---|---|---|
| 0 | 0.510 / 0.355 / 0.428 / 0.300 | 0.291 / 0.0714 / 0.141 | 0.714 |
| 1 | 0.469 / 0.481 / 0.464 / 0.326 | 0.215 / 0.286 / 0.178 | 0.750 |
| 2 | 0.385 / 0.619 / 0.466 / 0.328 | 0.203 / 0.429 / 0.189 | 0.744 |

## 常用命令

```powershell
# 建数据集 / 过采样
python ml_yolov5/build_dataset_full.py
python ml_yolov5/build_balanced_train.py

# 批次 0（主结果）
python ml_yolov5/train_2cls.py --epochs 60 --patience 20 --batch 8 --imgsz 640 --device 0 --workers 0

# test 评估（以批次 0 为例；批次 1、2 换 --data 与 --name）
cd ml_yolov5/yolov5
python val.py --data F:/2026project/YOLO/ml_yolov5/dataset/data.yaml `
  --weights F:/2026project/YOLO/ml_yolov5/runs/bike_yolov5s_2cls/weights/best.pt `
  --task test --imgsz 640 --device 0 --workers 0 `
  --project F:/2026project/YOLO/ml_yolov5/runs/val --name best_on_test --exist-ok --verbose

# 推理（以批次 0 为例）
python detect.py --weights F:/2026project/YOLO/ml_yolov5/runs/bike_yolov5s_2cls/weights/best.pt `
  --source F:/2026project/YOLO/ml_yolov5/dataset/images/test --img 640 --device 0 --conf-thres 0.25 `
  --project F:/2026project/YOLO/ml_yolov5/runs/detect --name test_pred --exist-ok

# 演示脚本（黑色检测框 + 类别置信度，输出 ml_yolov5/demo/）
# 必须用项目虚拟环境 .venv 的 Python，不能直接用系统 python（会缺少依赖并触发自动下载）
.venv\Scripts\python.exe ml_yolov5\demo_predict.py
.venv\Scripts\python.exe ml_yolov5\demo_predict.py --weights ml_yolov5\weights\bike_yolov5s_2cls_best.pt --images 1_1109.jpg 1_152.jpg
# 或一键脚本（可双击）
ml_yolov5\run_demo.bat
```

批次 1、2 的完整训练命令见上述讲解文档 4.3、4.4 节。

## 注意

- `yolov5/` 为官方源码原样 clone；依赖 `ultralytics` 工具函数（环境已装 ultralytics 8.4.211）。
- 类别不平衡（1:10.2），标签为人工看图判断；批次 0 山地车几乎没学会（test R 0.0714），
  过采样批次 test 有提升但 val 未超过批次 0。精度数字仅代表本次实验设置。
- Docker 部署（镜像里只有 onnxruntime，没有 torch）：3 份 best 权重另外导出成 ONNX 放在
  `ml/weights/bike_yolov5s_2cls{,_bal,_bal2}_best.onnx`（`yolov5/export.py --imgsz 640 --include onnx --opset 17 --simplify`，
  输入 1×3×640×640，输出 1×25200×7，元数据 names）；本目录不放 .onnx。后端 ONNX 分支按
  「列数 = 5 + 类别数」识别 YOLOv5 格式（置信度 = obj × cls），与 Ultralytics 的「4 + 类别数」区分。
