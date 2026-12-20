# ruff: noqa: E501
"""Generate the architecture diagram used in the README and experiment report.

Development-only helper (needs matplotlib and a Chinese font). The generated PNG is committed.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "architecture.png"
FONT = FontProperties(fname=r"C:\Windows\Fonts\msyh.ttc")
FONT_BOLD = FontProperties(fname=r"C:\Windows\Fonts\msyhbd.ttc")

INK = "#102A2A"
TEAL = "#0F766E"
TEAL_LIGHT = "#CCFBF1"
TEAL_BG = "#F0FDFA"
AMBER = "#B45309"
AMBER_LIGHT = "#FEF3C7"
SLATE = "#475569"
SLATE_LIGHT = "#E2E8F0"


def box(ax, x, y, w, h, title, body="", *, fill="#FFFFFF", edge="#64748B", title_color=INK, lw=1.8):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.15,rounding_size=1.0",
            facecolor=fill, edgecolor=edge, linewidth=lw, zorder=2
        )
    )
    if body:
        ax.text(x + w / 2, y + h * 0.69, title, ha="center", va="center", fontproperties=FONT_BOLD, fontsize=12.2, color=title_color, zorder=3)
        ax.text(x + w / 2, y + h * 0.30, body, ha="center", va="center", fontproperties=FONT, fontsize=9.5, color=SLATE, linespacing=1.35, zorder=3)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontproperties=FONT_BOLD, fontsize=12.2, color=title_color, zorder=3)


def arrow(ax, p1, p2, color=SLATE, rad=0.0, lw=2.0):
    ax.add_patch(
        FancyArrowPatch(
            p1, p2, arrowstyle="-|>", mutation_scale=15, linewidth=lw,
            color=color, connectionstyle=f"arc3,rad={rad}", shrinkA=2, shrinkB=2, zorder=1
        )
    )


def main():
    fig, ax = plt.subplots(figsize=(16, 9), dpi=150)
    fig.patch.set_facecolor("#F7FAF9")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 57)
    ax.axis("off")

    ax.text(2.5, 54.0, "RoadPulse 系统架构", fontproperties=FONT_BOLD, fontsize=24, color=INK)
    ax.text(2.5, 51.2, "上游 YOLO 检测与跟踪  +  自研方向感知计数、可视化与可追溯报表", fontproperties=FONT, fontsize=12.5, color=SLATE)
    # small legend
    ax.add_patch(FancyBboxPatch((77, 53.25), 2.0, 1.35, boxstyle="round,pad=0.05,rounding_size=0.3", facecolor=SLATE_LIGHT, edgecolor="none"))
    ax.text(80.2, 53.92, "上游 Ultralytics 能力", va="center", fontproperties=FONT, fontsize=10.5, color=SLATE)
    ax.add_patch(FancyBboxPatch((77, 51.25), 2.0, 1.35, boxstyle="round,pad=0.05,rounding_size=0.3", facecolor=TEAL_LIGHT, edgecolor="none"))
    ax.text(80.2, 51.92, "RoadPulse 新增应用层", va="center", fontproperties=FONT, fontsize=10.5, color=TEAL)

    # Inputs
    box(ax, 2, 34, 18, 11, "输入视频", "MP4 / 常见格式\n768×432 · 12.5 FPS 样例", fill="#FFFFFF")
    box(ax, 2, 16, 18, 13, "场景配置 JSON", "监测区域 ROI 多边形\n有向计数线 · 方向标签\n目标类别 · 锚点方式", fill="#FFFFFF")

    # Upstream capability
    ax.add_patch(FancyBboxPatch((24, 32.5), 47, 14.2, boxstyle="round,pad=0.25,rounding_size=1.2", facecolor="#F1F5F9", edgecolor="#94A3B8", linewidth=1.5, linestyle="--", zorder=0))
    ax.text(26, 44.9, "上游 Ultralytics YOLO 8.4.250", fontproperties=FONT_BOLD, fontsize=11, color=SLATE)
    box(ax, 25.5, 34, 21.5, 9.2, "YOLO26s 检测", "车辆检测框 · 置信度 · 车型", fill=SLATE_LIGHT, edge=SLATE, title_color=INK)
    box(ax, 50, 34, 19.5, 9.2, "ByteTrack 跟踪", "为每个检测框分配轨迹 ID", fill=SLATE_LIGHT, edge=SLATE, title_color=INK)
    arrow(ax, (47.2, 38.6), (49.8, 38.6), color=SLATE)

    # Own application layer
    ax.add_patch(FancyBboxPatch((24, 3.5), 54.5, 24.8, boxstyle="round,pad=0.25,rounding_size=1.2", facecolor=TEAL_BG, edgecolor=TEAL, linewidth=1.8, linestyle="--", zorder=0))
    ax.text(26, 26.15, "RoadPulse 自研应用层（本项目新增）", fontproperties=FONT_BOLD, fontsize=12.5, color=TEAL)
    # Four internal stages
    y, w, h = 6.4, 11.4, 15.0
    xs = [26.0, 39.4, 52.8, 66.2]
    box(ax, xs[0], y, w, h, "观测提取", "边界框 → 归一化锚点\n过滤低置信度\n跨帧缺测保护", fill=TEAL_LIGHT, edge=TEAL)
    box(ax, xs[1], y, w, h, "几何判定", "有向直线符号侧\n线段时间参数\nROI 内点判定", fill=TEAL_LIGHT, edge=TEAL)
    box(ax, xs[2], y, w, h, "事件去重", "(line, track, direction)\n同向只计一次\n反向可独立计数", fill=TEAL_LIGHT, edge=TEAL)
    box(ax, xs[3], y, w, h, "结果构建", "逐线 × 方向 × 车型\n5 秒时间分桶\n运行元数据与校验和", fill=TEAL_LIGHT, edge=TEAL)
    for a, b in zip(xs[:-1], xs[1:]):
        arrow(ax, (a + w + 0.25, y + h / 2), (b - 0.25, y + h / 2), color=TEAL)

    # Inputs to pipeline
    arrow(ax, (20.3, 39.6), (25.2, 39.6), color=SLATE, lw=2.2)
    arrow(ax, (20.3, 22.5), (23.7, 22.5), color=TEAL, rad=0.0)
    arrow(ax, (38.9, 33.8), (31.7, 21.8), color=TEAL, rad=-0.16)

    # Outputs
    box(ax, 82, 41.2, 16, 9.2, "标注视频 MP4", "检测框与轨迹 ID\nROI / 有向计数线\n独立实时统计侧栏", fill=AMBER_LIGHT, edge=AMBER)
    box(ax, 82, 30.2, 16, 8.0, "events.csv", "帧 · 时间 · 轨迹 ID\n车型 · 线 · 方向", fill=AMBER_LIGHT, edge=AMBER)
    box(ax, 82, 18.8, 16, 8.6, "summary.csv / .json", "分向分车型计数\n参数 · 版本 · 权重散列", fill=AMBER_LIGHT, edge=AMBER)
    box(ax, 82, 5.0, 16, 10.8, "Streamlit 应用", "输入预览 · 场景编辑\n参数调节 · 报表导出", fill=AMBER_LIGHT, edge=AMBER)
    # Output arrows fan out from layer boundary
    for y_end in (45.8, 34.2, 23.1, 10.4):
        arrow(ax, (79.4, 17.5), (81.7, y_end), color=AMBER, rad=0.08 if y_end > 17.5 else -0.05)
    ax.text(50, 0.8, "视频与配置同属输入；上游负责检测/跟踪，RoadPulse 负责把轨迹变为可解释、可导出的交通计数事件。", ha="center", fontproperties=FONT, fontsize=10.2, color=SLATE)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.22)
    plt.close(fig)
    print("saved", OUT)


if __name__ == "__main__":
    main()
