"""Algoritmos de Antialiasing: Supersampling (SSAA) e Amostragem por Area.

Cada funcao retorna uma lista de tuplas (x, y, alpha), onde (x, y) sao as
coordenadas inteiras do pixel na tela e alpha (0.0 a 1.0) representa a
intensidade/cobertura calculada para mistura (alpha blending) com o fundo.
"""
import math
from collections import defaultdict
from .rasterize import LINE_ALGORITHMS, bresenham_circle


def _dilate_subpixels(subpixels, factor):
    """Expande o traco de 1 subpixel para uma espessura equivalente a ~1 pixel
    real na grade NxN, garantindo que o centro do traco atinja cobertura 1.0 e
    apenas as bordas recebam valores intermediarios de alpha."""
    half = factor // 2
    offsets = [
        (dx, dy)
        for dx in range(-half, half + 1)
        for dy in range(-half, half + 1)
        if dx * dx + dy * dy <= (half + 0.35) ** 2
    ]
    thick_subpixels = set()
    for sx, sy in subpixels:
        for dx, dy in offsets:
            thick_subpixels.add((sx + dx, sy + dy))
    return thick_subpixels


# =====================================================================
# 1. SUPERSAMPLING (SSAA - Grade NxN)
# =====================================================================

def supersample_line(x0, y0, x1, y1, factor=2, base_algo="bresenham"):
    """Rasteriza a reta em resolucao (factor * W) x (factor * H) com
    centralizacao subpixel e faz o downsampling pela fracao NxN."""
    factor = max(1, int(factor))
    algo_fn = LINE_ALGORITHMS.get(base_algo, LINE_ALGORITHMS["bresenham"])

    if factor == 1:
        return [(x, y, 1.0) for x, y in algo_fn(x0, y0, x1, y1)]

    offset = factor // 2
    sx0, sy0 = x0 * factor + offset, y0 * factor + offset
    sx1, sy1 = x1 * factor + offset, y1 * factor + offset

    base_subpixels = algo_fn(sx0, sy0, sx1, sy1)
    subpixels = _dilate_subpixels(base_subpixels, factor)

    counts = defaultdict(int)
    for sx, sy in subpixels:
        px = int(math.floor(sx / factor))
        py = int(math.floor(sy / factor))
        counts[(px, py)] += 1

    total_subpixels = float(factor * factor)
    out = []
    for (px, py), count in counts.items():
        alpha = min(1.0, count / total_subpixels)
        out.append((px, py, alpha))
    return out


def supersample_circle(cx, cy, r, factor=2):
    """Rasteriza a circunferencia em grade subpixel NxN e calcula a media."""
    factor = max(1, int(factor))
    if factor == 1:
        return [(x, y, 1.0) for x, y in bresenham_circle(cx, cy, r)]

    offset = factor // 2
    base_subpixels = bresenham_circle(
        cx * factor + offset,
        cy * factor + offset,
        r * factor,
    )
    subpixels = _dilate_subpixels(base_subpixels, factor)

    counts = defaultdict(int)
    for sx, sy in subpixels:
        px = int(math.floor(sx / factor))
        py = int(math.floor(sy / factor))
        counts[(px, py)] += 1

    total_subpixels = float(factor * factor)
    out = []
    for (px, py), count in counts.items():
        alpha = min(1.0, count / total_subpixels)
        out.append((px, py, alpha))
    return out


# =====================================================================
# 2. AMOSTRAGEM POR AREA (Area Sampling - Cobertura Geometrica)
# =====================================================================

def _coverage_from_distance(dist, half_width, filter_radius=0.75):
    inner = half_width - filter_radius
    outer = half_width + filter_radius

    if dist <= inner:
        return 1.0
    if dist >= outer:
        return 0.0

    t = (outer - dist) / (2.0 * filter_radius)
    return max(0.0, min(1.0, t * t * (3.0 - 2.0 * t)))


def area_sample_line(x0, y0, x1, y1, line_width=1.0):
    line_width = max(0.5, float(line_width))
    half_w = line_width * 0.5
    filter_r = 0.75

    dx = x1 - x0
    dy = y1 - y0
    seg_len_sq = dx * dx + dy * dy

    margin = int(math.ceil(half_w + filter_r + 1))
    xmin = int(math.floor(min(x0, x1))) - margin
    xmax = int(math.ceil(max(x0, x1))) + margin
    ymin = int(math.floor(min(y0, y1))) - margin
    ymax = int(math.ceil(max(y0, y1))) + margin

    out = []
    if seg_len_sq == 0:
        for py in range(ymin, ymax + 1):
            for px in range(xmin, xmax + 1):
                d = math.hypot(px - x0, py - y0)
                alpha = _coverage_from_distance(d, half_w, filter_r)
                if alpha > 0.01:
                    out.append((px, py, alpha))
        return out

    for py in range(ymin, ymax + 1):
        for px in range(xmin, xmax + 1):
            t = ((px - x0) * dx + (py - y0) * dy) / seg_len_sq
            t_clamped = max(0.0, min(1.0, t))
            cx = x0 + t_clamped * dx
            cy = y0 + t_clamped * dy
            dist = math.hypot(px - cx, py - cy)

            alpha = _coverage_from_distance(dist, half_w, filter_r)
            if alpha > 0.01:
                out.append((px, py, alpha))
    return out


def area_sample_circle(cx, cy, r, line_width=1.0):
    line_width = max(0.5, float(line_width))
    half_w = line_width * 0.5
    filter_r = 0.75

    outer_bound = r + half_w + filter_r + 1
    inner_bound = max(0.0, r - half_w - filter_r - 1)

    xmin = int(math.floor(cx - outer_bound))
    xmax = int(math.ceil(cx + outer_bound))
    ymin = int(math.floor(cy - outer_bound))
    ymax = int(math.ceil(cy + outer_bound))

    out = []
    for py in range(ymin, ymax + 1):
        for px in range(xmin, xmax + 1):
            d_center = math.hypot(px - cx, py - cy)
            if d_center < inner_bound or d_center > outer_bound:
                continue
            dist_to_edge = abs(d_center - r)
            alpha = _coverage_from_distance(dist_to_edge, half_w, filter_r)
            if alpha > 0.01:
                out.append((px, py, alpha))
    return out