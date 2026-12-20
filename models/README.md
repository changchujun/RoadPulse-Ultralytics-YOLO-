# 模型权重说明

权重文件不提交到 Git（上游 `.gitignore` 也忽略 `*.pt`）。默认运行命令与应用会自动使用
本目录的 `yolo26s.pt`；若文件不存在，Ultralytics 会尝试从官方发布页下载。

## RoadPulse 默认模型

| 项目 | 值 |
| --- | --- |
| 权重 | `yolo26s.pt`（YOLO26s，COCO 80 类检测预训练权重，任务为 detect） |
| 文件大小 | 20,422,725 字节 |
| SHA-256 | `646f8bc3fe0a656803d95c294f7852321748cb29d13466a1af8862e2db384a1b` |
| 官方 GitHub 发布地址 | <https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s.pt> |
| 官方 Hugging Face 仓库 | <https://huggingface.co/Ultralytics/YOLO26>（文件 `yolo26s.pt`） |

若 Ultralytics 内置下载器因本机证书链报错，可在仓库根目录使用官方 Hugging Face 镜像手动获取：

```powershell
curl.exe -L --fail -o models/yolo26s.pt https://huggingface.co/Ultralytics/YOLO26/resolve/main/yolo26s.pt
(Get-FileHash models/yolo26s.pt -Algorithm SHA256).Hash.ToLower()
```

最后一条命令应输出上面的 SHA-256。不要从来源不明的网盘或第三方镜像下载权重。

## 开发阶段做模型对照时用过的其他权重

`yolo26n.pt`、`yolo11n.pt` 与 `yolo11s.pt` 仅用于报告第 5 节的同条件覆盖率对照，不是
RoadPulse 的运行依赖，未纳入提交，也不影响应用与命令行默认行为。它们同样来自
Ultralytics 官方 GitHub Release / Hugging Face 仓库。

Ultralytics 软件及模型的使用受 AGPL-3.0 与 Ultralytics 自身许可条款约束，详见仓库根目录
`THIRD_PARTY_NOTICES.md`。

