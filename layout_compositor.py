"""Tính bố cục khung hình và ghép các lớp ảnh tĩnh (nền + logo + QR)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from PIL import Image

QUALITIES: dict[str, tuple[int, int]] = {
    "SD": (854, 480),
    "HD": (1280, 720),
    "FHD": (1920, 1080),
}
DEFAULT_QUALITY = "HD"

EDGE = 32  # khoảng cách logo/QR tới mép khung hình
QR_PADDING = 24  # vùng đệm cấm quanh QR
LOGO_PADDING = 12  # vùng đệm quanh logo cố định

# Ảnh giữ kích thước gốc, chỉ thu nhỏ (đúng tỷ lệ) khi vượt phần khung hình này.
LOGO_LIMIT = (0.25, 0.20)
QR_LIMIT = (0.30, 0.55)
RUN_LIMIT = (0.20, 0.15)


class Rect(NamedTuple):
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def inflate(self, pad: float) -> "Rect":
        return Rect(self.x - pad, self.y - pad, self.w + 2 * pad, self.h + 2 * pad)

    def intersects(self, other: "Rect") -> bool:
        """Va chạm AABB; chỉ chạm cạnh thì không tính."""
        return (
            self.x < other.right and other.x < self.right
            and self.y < other.bottom and other.y < self.bottom
        )


@dataclass(frozen=True)
class Layout:
    width: int
    height: int
    logo: Rect
    qr: Rect
    run_size: tuple[int, int]

    @property
    def qr_zone(self) -> Rect:
        """Vùng cấm: khung QR cộng phần đệm."""
        return self.qr.inflate(QR_PADDING)

    @property
    def logo_zone(self) -> Rect:
        return self.logo.inflate(LOGO_PADDING)


def fit_within(size: tuple[int, int], limit: tuple[float, float]) -> tuple[int, int]:
    """Thu nhỏ theo tỷ lệ cho vừa ``limit``; không bao giờ phóng to."""
    width, height = size
    scale = min(1.0, limit[0] / width, limit[1] / height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def cover_crop_box(source: tuple[int, int], target: tuple[int, int]) -> tuple[float, float, float, float]:
    """Vùng cắt ở chính giữa ảnh nguồn, có cùng tỷ lệ với khung đích."""
    sw, sh = source
    tw, th = target
    scale = max(tw / sw, th / sh)
    cw, ch = min(sw, tw / scale), min(sh, th / scale)
    left, top = (sw - cw) / 2, (sh - ch) / 2
    return left, top, left + cw, top + ch


def compute_layout(
    frame: tuple[int, int],
    logo_size: tuple[int, int],
    qr_size: tuple[int, int],
    run_size: tuple[int, int],
) -> Layout:
    width, height = frame

    def limited(size, ratio):
        return fit_within(size, (width * ratio[0], height * ratio[1]))

    logo_w, logo_h = limited(logo_size, LOGO_LIMIT)
    qr_w, qr_h = limited(qr_size, QR_LIMIT)
    return Layout(
        width=width,
        height=height,
        logo=Rect(EDGE, EDGE, logo_w, logo_h),
        qr=Rect(width - qr_w - EDGE, (height - qr_h) // 2, qr_w, qr_h),
        run_size=limited(run_size, RUN_LIMIT),
    )


def load_rgba(path: str | Path) -> Image.Image:
    with Image.open(path) as image:
        return image.convert("RGBA")


def resize_layer(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    return image if image.size == size else image.resize(size, Image.Resampling.LANCZOS)


def compose_base(layout: Layout, background: Image.Image, logo: Image.Image, qr: Image.Image) -> Image.Image:
    """Ảnh nền hoàn chỉnh (chưa có logo chuyển động), dùng cho mọi khung hình."""
    frame = (layout.width, layout.height)
    base = Image.new("RGBA", frame, (0, 0, 0, 255))
    base.alpha_composite(
        background.resize(frame, Image.Resampling.LANCZOS, box=cover_crop_box(background.size, frame))
    )
    for image, rect in ((logo, layout.logo), (qr, layout.qr)):
        base.alpha_composite(resize_layer(image, (int(rect.w), int(rect.h))), (int(rect.x), int(rect.y)))
    return base.convert("RGB")
