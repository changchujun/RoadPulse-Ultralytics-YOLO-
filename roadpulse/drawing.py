"""Video overlay renderer for RoadPulse (Pillow text + OpenCV frame I/O)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .config import AnalysisConfig

# RGB brand colors chosen for legibility over road footage.
INK = (15, 23, 42)
PANEL = (15, 23, 42, 216)
WHITE = (248, 250, 252)
MUTED = (203, 213, 225)
TEAL = (45, 212, 191)
TEAL_DARK = (13, 148, 136)
AMBER = (251, 191, 36)
AMBER_DARK = (180, 83, 9)
ROSE = (251, 113, 133)
CLASS_COLORS = {
    "car": (56, 189, 248),
    "truck": (251, 146, 60),
    "bus": (192, 132, 252),
    "motorcycle": (163, 230, 53),
}

_CLASS_NAMES_ZH = {"car": "汽车", "truck": "卡车", "bus": "公交车", "motorcycle": "摩托车"}

_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/System/Library/Fonts/PingFang.ttc",
)


@dataclass(frozen=True)
class DetectionAnnotation:
    """One tracked detection to draw on a frame, in pixel coordinates."""

    bbox: tuple[float, float, float, float]
    track_id: int
    class_name: str
    confidence: float


@lru_cache(maxsize=32)
def _font(size: int) -> tuple[ImageFont.FreeTypeFont | ImageFont.ImageFont | None, bool]:
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=max(8, size)), True
            except OSError:
                continue
    return None, False


class OverlayRenderer:
    """Render zones, directed tripwires, tracked boxes and live counters onto frames."""

    def __init__(self, config: AnalysisConfig, width: int, height: int) -> None:
        self.config = config
        self.width = int(width)
        self.height = int(height)
        self.scale = min(3.0, max(0.75, self.width / 768.0))
        self.panel_width = int(round(264 * self.scale))
        self._zones = [
            (zone, [(int(round(x * self.width)), int(round(y * self.height))) for x, y in zone.points])
            for zone in config.zones
        ]
        self._lines = []
        for line in config.lines:
            start = (line.start[0] * self.width, line.start[1] * self.height)
            end = (line.end[0] * self.width, line.end[1] * self.height)
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = max(1e-9, math.hypot(dx, dy))
            # Positive signed-side normal in image coordinates (x right, y down).
            normal = (-dy / length, dx / length)
            self._lines.append((line, start, end, normal))
        self._font_cache: dict[int, tuple[ImageFont.FreeTypeFont | ImageFont.ImageFont | None, bool]] = {}

    def _get_font(self, size: int) -> tuple[ImageFont.FreeTypeFont | ImageFont.ImageFont | None, bool]:
        px = max(8, int(round(size * self.scale)))
        if px not in self._font_cache:
            self._font_cache[px] = _font(px)
        return self._font_cache[px]

    def _text(
        self,
        draw: ImageDraw.ImageDraw,
        xy: tuple[float, float],
        text: str,
        size: int,
        fill: tuple[int, ...],
        bold: bool = False,
    ) -> None:
        font, cjk = self._get_font(size)
        # The bundled labels are Chinese; on systems without a CJK font, degrade to portable ASCII labels.
        draw.text(xy, text if cjk else _ascii_fallback(text), font=font, fill=fill)

    def _draw_geometry(self, draw: ImageDraw.ImageDraw, show_zone_labels: bool = True) -> None:
        s = self.scale
        for zone, points in self._zones:
            draw.polygon(points, fill=(*TEAL, 24))
            closed = points + points[:1]
            draw.line(closed, fill=(*INK, 170), width=max(2, int(5 * s)), joint="curve")
            draw.line(closed, fill=(*TEAL, 235), width=max(2, int(2 * s)), joint="curve")
            if show_zone_labels:
                font, cjk = self._get_font(12)
                label = f"ROI · {zone.name}" if cjk else f"ROI · {zone.id}"
                left = min(p[0] for p in points) + int(10 * s)
                bottom = max(p[1] for p in points) - int(26 * s)
                bbox = draw.textbbox((left, bottom), label, font=font)
                pad = int(5 * s)
                draw.rounded_rectangle(
                    (bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad),
                    radius=int(6 * s),
                    fill=(15, 23, 42, 180),
                )
                draw.text((left, bottom), label, font=font, fill=(*TEAL, 255))

        for line, start, end, normal in self._lines:
            # Dark casing makes the bright tripwire readable on both light and dark asphalt.
            draw.line([start, end], fill=(*INK, 185), width=max(3, int(7 * s)))
            draw.line([start, end], fill=(*AMBER, 255), width=max(2, int(3 * s)))
            radius = max(3, int(5 * s))
            for px, py in (start, end):
                draw.ellipse((px - radius - 2, py - radius - 2, px + radius + 2, py + radius + 2), fill=(*INK, 210))
                draw.ellipse((px - radius, py - radius, px + radius, py + radius), fill=(*AMBER, 255))
            # A single arrow at the midpoint points from the line toward its positive side.
            mx, my = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
            gap, arrow_len, head = 8 * s, 27 * s, 9 * s
            tip = (mx + normal[0] * (gap + arrow_len), my + normal[1] * (gap + arrow_len))
            tail = (mx + normal[0] * gap, my + normal[1] * gap)
            draw.line([tail, tip], fill=(*INK, 220), width=max(4, int(8 * s)))
            draw.line([tail, tip], fill=(*AMBER, 255), width=max(2, int(4 * s)))
            tx, ty = -normal[0], -normal[1]
            perp = (-normal[1], normal[0])
            left = (tip[0] + tx * head + perp[0] * head * 0.62, tip[1] + ty * head + perp[1] * head * 0.62)
            right = (tip[0] + tx * head - perp[0] * head * 0.62, tip[1] + ty * head - perp[1] * head * 0.62)
            draw.polygon([tip, left, right], fill=(*AMBER, 255))

    def _draw_detections(
        self,
        draw: ImageDraw.ImageDraw,
        detections: Sequence[DetectionAnnotation],
    ) -> None:
        s = self.scale
        font, cjk = self._get_font(13)
        pad_x, pad_y = int(6 * s), int(3 * s)
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            x1, y1 = max(0, int(round(x1))), max(0, int(round(y1)))
            x2, y2 = min(self.width - 1, int(round(x2))), min(self.height - 1, int(round(y2)))
            if x2 <= x1 or y2 <= y1:
                continue
            color = CLASS_COLORS.get(det.class_name, (148, 163, 184))
            radius = max(2, int(5 * s))
            draw.rounded_rectangle((x1, y1, x2, y2), radius=radius, outline=(*INK, 220), width=max(3, int(5 * s)))
            draw.rounded_rectangle((x1, y1, x2, y2), radius=radius, outline=(*color, 255), width=max(2, int(3 * s)))
            display_class = _CLASS_NAMES_ZH.get(det.class_name, det.class_name) if cjk else det.class_name
            label = f"#{det.track_id} {display_class} {det.confidence:.2f}"
            bbox = draw.textbbox((0, 0), label, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            lx = x1
            ly = y1 - th - 2 * pad_y - 2
            if ly < 0:
                ly = y1
            box_right = min(self.width - 1, lx + tw + 2 * pad_x)
            draw.rounded_rectangle(
                (lx, ly, box_right, ly + th + 2 * pad_y), radius=max(2, int(3 * s)), fill=(*color, 245)
            )
            draw.text((lx + pad_x, ly + pad_y - bbox[1]), label, font=font, fill=(*INK, 255))
            # Small ground-contact anchor used by the tripwire logic.
            ax, ay = (x1 + x2) / 2, y2
            dot = max(2, int(3 * s))
            draw.ellipse((ax - dot - 1, ay - dot - 1, ax + dot + 1, ay + dot + 1), fill=(*INK, 240))
            draw.ellipse((ax - dot, ay - dot, ax + dot, ay + dot), fill=(*color, 255))

    def _draw_panel(
        self,
        draw: ImageDraw.ImageDraw,
        counts: dict[tuple[str, str], int],
        frame_index: int,
        fps: float,
        total_frames: int | None,
    ) -> None:
        """Draw the dark, dedicated statistics rail beside (not on top of) the video."""

        s = self.scale
        w, h = self.panel_width, self.height
        margin = int(round(20 * s))
        draw.rectangle((0, 0, w, h), fill=(11, 27, 36, 255))
        draw.rectangle((0, 0, max(2, int(3 * s)), h), fill=(*TEAL, 255))
        brand_font, cjk = self._get_font(24)
        draw.text((margin, int(15 * s)), "RoadPulse", font=brand_font, fill=(*TEAL, 255))
        small_font, _ = self._get_font(12)
        subtitle = "实时分向流量面板" if cjk else "DIRECTIONAL TRAFFIC"
        draw.text((margin, int(50 * s)), subtitle, font=small_font, fill=(*MUTED, 255))
        divider_y = int(77 * s)
        draw.line([(margin, divider_y), (w - margin, divider_y)], fill=(36, 65, 76, 255), width=max(1, int(s)))

        total_font, _ = self._get_font(13)
        draw.text((margin, int(90 * s)), "过线事件" if cjk else "CONFIRMED EVENTS", font=total_font, fill=(*MUTED, 255))
        number = sum(counts.values())
        number_font, _ = self._get_font(48)
        draw.text((margin, int(105 * s)), str(number), font=number_font, fill=(*AMBER, 255))
        number_width = draw.textlength(str(number), font=number_font)
        suffix_font, _ = self._get_font(13)
        draw.text(
            (margin + number_width + int(7 * s), int(133 * s)),
            "次" if cjk else "events",
            font=suffix_font,
            fill=(*MUTED, 255),
        )

        lines = [line for line, *_ in self._lines]
        y = int(171 * s)
        if len(lines) <= 2:
            gap = int(7 * s)
            card_width = (w - 2 * margin - gap) // 2
            card_height = int(48 * s)
            name_font, _ = self._get_font(15)
            label_font, _ = self._get_font(12)
            value_font, _ = self._get_font(25)
            for line in lines:
                draw.text(
                    (margin, y), f"{line.id} · {line.name}" if cjk else line.id, font=name_font, fill=(*WHITE, 255)
                )
                card_y = y + int(24 * s)
                for index, (direction, accent) in enumerate((("positive", AMBER), ("negative", (125, 211, 252)))):
                    x = margin + index * (card_width + gap)
                    draw.rounded_rectangle(
                        (x, card_y, x + card_width, card_y + card_height), radius=int(8 * s), fill=(22, 49, 60, 255)
                    )
                    label = getattr(line, f"{direction}_label") if cjk else direction.upper()
                    draw.text((x + int(10 * s), card_y + int(4 * s)), label, font=label_font, fill=accent)
                    draw.text(
                        (x + int(10 * s), card_y + int(18 * s)),
                        str(counts.get((line.id, direction), 0)),
                        font=value_font,
                        fill=(*WHITE, 255),
                    )
                y += int(74 * s)
        else:
            # Dense but still full-coverage layout for configs with many counting lines.
            compact_font, _ = self._get_font(14)
            for line in lines:
                positive = counts.get((line.id, "positive"), 0)
                negative = counts.get((line.id, "negative"), 0)
                text = (
                    f"{line.name}  {line.positive_label} {positive}  |  {line.negative_label} {negative}"
                    if cjk
                    else f"{line.id}  POS {positive}  |  NEG {negative}"
                )
                draw.text((margin, y), text, font=compact_font, fill=(*WHITE, 255))
                y += int(24 * s)

        def clock(seconds: float) -> str:
            seconds = max(0.0, seconds)
            return f"{int(seconds // 60):02d}:{seconds % 60:04.1f}"

        time_s = frame_index / fps if fps > 0 else 0.0
        time_text = clock(time_s)
        if total_frames and total_frames > 0 and fps > 0:
            time_text += f" / {clock(total_frames / fps)}"
        meta_y = h - int(64 * s)
        draw.text((margin, meta_y), time_text, font=small_font, fill=(*MUTED, 255))
        bar_y = h - int(41 * s)
        bar_h = max(3, int(5 * s))
        bar_right = w - margin
        draw.rounded_rectangle(
            (margin, bar_y, bar_right, bar_y + bar_h), radius=max(1, bar_h // 2), fill=(32, 59, 70, 255)
        )
        fraction = 0.0
        if total_frames and total_frames > 1:
            fraction = min(1.0, max(0.0, frame_index / (total_frames - 1)))
        fill_right = margin + int((bar_right - margin) * fraction)
        if fill_right > margin + bar_h:
            draw.rounded_rectangle(
                (margin, bar_y, fill_right, bar_y + bar_h), radius=max(1, bar_h // 2), fill=(*TEAL, 255)
            )
        footer_font, _ = self._get_font(11)
        draw.text((margin, h - int(26 * s)), "YOLO26s · ByteTrack", font=footer_font, fill=(136, 165, 177, 255))

    def render(
        self,
        frame_bgr: np.ndarray,
        detections: Sequence[DetectionAnnotation] = (),
        counts: dict[tuple[str, str], int] | None = None,
        frame_index: int = 0,
        fps: float = 25.0,
        dashboard: bool = False,
        total_frames: int | None = None,
    ) -> np.ndarray:
        """Return an annotated BGR frame (a new array; the input frame is not modified).

        With ``dashboard=True`` the original video is kept unobstructed and a separate dark
        statistics rail is appended on the right, giving an output width of
        ``self.width + self.panel_width``.
        """

        if frame_bgr.shape[1] != self.width or frame_bgr.shape[0] != self.height:
            raise ValueError("frame size differs from the OverlayRenderer size")
        counts = counts or {}
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        base = Image.fromarray(rgb).convert("RGBA")
        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        self._draw_geometry(draw)
        base = Image.alpha_composite(base, overlay)
        overlay2 = Image.new("RGBA", base.size, (0, 0, 0, 0))
        draw2 = ImageDraw.Draw(overlay2)
        self._draw_detections(draw2, detections)
        base = Image.alpha_composite(base, overlay2)
        rgb_frame = base.convert("RGB")
        if dashboard:
            panel = Image.new("RGBA", (self.panel_width, self.height), (11, 27, 36, 255))
            panel_draw = ImageDraw.Draw(panel)
            self._draw_panel(panel_draw, counts, frame_index, fps, total_frames)
            canvas = Image.new("RGB", (self.width + self.panel_width, self.height))
            canvas.paste(rgb_frame, (0, 0))
            canvas.paste(panel.convert("RGB"), (self.width, 0))
            rgb_frame = canvas
        return cv2.cvtColor(np.asarray(rgb_frame), cv2.COLOR_RGB2BGR)


def _ascii_fallback(text: str) -> str:
    """Keep only ASCII when no CJK-capable font exists on the machine."""

    cleaned = "".join(ch for ch in text if ord(ch) < 128).strip()
    return cleaned or "RoadPulse"


def render_preview(
    frame_bgr: np.ndarray,
    config: AnalysisConfig,
    detections: Sequence[DetectionAnnotation] = (),
) -> np.ndarray:
    """Annotate one sample frame for configuration previews (BGR result)."""

    height, width = frame_bgr.shape[:2]
    renderer = OverlayRenderer(config, width, height)
    return renderer.render(frame_bgr, detections=detections, counts={}, frame_index=0, fps=25.0)
