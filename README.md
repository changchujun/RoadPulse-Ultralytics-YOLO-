# RoadPulse

**基于 Ultralytics YOLO 的视频车辆分向计数与流量统计系统**

计算机视觉课程实践项目 · v0.1.0 · [GitHub 仓库](https://github.com/changchujun/RoadPulse-Ultralytics-YOLO-)

![RoadPulse 在真实浏览器中的运行结果：4 次过线事件，向下 2、向上 2、跟踪轨迹 ID 4](docs/images/app_results.png)

RoadPulse 以开源项目 [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) `v8.4.250` 的完整源码为基线，在模型检测与多目标跟踪之上**自主设计并实现了一个应用层**：读取交通视频和场景 JSON，逐帧定位车辆锚点，按自定义监测区域过滤，判断车辆相对有向计数线的越线方向，去重计数并输出标注视频、逐事件日志和可追溯报表。它不是只运行上游示例程序，也不是对 Ultralytics 的官方发行版。

> 本项目为非官方课程作品，与 Ultralytics、Intel 均无隶属或背书关系。许可证与素材署名见[第三方声明](THIRD_PARTY_NOTICES.md)及[样例来源](sample_data/PROVENANCE.md)。

## 提交物导航

| 提交项 | 位置 |
| --- | --- |
| GitHub 项目地址 | <https://github.com/changchujun/RoadPulse-Ultralytics-YOLO-> |
| 可运行代码 | 本仓库；核心应用在 [`roadpulse/`](roadpulse)，界面入口为 [`app.py`](app.py) |
| 运行演示 | [`demo/RoadPulse_运行演示.mp4`](demo/RoadPulse_运行演示.mp4)（约 2 分钟，1920×1080，含真实界面截图、完整标注视频、烧录字幕与合成旁白） |
| 真实运行输出 | [`demo/demo_run/annotated.mp4`](demo/demo_run/annotated.mp4)、[`events.csv`](demo/demo_run/events.csv)、[`summary.csv`](demo/demo_run/summary.csv)、[`summary.json`](demo/demo_run/summary.json) |
| 实验报告 | [`report/RoadPulse_实验报告.docx`](report/RoadPulse_实验报告.docx)（可编辑 Word）与[同名 PDF](report/RoadPulse_实验报告.pdf) |
| 快速复现 | 见下文“快速开始”和“命令行运行” |

## 功能亮点

- **自定义场景**：在一个 JSON 中定义多个归一化 ROI 多边形、多条有向计数线、正反方向名称、车辆类别和锚点方式。界面可实时预览区域与计数线。
- **方向感知计数**：根据前后两帧锚点与有向直线的符号侧变化判断越线；箭头指向正向。水平从左到右的线，轨迹从上方穿到下方为正方向（画面 y 轴向下）。
- **可解释的去重**：事件主键为 `(line_id, track_id, direction)`，同一条轨迹同一条线同方向只计一次；反向返回可单独计数；缺测超过阈值时重置历史以免跨大间隔误连。多线分别统计，不把跨线合计误称为“唯一车辆数”。
- **完整产物**：输出带检测框、置信度、跟踪 ID、锚点、ROI、计数线和实时统计侧栏的 H.264 标注视频；同时导出逐事件 CSV、长表汇总 CSV、带版本/参数/文件 SHA-256 的 JSON 报告。
- **可操作界面**：中文 Streamlit 应用支持内置样例或上传视频、置信度/IoU/推理尺寸/跟踪器调节、配置 JSON 编辑、进度显示、结果卡片、车型×方向和 5 秒时间分布图、事件明细表与一键下载。
- **可验证工程**：26 个自动化测试覆盖几何、方向、去重、ROI、多线、缺帧、配置校验和导出；命令行与应用均完成真实视频运行验证。

### 相对上游示例，新增了什么

上游项目提供 YOLO 检测/跟踪框架，并在 `ultralytics/solutions/object_counter.py` 提供单区域的 IN/OUT 计数示例。RoadPulse **没有修改上游模型与训练代码**，而是针对“多断面、自定义方向、可导出、可复现”的课程任务，自主实现了下表能力：

| 能力 | 上游基线 | RoadPulse 新增应用层 |
| --- | --- | --- |
| 车辆检测、跟踪 ID | YOLO26 检测、ByteTrack | 直接复用，不声称自研 |
| 计数断面 | ObjectCounter 单组区域/线性区域，`counted_ids` 按轨迹去重 | 多条有向线独立统计；`(line, track, direction)` 去重，支持反向返回事件 |
| 区域过滤 | 对计数区域本身做进入/离开判断 | ROI 与计数线解耦，按轨迹线段与线的交点是否在关联 ROI 内过滤 |
| 输出 | 屏幕计数与 `SolutionResults` | H.264 标注视频独立统计侧栏、事件日志 CSV、汇总 CSV、版本化 JSON |
| 交互 | 上游示例/命令 | 自研中文 Streamlit 应用、JSON 场景预览、参数调节、图表、事件表与下载 |
| 工程保障 | 上游测试体系 | RoadPulse 几何/计数/导出的 26 个自动化测试与真实样例实验 |

详见实验报告第 2、3、5 节。

## 演示与结果

演示视频：[`demo/RoadPulse_运行演示.mp4`](demo/RoadPulse_运行演示.mp4)（1 分 59.6 秒，1920×1080，H.264/AAC）。它由真实浏览器操作截图（应用首页 → 点击开始分析 → 进度 → 结果）与 RoadPulse 真实输出的完整标注视频合成，烧录字幕说明每一步在做什么；普通话旁白由 Windows 本地语音合成（Microsoft Huihui）生成，不是真人录音。另附[旁白 SRT](demo/RoadPulse_运行演示_旁白.srt)与[字幕与旁白稿](demo/字幕与旁白稿.md)。

主样例是 Intel IoT DevKit Sample Videos 的 CC BY 4.0 俯拍道路视频 `car-detection.mp4`：768×432、12.5 FPS、377 帧、30.16 秒。默认配置在画面中央 `y=0.5` 设置一条从左到右的计数线，从上方驶向下方记为“向下”（正向），反之记为“向上”（反向）。

![标注视频真实帧：第 198 帧两辆车分别向下、向上穿过计数线，实时面板显示向下 1、向上 2，累计 3](docs/images/annotated_16s.png)

**默认配置最终结果：4 次过线事件，向下 2、向上 2，车型均为汽车；4 条轨迹各自只计一次。** 逐帧人工核对为同一结论。

| 事件序号 | 视频时间（秒） | 帧序号 | 轨迹 ID | 车型（COCO） | 计数线 | 方向 |
| ---: | ---: | ---: | ---: | --- | --- | --- |
| 1 | 7.04 | 88 | 4 | car | L1 中心断面 | 向上（负向） |
| 2 | 15.84 | 198 | 6 | car | L1 中心断面 | 向下（正向） |
| 3 | 17.68 | 221 | 10 | car | L1 中心断面 | 向上（负向） |
| 4 | 26.16 | 327 | 16 | car | L1 中心断面 | 向下（正向） |

真实的 `summary.json`、`events.csv` 与 `summary.csv` 均在 [`demo/demo_run/`](demo/demo_run)，报告记录了完整实验设置、对照、稳健性、性能与局限。

### 界面截图

左：真实浏览器中的首页与参数区；右：分析运行中。

<p>
  <img src="docs/images/app_home.png" width="47%" alt="RoadPulse 首页：左侧设置来源与置信度，右侧为样例道路的 ROI、有向计数线预览和功能说明">
  <img src="docs/images/app_running.png" width="51%" alt="RoadPulse 运行中界面：显示正在分析视频与已处理 61 帧进度">
</p>

![结果总览：标注视频、分向统计与本次运行信息](docs/images/app_charts.png)

![事件明细表：4 条越线事件的时间、帧序号、轨迹 ID、车型、计数线与方向](docs/images/app_events.png)

## 快速开始

### 1. 环境要求

- 实测环境：Windows 11、Python 3.12.15、FFmpeg 9.1、NVIDIA GeForce RTX 4060 Laptop GPU（8 GB）、CUDA 13.0 版 PyTorch 2.14.1。
- 也支持 CPU 推理；本次 CPU 端到端处理约 11.7 FPS，GPU 约 31–37 FPS（受运行波动影响）。无 NVIDIA 显卡时安装对应平台的 CPU 版 PyTorch 即可。
- FFmpeg 须在 `PATH` 中（标注视频用 libx264 编码），首次获取权重需要网络；准备好权重后可离线运行。

### 2. 安装

在仓库根目录执行（PowerShell 示例，`py -3.12` 可换成你的 Python 3.12 解释器）：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip

# 可选：NVIDIA GPU。本机实测为 cu130 版本；如驱动/CUDA 不同，请按 PyTorch 官方选择页调整。
.\.venv\Scripts\python.exe -m pip install torch==2.14.1+cu130 torchvision==0.29.1+cu130 --index-url https://download.pytorch.org/whl/cu130

# 安装当前仓库中的 Ultralytics 基线（可编辑模式），再安装 RoadPulse 应用层依赖
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pip install -r requirements-app.txt
```

本次安装由 `uv` 完成，`pip` 命令为等价的标准安装方式。`requirements-app.txt` 固定了 `streamlit==1.68.0` 与跟踪所需 `lap==0.5.14`。开发与测试工具见 `requirements-dev.txt`。

### 3. 模型权重

默认权重是官方 `yolo26s.pt`（YOLO26s，COCO 80 类检测），**不提交到 Git**。通常第一次运行时 Ultralytics 会自动下载到 `models/yolo26s.pt`。本次本机内置下载器遇到证书链校验错误，改用官方 Hugging Face 镜像下载并核对了 SHA-256。若你也遇到下载问题：

```powershell
curl.exe -L --fail -o models/yolo26s.pt https://huggingface.co/Ultralytics/YOLO26/resolve/main/yolo26s.pt
(Get-FileHash models/yolo26s.pt -Algorithm SHA256).Hash.ToLower()
# 应为 646f8bc3fe0a656803d95c294f7852321748cb29d13466a1af8862e2db384a1b
```

更多说明与官方 GitHub 地址见 [`models/README.md`](models/README.md)。

### 4. 启动应用

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

浏览器默认打开 `http://localhost:8501`。左侧已选“内置样例”和默认配置；点击“开始分析”，约十余秒后即可看到结果。可点击侧栏左上角双箭头收起设置区，获得全宽结果视图。处理过程在本机完成，上传的视频不会发送到云端。

![RoadPulse 真实运行进度](docs/images/app_running.png)

## 命令行运行

无需启动界面，也可以完整复现本次结果（在仓库根目录执行）：

```powershell
.\.venv\Scripts\python.exe -m roadpulse analyze `
  --source sample_data/car-detection.mp4 `
  --config roadpulse/configs/car_detection_demo.json `
  --model models/yolo26s.pt `
  --output runs/demo
```

实测输出（关键部分）：

```text
RoadPulse 分析完成
  视频：car-detection.mp4  768×432  12.500 FPS  30.16 秒
  设备：cuda:0    处理耗时：12.00 秒    吞吐：31.42 FPS
  过线事件：4    轨迹 ID 数：4
  [L1] 中心断面：向下 2  |  向上 2  |  合计 4
```

`runs/demo/` 中生成四个文件，结构与提交的 [`demo/demo_run/`](demo/demo_run) 一致：

| 文件 | 内容 |
| --- | --- |
| `annotated.mp4` | 1032×432、12.5 FPS、30.16 秒、H.264/yuv420p；左侧是原视频与检测/几何标注，右侧是独立实时计数侧栏 |
| `events.csv` | 逐事件明细：事件序号、帧序号、时间戳、轨迹 ID、车型、计数线、方向（含中文方向标签）及关联 ROI |
| `summary.csv` | 长表：每条线 × 每个方向 × 每个配置类别，含零计数行；便于透视表或后续处理 |
| `summary.json` | 可追溯报告：计数、时间分桶、参数、类别、配置、输入视频 SHA-256、模型权重 SHA-256、软件版本与实测吞吐 |

命令行常用参数：`--conf 0.25`、`--iou 0.45`、`--imgsz 640`、`--tracker bytetrack.yaml`、`--device auto|cpu|cuda:0`、`--no-agnostic-nms`（默认开启跨类别 NMS 去重，避免同一目标因车型分类抖动被重复计为两辆车）、`--bucket-seconds 5`。查看全部参数：

```powershell
.\.venv\Scripts\python.exe -m roadpulse analyze --help
```

## 场景配置

主演示配置在 [`roadpulse/configs/car_detection_demo.json`](roadpulse/configs/car_detection_demo.json)：

```json
{
  "schema_version": 1,
  "name": "双向车流中心断面监测",
  "anchor": "bottom_center",
  "count_classes": ["car", "truck", "bus", "motorcycle"],
  "zones": [
    {"id": "road_all", "name": "道路监测区域",
     "points": [[0.02, 0.02], [0.98, 0.02], [0.98, 0.98], [0.02, 0.98]]}
  ],
  "lines": [
    {"id": "L1", "name": "中心断面",
     "start": [0.06, 0.5], "end": [0.94, 0.5],
     "positive_label": "向下", "negative_label": "向上",
     "zone_ids": ["road_all"]}
  ]
}
```

规则：

1. **坐标归一化**：所有点为 `[x, y]`，取值 0–1，相对原始视频宽高；换分辨率不需要改配置。
2. **有向线与正向**：`start → end` 定义直线方向。像素坐标中 y 向下，正侧是向量 `(-dy, dx)` 所指一侧；锚点从负侧变到正侧记 `positive`，反之记 `negative`。左到右的水平线，正向就是向下。标注视频与首页预览中的黄色箭头指向正向。
3. **锚点**：`bottom_center` 取检测框底边中点，`center` 取框中心；默认前者更接近地面接触点。
4. **区域过滤**：一条线的 `zone_ids` 为空时全画面有效；否则轨迹线段与计数线的交点须位于列出的任一多边形内（边界算在内）。区域可任意配置多个，支持凹多边形。
5. **多线与类别**：每条线独立计数；类别名称必须出现在加载模型 `names` 中。默认模型为 COCO 预训练，不是交通专用检测器，车型误判和漏检限制见报告。

界面左栏“场景配置 · 区域与计数线”可直接编辑 JSON，恢复默认按钮可一键还原。上传自己的视频时，请根据镜头角度重新设定线和 ROI，否则默认线只表示画面中部的通用断面，计数仅具演示意义。

## 项目结构

```text
RoadPulse/
├── app.py                         # 中文 Streamlit 应用入口
├── roadpulse/                     # 自研应用层（本项目新增）
│   ├── cli.py / __main__.py       # 命令行入口
│   ├── config.py                  # 场景配置 dataclass 与校验
│   ├── geometry.py                # 符号侧、有限线段交点、点在多边形
│   ├── counter.py                 # 轨迹观测、ROI 过滤、方向去重状态机
│   ├── drawing.py                 # PIL 标注与原视频右侧独立实时看板
│   ├── reporting.py               # 事件 CSV、汇总、JSON、时间分桶
│   ├── pipeline.py                # YOLO 跟踪 → 计数 → 标注 → 报表 全流程
│   └── configs/                   # 样例场景配置
├── tests/                         # 26 个 RoadPulse 自动化测试
├── sample_data/                   # CC BY 4.0 样例及来源/许可
├── demo/                          # 演示视频与真实运行输出
├── docs/images/                   # 真实界面、结果帧与架构图
├── report/                        # 可编辑 Word 与 PDF 实验报告
├── scripts/build_architecture.py  # 报告架构图生成脚本
├── models/README.md               # 权重官方来源、哈希与下载说明
├── requirements-app.txt           # RoadPulse 额外运行依赖（固定版本）
├── requirements-dev.txt           # pytest、ruff
├── UPSTREAM_README.md             # 上游原 README 留存
├── THIRD_PARTY_NOTICES.md         # 上游归属、AGPL 与素材说明
├── ultralytics/                   # 保留的 Ultralytics 8.4.250 基线源码
└── ...
```

上游的 `ultralytics/`、`docs/`、`examples/`、`tests/` 等源码/文档目录均保留；为安全与清晰起见，课程仓库移除了上游 `.github/` 自动化工作流（避免在自己的仓库误触发上游发布流程），并用本 README 作为项目入口，原 README 另存为 `UPSTREAM_README.md`。本次扩展未修改上游检测/训练核心代码。

## 测试与质量检查

```powershell
$env:YOLO_CONFIG_DIR = "$PWD\runs\ultralytics_config"
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_geometry.py tests/test_counter.py tests/test_config_reporting.py --basetemp runs/pytest_tmp
.\.venv\Scripts\ruff.exe check app.py roadpulse tests/test_geometry.py tests/test_counter.py tests/test_config_reporting.py --select E,F,I,W
```

实测：**26 passed**，检查范围包括：

- 符号侧方向、边界/凹多边形、线段交点参数、有限线外不计数、沿线上移动不计数；
- 同向去重、回穿反向、不同轨迹/类别独立、ROI 交点过滤、缺帧历史重置、多线独立；
- JSON 正常往返与 BOM、非法坐标/不存在 ROI/重复 ID/零面积/重合端点/空类别报错；
- 汇总零填充、非空末尾时间桶保留、空尾桶裁剪、CSV 编码与行数。

真实视频端到端验证：上游官方 `yolo predict` 基线在本机运行成功；RoadPulse 在完整 377 帧上处理成功，计数与逐帧人工观察一致；Streamlit Agent API 与实际 Edge 浏览器均完整跑通“点击开始分析 → 完成 → 切换事件明细”。详见报告。

## 实验结论与局限

- 默认样例上 4 辆车、4 次过线，向下/向上各 2；置信度 0.10–0.65 的 7 档扫描均保持同样 4 个事件与相同事件帧，0.80 才少计一车。
- 为什么默认用 YOLO26s 而不是更小的 YOLO26n：同条件诊断中，YOLO26n 在 377 帧中仅 33 帧有目标框，YOLO26s 有 125 帧；最终 YOLO26s 四辆车全部检出并正确计数，YOLO26n 初版只计到 1 次。模型选择由实验而非预设决定。
- 同视频右半 ROI（`x ≥ 0.35`）对照只保留 2 次向上事件；双断面配置在两条线各计 4 次、总事件 8，而轨迹 ID 仍为 4，验证 ROI 过滤和多线独立计数符合设计，也说明跨线事件不可当唯一车辆数。
- GPU 端到端约 12.00 秒（31.42 FPS），CPU 32.17 秒（11.72 FPS），计数结果一致；具体时间受预热/负载影响。
- **局限**：只有一段主样例并靠人工核对，不是带标注真值的系统精度评测；默认权重为 COCO 预训练，对俯拍/遮挡/小目标/特种车型可能误检或漏检；只按轨迹 ID 去重，若跟踪器 ID 切换会重复计数；锚点越线不能反映变道、压线停留或速度；无训练/微调、无生产级多路视频/实时流/权限管理；AGPL-3.0 对再分发有源码提供等要求，商用前应自行评估。未来可加入交通专用数据微调、Re-ID 去重、多目标标定测速、校准集与置信区间、边缘部署等。

## 许可与致谢

- **代码与模型**：RoadPulse 以 Ultralytics YOLO（AGPL-3.0）为基线，自己的应用层同样按 AGPL-3.0 分发。仓库根目录 [`LICENSE`](LICENSE) 为上游原许可；详见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。
- **样例视频**：Intel IoT DevKit Sample Videos，CC BY 4.0，署名、固定 commit 与 SHA-256 见 [`sample_data/PROVENANCE.md`](sample_data/PROVENANCE.md)；标注派生画面保留相同署名许可。
- 感谢开源社区提供的 Ultralytics、PyTorch、OpenCV、Pillow、Streamlit 与 FFmpeg 等工具。本项目为课程学习和研究演示用途。
