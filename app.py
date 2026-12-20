"""RoadPulse's Chinese Streamlit interface.

Run from the repository root:
    streamlit run app.py
"""

from __future__ import annotations

import hashlib
import logging
import time
import uuid
from pathlib import Path
from typing import Any

import cv2
import pandas as pd
import streamlit as st

from roadpulse import __version__
from roadpulse.config import AnalysisConfig, ConfigError, config_from_json
from roadpulse.drawing import render_preview
from roadpulse.pipeline import analyze_video

ROOT = Path(__file__).resolve().parent
SAMPLE_VIDEO = ROOT / "sample_data" / "car-detection.mp4"
DEFAULT_CONFIG_PATH = ROOT / "roadpulse" / "configs" / "car_detection_demo.json"
DEFAULT_CONFIG_TEXT = DEFAULT_CONFIG_PATH.read_text(encoding="utf-8")
MODEL_PATH = ROOT / "models" / "yolo26s.pt"
RUNS_DIR = ROOT / "runs" / "ui"
UPLOADS_DIR = ROOT / "runs" / "ui_inputs"

CLASS_NAMES_ZH = {"car": "汽车", "truck": "卡车", "bus": "公交车", "motorcycle": "摩托车"}

st.set_page_config(
    page_title="RoadPulse · 车辆分向计数",
    page_icon=":material/traffic:",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_state() -> None:
    st.session_state.setdefault("config_text", DEFAULT_CONFIG_TEXT)
    st.session_state.setdefault("last_result", None)


def _reset_config() -> None:
    st.session_state.config_text = DEFAULT_CONFIG_TEXT


def _save_upload(uploaded: Any) -> Path:
    data = uploaded.getvalue()
    suffix = Path(uploaded.name).suffix.lower()
    digest = hashlib.sha256(data).hexdigest()[:20]
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    target = UPLOADS_DIR / f"{digest}{suffix}"
    if not target.exists():
        target.write_bytes(data)
    return target


def _first_frame(source: Path) -> Any | None:
    capture = cv2.VideoCapture(str(source))
    ok, frame = capture.read()
    capture.release()
    return frame if ok else None


def _direction_labels(lines: list[dict[str, Any]]) -> tuple[str, str]:
    positive = {line["positive_label"] for line in lines}
    negative = {line["negative_label"] for line in lines}
    positive_title = next(iter(positive)) if len(positive) == 1 else "正向"
    negative_title = next(iter(negative)) if len(negative) == 1 else "反向"
    return positive_title, negative_title


def _direction_totals(report: dict[str, Any]) -> tuple[int, int]:
    positive = sum(int(line["positive_total"]) for line in report["lines"])
    negative = sum(int(line["negative_total"]) for line in report["lines"])
    return positive, negative


def _vehicle_direction_chart(report: dict[str, Any]) -> tuple[dict[str, Any], str, pd.DataFrame]:
    positive_title, negative_title = _direction_labels(report["lines"])
    classes = list(report["config"]["count_classes"])
    rows = []
    for class_name in classes:
        rows.append(
            {
                "vehicle": CLASS_NAMES_ZH.get(class_name, class_name),
                "positive": sum(int(line["positive_classes"].get(class_name, 0)) for line in report["lines"]),
                "negative": sum(int(line["negative_classes"].get(class_name, 0)) for line in report["lines"]),
            }
        )
    frame = pd.DataFrame(rows, columns=["vehicle", "positive", "negative"])
    spec = {
        "legend": {"top": 0, "itemWidth": 14, "itemHeight": 10},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "grid": {"left": 42, "right": 14, "top": 42, "bottom": 28},
        "xAxis": {"type": "category", "axisTick": {"alignWithLabel": True}},
        "yAxis": {"type": "value", "minInterval": 1, "splitLine": {"lineStyle": {"opacity": 0.35}}},
        "dataset": {"source": frame},
        "series": [
            {
                "name": positive_title,
                "type": "bar",
                "encode": {"x": "vehicle", "y": "positive"},
                "barMaxWidth": 28,
                "label": {"show": True, "position": "top"},
            },
            {
                "name": negative_title,
                "type": "bar",
                "encode": {"x": "vehicle", "y": "negative"},
                "barMaxWidth": 28,
                "label": {"show": True, "position": "top"},
            },
        ],
    }
    positive, negative = _direction_totals(report)
    alt = (
        f"按车型统计的过线事件：{positive_title}共 {positive} 次，{negative_title}共 {negative} 次；"
        "柱子的高度表示各车型在该方向的事件数。"
    )
    return spec, alt, frame


def _time_chart(report: dict[str, Any]) -> tuple[dict[str, Any], str]:
    positive_title, negative_title = _direction_labels(report["lines"])
    series = report["time_series"]
    rows = [
        {
            "window": f"{bucket['start_s']:g}–{bucket['end_s']:g}s",
            "positive": bucket["positive"],
            "negative": bucket["negative"],
        }
        for bucket in series["buckets"]
    ]
    frame = pd.DataFrame(rows, columns=["window", "positive", "negative"])
    spec = {
        "legend": {"top": 0, "itemWidth": 14, "itemHeight": 10},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "grid": {"left": 42, "right": 14, "top": 42, "bottom": 30},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value", "minInterval": 1, "splitLine": {"lineStyle": {"opacity": 0.35}}},
        "dataset": {"source": frame},
        "series": [
            {
                "name": positive_title,
                "type": "bar",
                "stack": "events",
                "encode": {"x": "window", "y": "positive"},
                "barMaxWidth": 36,
            },
            {
                "name": negative_title,
                "type": "bar",
                "stack": "events",
                "encode": {"x": "window", "y": "negative"},
                "barMaxWidth": 36,
            },
        ],
    }
    buckets = series["buckets"]
    peak = max(buckets, key=lambda b: b["total"])
    if report["total_events"] == 0:
        alt = f"每 {series['bucket_seconds']:g} 秒的过线事件分布；所选片段内各时间桶均为 0。"
    else:
        alt = (
            f"每 {series['bucket_seconds']:g} 秒的过线事件分布：共 {report['total_events']} 次，"
            f"峰值在 {peak['start_s']:g}–{peak['end_s']:g} 秒，共 {peak['total']} 次。"
        )
    return spec, alt


def _render_sidebar() -> tuple[Path | None, AnalysisConfig | None, dict[str, Any], bool]:
    with st.sidebar:
        st.header("分析设置", icon=":material/tune:")
        source_label = st.segmented_control(
            "视频来源",
            ["内置样例", "上传视频"],
            default="内置样例",
            required=True,
            key="video_source",
        )
        uploaded = None
        source: Path | None = None
        source_display = ""
        if source_label == "内置样例":
            source = SAMPLE_VIDEO if SAMPLE_VIDEO.exists() else None
            source_display = "Intel 俯拍道路样例 · 30.2 秒"
            if source is None:
                st.error("未找到内置样例视频，请切换到“上传视频”。")
        else:
            uploaded = st.file_uploader(
                "上传交通视频",
                type=["mp4", "mov", "m4v", "avi", "mkv", "webm"],
                help="支持常见视频格式。仅分析你有权使用的视频；视频只在本机处理。",
                key="uploaded_video",
            )
            if uploaded is not None:
                source = _save_upload(uploaded)
                source_display = uploaded.name
        if source_display:
            st.caption(f"当前素材：{source_display}")

        confidence = st.slider(
            "检测置信度",
            min_value=0.10,
            max_value=0.80,
            value=0.25,
            step=0.05,
            help="越高越严格。漏检可适当调低；误检较多可适当调高。",
            key="confidence",
        )
        iou, imgsz, tracker = 0.45, 640, "bytetrack.yaml"
        with st.expander("高级参数", icon=":material/settings:"):
            iou = st.slider(
                "NMS IoU 阈值",
                min_value=0.30,
                max_value=0.80,
                value=0.45,
                step=0.05,
                key="iou",
            )
            imgsz = st.select_slider(
                "推理尺寸",
                options=[480, 640, 768, 960],
                value=640,
                key="imgsz",
            )
            tracker_label = st.selectbox(
                "多目标跟踪器",
                ["ByteTrack（更快）", "BoT-SORT（更稳）"],
                key="tracker",
            )
            tracker = "bytetrack.yaml" if tracker_label.startswith("ByteTrack") else "botsort.yaml"
        with st.expander("场景配置 · 区域与计数线", icon=":material/edit_location_alt:"):
            st.caption("坐标为 0–1 的归一化值。修改 JSON 后，右侧预览会同步更新。")
            config_text = st.text_area(
                "场景配置 JSON",
                key="config_text",
                height=300,
                help="zones 定义监测区域，lines 定义有向计数线；zone_ids 为空表示全画面有效。",
            )
            st.button(
                "恢复样例配置",
                icon=":material/restart_alt:",
                type="tertiary",
                on_click=_reset_config,
                key="reset_config",
            )
        with st.expander("分析流程", icon=":material/account_tree:"):
            st.markdown(
                "1. YOLO26s 检测车辆，并用 ByteTrack 分配轨迹 ID。\n"
                "2. 取车辆锚点，按区域过滤并检测有向越线。\n"
                "3. 同一轨迹、同一计数线、同一方向只计一次。\n"
                "4. 输出标注视频、事件明细与汇总报表。"
            )
        config: AnalysisConfig | None = None
        try:
            config = config_from_json(config_text)
            st.caption(f"配置有效 · {len(config.zones)} 个区域 · {len(config.lines)} 条计数线")
        except ConfigError as exc:
            st.error(f"场景配置有误：{exc}", icon=":material/error:")
        run_requested = st.button(
            "开始分析",
            type="primary",
            icon=":material/play_arrow:",
            width="stretch",
            disabled=source is None or config is None,
            key="run_analysis",
        )
        st.caption("本地推理 · 不上传云端 · 首次运行自动下载模型权重")
    params = {"confidence": confidence, "iou": iou, "imgsz": imgsz, "tracker": tracker}
    return source, config, params, run_requested


def _render_welcome(config: AnalysisConfig | None, source: Path | None) -> None:
    st.subheader("把道路视频，变成可追溯的流量报表。")
    st.write("RoadPulse 在 Ultralytics YOLO 之上增加方向感知的区域越线计数、事件去重、分车型统计与一键导出。")
    with st.container(border=True):
        preview = None
        if source is not None and config is not None:
            frame = _first_frame(source)
            if frame is not None:
                preview = cv2.cvtColor(render_preview(frame, config), cv2.COLOR_BGR2RGB)
        if preview is not None:
            st.image(
                preview,
                caption="场景预览：青色多边形是监测区域，黄色线是计数线；箭头从计数线指向正向一侧。",
                alt="样例道路上叠加了青色监测区域、黄色中心断面计数线，以及指向画面下方的正向箭头。",
                width="stretch",
            )
        else:
            st.caption("选择视频并修正场景配置后，这里会显示区域与计数线预览。")
    cols = st.columns(3, border=True)
    cards = [
        ("检测与跟踪", "YOLO26s + ByteTrack 逐帧定位车辆，保留每个目标的轨迹 ID。"),
        ("方向与区域", "自定义监测区域与多条计数线，区分正反方向并过滤区域外目标。"),
        ("证据与报表", "输出带标注视频、逐事件 CSV、汇总 CSV 与可复现的 JSON 报告。"),
    ]
    for col, (title, body) in zip(cols, cards):
        with col:
            st.markdown(f"**{title}**")
            st.caption(body)
    st.caption("准备就绪后，在左侧确认视频、置信度与场景配置，点击“开始分析”。")


def _render_results(result: dict[str, Any]) -> None:
    report = result["report"]
    output_dir = Path(result["output_dir"])
    annotated = Path(result["annotated_video"])
    events_path = Path(result["events_csv"])
    summary_csv = Path(result["summary_csv"])
    summary_json = Path(result["summary_json"])
    if not annotated.exists() or not summary_json.exists():
        st.info("本次会话的结果文件已被清理，请重新运行分析。", title="需要重新分析")
        return

    video = report["video"]
    runtime = report["runtime"]
    positive, negative = _direction_totals(report)
    positive_title, negative_title = _direction_labels(report["lines"])
    st.subheader("分析结果", icon=":material/analytics:")
    st.caption(
        f"最近一次分析 · {video['filename']} · {video['width']}×{video['height']} · "
        f"{video['frames_processed']} 帧 / {video['duration_s']:.2f} 秒 · "
        f"设备 {report['parameters']['device_used']} · 推理用时 {runtime['processing_seconds']:.2f} 秒 "
        f"（{runtime['throughput_fps']:.1f} FPS）"
    )
    with st.grid(4, min_column_width=140):
        st.metric("过线事件总数", str(report["total_events"]), border=True, height="stretch")
        st.metric(f"{positive_title}事件", str(positive), border=True, height="stretch")
        st.metric(f"{negative_title}事件", str(negative), border=True, height="stretch")
        st.metric("跟踪轨迹 ID 数", str(report["tracked_objects"]), border=True, height="stretch")
    st.caption("同一辆车经过多条计数线时，每条线各计一次；总事件数不等于去重后的车辆数。")

    view = st.segmented_control(
        "结果视图",
        ["结果总览", "事件明细"],
        default="结果总览",
        required=True,
        key="result_view",
    )
    if view == "结果总览":
        video_col, stats_col = st.columns([1.55, 1], gap="medium")
        with video_col:
            with st.container(border=True):
                st.markdown("**标注视频**")
                st.caption("检测框、跟踪 ID、锚点、监测区域、计数线与实时分向计数逐帧叠加。")
                st.video(
                    annotated,
                    alt="车辆分向计数标注视频，显示车辆检测框、跟踪编号、黄色中心断面计数线和实时分向统计。",
                )
                st.download_button(
                    "下载标注视频 MP4",
                    data=annotated.read_bytes(),
                    file_name=f"roadpulse_{Path(video['filename']).stem}_annotated.mp4",
                    mime="video/mp4",
                    icon=":material/movie:",
                    width="stretch",
                    key="download_video",
                )
        with stats_col:
            with st.container(border=True):
                st.markdown("**分向统计**")
                for index, line in enumerate(report["lines"]):
                    if index:
                        st.divider()
                    st.caption(f"{line['line_id']} · {line['line_name']}")
                    left, right = st.columns(2)
                    left.metric(line["positive_label"], str(line["positive_total"]))
                    right.metric(line["negative_label"], str(line["negative_total"]))
                    st.caption(f"该线合计 {line['total']} 次过线，含已配置车辆类别。")
                st.caption("按车型的细分计数与时间分布见下方。")
            with st.container(border=True):
                st.markdown("**本次运行**")
                st.caption(
                    f"模型 {report['model']['weights']} · 跟踪器 {report['parameters']['tracker']} · "
                    f"置信度 {report['parameters']['confidence']:.2f} · 输入 {report['parameters']['imgsz']} px"
                )
                st.caption(
                    f"模型权重 SHA-256：{str(report['model']['sha256'])[:16]}…　"
                    f"视频耗时 {report['video']['duration_s']:.2f} 秒，处理吞吐 {runtime['throughput_fps']:.2f} FPS。"
                )

        chart_left, chart_right = st.columns(2, gap="medium")
        with chart_left:
            with st.container(border=True):
                st.markdown("**车型 × 方向**")
                spec, alt, _ = _vehicle_direction_chart(report)
                st.echarts_chart(spec, height=300, alt=alt, key="vehicle_direction_chart")
        with chart_right:
            with st.container(border=True):
                st.markdown(f"**时间分布 · 每 {report['time_series']['bucket_seconds']:g} 秒**")
                spec, alt = _time_chart(report)
                st.echarts_chart(spec, height=300, alt=alt, key="time_distribution_chart")

        with st.container(border=True):
            st.markdown("**导出报表**")
            st.caption("事件明细可追溯到帧、时间戳、轨迹 ID、车型、计数线和方向；汇总文件包含零计数类别。")
            buttons = st.columns(3, gap="small")
            buttons[0].download_button(
                "事件明细 CSV",
                data=events_path.read_bytes(),
                file_name=f"roadpulse_{Path(video['filename']).stem}_events.csv",
                mime="text/csv",
                icon=":material/table_view:",
                width="stretch",
                key="download_events",
            )
            buttons[1].download_button(
                "汇总表 CSV",
                data=summary_csv.read_bytes(),
                file_name=f"roadpulse_{Path(video['filename']).stem}_summary.csv",
                mime="text/csv",
                icon=":material/table_chart:",
                width="stretch",
                key="download_summary",
            )
            buttons[2].download_button(
                "可复现报告 JSON",
                data=summary_json.read_bytes(),
                file_name=f"roadpulse_{Path(video['filename']).stem}_report.json",
                mime="application/json",
                icon=":material/data_object:",
                width="stretch",
                key="download_report",
            )
            with st.expander("查看运行参数与环境"):
                st.json(
                    {
                        "video": report["video"],
                        "model": report["model"],
                        "parameters": report["parameters"],
                        "runtime": report["runtime"],
                        "environment": report["environment"],
                    }
                )
        with st.expander("如何判读这些数字"):
            st.markdown(
                "- **轨迹 ID 数**是本次视频中被目标跟踪器记录过的车辆轨迹标识数量，不等同于人工核验过的真实车辆数。\n"
                "- **过线事件**使用边界框锚点（默认底部中心）的连续位置判断；同一条轨迹在同一条线上同一方向只计一次。\n"
                "- **区域**按锚点与计数线的交点过滤；未绑定区域的计数线在全画面有效。\n"
                "- 俯拍、遮挡、过小目标或非常规车型可能导致漏检、误检或 ID 切换，演示结果不代表交通流量的真值。"
            )
    elif view == "事件明细":
        events = pd.read_csv(events_path, encoding="utf-8-sig")
        if events.empty:
            st.info(
                "当前参数下没有确认的越线事件。可以适当降低检测置信度、检查计数线位置，或换用车辆完整经过计数线的视频。",
                title="没有越线事件",
            )
        else:
            display = events.rename(
                columns={
                    "event_index": "事件序号",
                    "timestamp_s": "时间（秒）",
                    "frame_index": "帧序号",
                    "track_id": "轨迹 ID",
                    "class_name": "车型",
                    "line_name": "计数线",
                    "direction_label": "方向",
                }
            )
            display["车型"] = display["车型"].map(lambda name: CLASS_NAMES_ZH.get(name, name))
            display["时间（秒）"] = display["时间（秒）"].map(lambda value: f"{float(value):.2f}")
            st.markdown("**逐事件明细**")
            st.caption("每一行代表一条轨迹第一次沿某个方向穿过某条计数线。可在表头排序或搜索。")
            st.dataframe(
                display[["事件序号", "时间（秒）", "帧序号", "轨迹 ID", "车型", "计数线", "方向"]],
                hide_index=True,
                height=420,
                alt="越线事件明细，列出每条事件的时间、帧序号、轨迹 ID、车型、计数线和方向",
                key="events_table",
            )
            st.download_button(
                "下载完整事件明细 CSV",
                data=events_path.read_bytes(),
                file_name=f"roadpulse_{Path(video['filename']).stem}_events.csv",
                mime="text/csv",
                icon=":material/table_view:",
                key="download_events_detail",
            )
        st.caption(f"结果目录：{output_dir.relative_to(ROOT)}")


def _run_analysis(
    source: Path,
    config: AnalysisConfig,
    params: dict[str, Any],
) -> dict[str, Any]:
    run_id = f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir = RUNS_DIR / run_id
    progress_bar = st.progress(0, text="准备加载模型…")

    def on_progress(fraction: float, message: str) -> None:
        progress_bar.progress(max(0, min(100, int(round(fraction * 100)))), text=message)

    result = analyze_video(
        source,
        config,
        output_dir,
        model_path=MODEL_PATH,
        confidence=float(params["confidence"]),
        iou=float(params["iou"]),
        imgsz=int(params["imgsz"]),
        tracker=str(params["tracker"]),
        progress=on_progress,
    )
    progress_bar.empty()
    return {
        "output_dir": str(result.output_dir),
        "annotated_video": str(result.annotated_video),
        "events_csv": str(result.events_csv),
        "summary_csv": str(result.summary_csv),
        "summary_json": str(result.summary_json),
        "report": result.report,
    }


_init_state()
source, config, params, run_requested = _render_sidebar()
st.title("RoadPulse", anchor=False)
st.markdown("**基于 Ultralytics YOLO 的车辆分向计数与流量统计系统**")
st.caption(f"模型 YOLO26s · 跟踪 ByteTrack · RoadPulse v{__version__} · 课程实践项目")

if run_requested and source is not None and config is not None:
    with st.status("正在分析视频", expanded=True) as status:
        try:
            st.write("检测跟踪、越线计数、渲染标注视频并生成报表，请稍候。")
            result = _run_analysis(source, config, params)
            st.session_state.last_result = result
            status.update(label="分析完成，结果已生成", state="complete", expanded=False)
        except Exception as exc:  # UI boundary: keep the page usable and log details for local debugging.
            logging.exception("RoadPulse analysis failed")
            status.update(label="分析失败", state="error", expanded=True)
            st.error(f"分析失败：{exc}", icon=":material/error:")

result = st.session_state.get("last_result")
if result:
    _render_results(result)
else:
    _render_welcome(config, source)
st.caption(
    "样例视频：Intel IoT DevKit Sample Videos（CC BY 4.0）。RoadPulse 源码遵循上游 AGPL-3.0；"
    "样例视频及其标注派生画面保留 CC BY 4.0 署名。"
)
