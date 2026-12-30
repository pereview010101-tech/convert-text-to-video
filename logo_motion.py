"""Quỹ đạo của ``logo-run.png``: các đoạn thẳng lặp theo chu kỳ, luôn tránh vùng QR.

Mỗi kiểu di chuyển sinh ra một danh sách đoạn (Segment). Cả đoạn được kiểm tra bằng AABB quét
(swept AABB), nên logo không thể cắt ngang vùng cấm giữa hai khung hình. Cùng danh sách đó được
đổi thành biểu thức cho bộ lọc ``overlay`` của FFmpeg.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from layout_compositor import Layout, Rect

MOTIONS: dict[str, str] = {
    "static": "Đứng yên góc an toàn",
    "jump": "Nhảy điểm (jump)",
    "glide": "Trượt mượt (glide)",
    "bounce": "Nảy biên (bounce)",
    "patrol": "Tuần tra (patrol)",
    "drift_dodge": "Trôi né QR (drift_dodge)",
}
DEFAULT_MOTION = "glide"

MARGIN = 16  # khoảng cách tối thiểu tới mép khung hình
EPS = 1e-6

Point = tuple[float, float]


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    p0: Point
    p1: Point
    ease: bool = False


class Arena:
    """Không gian hợp lệ cho góc trên trái của logo."""

    def __init__(self, layout: Layout):
        self.w, self.h = layout.run_size
        self.qr = layout.qr_zone
        self.logo = layout.logo_zone
        self.min_x = self.min_y = float(MARGIN)
        self.max_x = float(layout.width - self.w - MARGIN)
        self.max_y = float(layout.height - self.h - MARGIN)
        # Tổng Minkowski: điểm (x, y) nằm trong các khung này <=> logo đè lên vật cản.
        self.blocks = [
            Rect(z.x - self.w, z.y - self.h, z.w + self.w, z.h + self.h) for z in (self.qr, self.logo)
        ]
        self.speed = layout.width * 0.09  # px/giây

    def inside(self, p: Point) -> bool:
        return (
            self.min_x - EPS <= p[0] <= self.max_x + EPS and self.min_y - EPS <= p[1] <= self.max_y + EPS
        )

    def clear(self, p0: Point, p1: Point) -> bool:
        """True nếu logo trượt thẳng p0 -> p1 mà không chạm vật cản và không ra ngoài khung."""
        if not (self.inside(p0) and self.inside(p1)):
            return False
        delta = (p1[0] - p0[0], p1[1] - p0[1])
        for block in self.blocks:
            enter, leave, _ = ray_times(p0, delta, block)
            if enter < leave and leave > EPS and enter < 1 - EPS:
                return False
        return True

    def random_point(self, rng: random.Random) -> Point:
        return (
            float(round(rng.uniform(self.min_x, self.max_x))),
            float(round(rng.uniform(self.min_y, self.max_y))),
        )


def ray_times(p: Point, d: Point, block: Rect) -> tuple[float, float, int]:
    """Khoảng tham số mà tia p + t*d nằm trong ``block`` và trục (0=x, 1=y) chạm vào cuối cùng."""
    enter, leave, axis = -math.inf, math.inf, 0
    for i, (lo, hi) in enumerate(((block.x, block.right), (block.y, block.bottom))):
        if abs(d[i]) < 1e-12:
            if not (lo + EPS < p[i] < hi - EPS):
                return math.inf, -math.inf, i
            continue
        t0, t1 = sorted(((lo - p[i]) / d[i], (hi - p[i]) / d[i]))
        if t0 > enter:
            enter, axis = t0, i
        leave = min(leave, t1)
    return enter, leave, axis


class MotionPath:
    def __init__(self, segments: list[Segment]):
        self.segments = segments
        self.period = segments[-1].end

    def position(self, t: float) -> Point:
        t %= self.period
        for seg in self.segments:
            if t < seg.end:
                break
        u = (t - seg.start) / (seg.end - seg.start)
        if seg.ease:
            u = (1 - math.cos(math.pi * u)) / 2
        return tuple(a + (b - a) * u for a, b in zip(seg.p0, seg.p1))

    def ffmpeg_exprs(self) -> tuple[str, str]:
        """Biểu thức x, y theo ``t`` (cần đặt trong nháy đơn trong filtergraph)."""
        return self._expr(0), self._expr(1)

    def _expr(self, axis: int) -> str:
        def leaf(seg: Segment) -> str:
            a, b = seg.p0[axis], seg.p1[axis]
            if abs(b - a) < 1e-3:
                return f"{a:.2f}"
            u = f"(ld(0)-{seg.start:.3f})/{seg.end - seg.start:.3f}"
            if seg.ease:
                u = f"(1-cos(PI*{u}))/2"
            return f"{a:.2f}{b - a:+.2f}*{u}"

        # Cây nhị phân: độ sâu log2(n), tránh giới hạn lồng nhau của bộ phân tích FFmpeg.
        def tree(segs: list[Segment]) -> str:
            if len(segs) == 1:
                return leaf(segs[0])
            mid = len(segs) // 2
            return f"if(lt(ld(0),{segs[mid].start:.3f}),{tree(segs[:mid])},{tree(segs[mid:])})"

        return f"st(0,mod(t,{self.period:.3f}));{tree(self.segments)}"


# ------------------------------------------------------------ các kiểu di chuyển


def _chain(points: list[Point], speed: float, ease: bool = False, hold: float = 0.0) -> list[Segment]:
    """Nối các điểm thành đoạn chuyển động, bỏ đoạn dài bằng 0."""
    segments: list[Segment] = []
    t = 0.0
    for p0, p1 in zip(points, points[1:]):
        distance = math.dist(p0, p1)
        if distance < EPS:
            continue
        duration = max(distance / speed, 0.1)
        segments.append(Segment(t, t + duration, p0, p1, ease))
        t += duration
        if hold:
            segments.append(Segment(t, t + hold, p1, p1))
            t += hold
    return segments


def _static(arena: Arena) -> list[Segment]:
    corners = [
        (arena.min_x, arena.max_y),
        (arena.max_x, arena.max_y),
        (arena.max_x, arena.min_y),
        (arena.min_x, arena.min_y),
    ]
    for corner in corners:
        if arena.clear(corner, corner):
            return [Segment(0, 1, corner, corner)]
    raise ValueError("Không còn góc trống cho logo-run.png")


def _random_tour(arena: Arena, count: int, need_clear_line: bool) -> list[Point]:
    """Chuỗi điểm ngẫu nhiên khép kín (seed cố định để bản xem trước giống bản xuất)."""
    rng = random.Random(20)
    min_step = (arena.max_x - arena.min_x) * 0.2

    def ok(a: Point, b: Point) -> bool:
        if math.dist(a, b) < min_step:
            return False
        return arena.clear(a, b) if need_clear_line else arena.clear(b, b)

    points = [_static(arena)[0].p0]
    for _ in range(20000):
        candidate = arena.random_point(rng)
        if ok(points[-1], candidate):
            points.append(candidate)
            if len(points) >= count and ok(candidate, points[0]):
                return points
            if len(points) >= count:
                points.pop()
    raise ValueError("Không tìm được quỹ đạo tránh QR")


def _jump(arena: Arena) -> list[Segment]:
    hold = 2.0
    points = _random_tour(arena, 14, need_clear_line=False)
    return [Segment(i * hold, (i + 1) * hold, p, p) for i, p in enumerate(points)]


def _glide(arena: Arena) -> list[Segment]:
    points = _random_tour(arena, 14, need_clear_line=True)
    return _chain(points + points[:1], arena.speed, ease=True, hold=0.6)


def _bounce(arena: Arena) -> list[Segment]:
    walls = ((arena.min_x, arena.max_x), (arena.min_y, arena.max_y))
    p: Point = _static(arena)[0].p0
    d = [0.80, -0.60]
    points = [p]
    for _ in range(45):
        best, axis = math.inf, 0
        for i in (0, 1):
            wall = walls[i][1] if d[i] > 0 else walls[i][0]
            t = max(0.0, (wall - p[i]) / d[i])
            if t < best:
                best, axis = t, i
        for block in arena.blocks:
            enter, leave, hit = ray_times(p, (d[0], d[1]), block)
            if -EPS < enter < leave and enter < best:
                best, axis = max(0.0, enter), hit
        p = tuple(min(max(p[i] + d[i] * best, walls[i][0]), walls[i][1]) for i in (0, 1))
        d[axis] = -d[axis]
        points.append(p)
    # Đi rồi quay ngược lại đúng đường cũ: chu kỳ khép kín, không bị giật khi lặp.
    return _chain(points + points[-2::-1], arena.speed * 1.3)


def _patrol(arena: Arena) -> list[Segment]:
    left, right = arena.min_x, arena.qr.x - arena.w
    top, bottom = max(arena.min_y, arena.logo.bottom), arena.max_y
    loop = [(left, bottom), (right, bottom), (right, top), (left, top), (left, bottom)]
    return _chain(loop, arena.speed)


def _smoothstep(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def _drift_dodge(arena: Arena) -> list[Segment]:
    """Trôi theo đường Lissajous; biên trái/phải co lại mượt khi đi ngang logo/QR."""
    qr, logo = arena.blocks
    guard, ramp = 10.0, 40.0

    def openness(y: float, block: Rect) -> float:
        """0 khi đang ngang vật cản, tăng dần tới 1 khi đã vượt hẳn lên trên/xuống dưới."""
        outside = max(block.y - y, y - block.bottom) - guard
        return _smoothstep(outside / ramp)

    def at(phase: float) -> Point:
        y = arena.min_y + (arena.max_y - arena.min_y) * (1 + math.cos(2 * phase + 0.4)) / 2
        narrow_right, narrow_left = qr.x - 2, max(arena.min_x, logo.right + 2)
        right = narrow_right + (arena.max_x - narrow_right) * openness(y, qr)
        left = narrow_left + (arena.min_x - narrow_left) * openness(y, logo)
        return left + (right - left) * (1 + math.sin(3 * phase)) / 2, y

    count, step = 160, 0.6
    points = [at(2 * math.pi * i / count) for i in range(count)]
    points.append(points[0])
    return [Segment(i * step, (i + 1) * step, a, b) for i, (a, b) in enumerate(zip(points, points[1:]))]


_BUILDERS = {
    "static": _static,
    "jump": _jump,
    "glide": _glide,
    "bounce": _bounce,
    "patrol": _patrol,
    "drift_dodge": _drift_dodge,
}


def build_path(layout: Layout, motion: str) -> MotionPath:
    """Tạo quỹ đạo và kiểm tra từng đoạn; ném ValueError nếu không thể tránh vùng cấm."""
    arena = Arena(layout)
    segments = _BUILDERS[motion](arena)
    if not all(arena.clear(s.p0, s.p1) for s in segments):
        raise ValueError(f"Quỹ đạo '{motion}' chạm vùng cấm")
    return MotionPath(segments)
