"""Algoritmos de rasterizacao: DDA e Bresenham para retas, Bresenham
para circunferencia. Cada funcao devolve a lista de pixels (x, y)
inteiros que devem ser acesos."""
import math


def dda_line(x0, y0, x1, y1):
    x0, y0, x1, y1 = round(x0), round(y0), round(x1), round(y1)
    dx = x1 - x0
    dy = y1 - y0
    steps = max(abs(dx), abs(dy))
    if steps == 0:
        return [(x0, y0)]

    x_inc = dx / steps
    y_inc = dy / steps
    points = []
    x, y = float(x0), float(y0)
    for _ in range(steps + 1):
        points.append((round(x), round(y)))
        x += x_inc
        y += y_inc
    return points


def bresenham_line(x0, y0, x1, y1):
    x0, y0, x1, y1 = round(x0), round(y0), round(x1), round(y1)
    points = []

    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy

    x, y = x0, y0
    while True:
        points.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy
    return points


def bresenham_circle(cx, cy, r):
    cx, cy, r = round(cx), round(cy), round(r)
    if r <= 0:
        return [(cx, cy)]

    points = set()

    def plot_octants(x, y):
        points.update((
            (cx + x, cy + y), (cx - x, cy + y),
            (cx + x, cy - y), (cx - x, cy - y),
            (cx + y, cy + x), (cx - y, cy + x),
            (cx + y, cy - x), (cx - y, cy - x),
        ))

    x = 0
    y = r
    d = 3 - 2 * r
    while x <= y:
        plot_octants(x, y)
        if d < 0:
            d += 4 * x + 6
        else:
            d += 4 * (x - y) + 10
            y -= 1
        x += 1
    return points


LINE_ALGORITHMS = {
    "dda": dda_line,
    "bresenham": bresenham_line,
}


def scanline_fill(points):
    """Preenchimento de poligono por varredura (scanline) com regra par-impar.

    Para cada linha horizontal y (amostrada no centro do pixel, y + 0.5),
    calcula as intersecoes com as arestas do poligono, ordena-as e pinta os
    pixels entre cada par de intersecoes (1a-2a, 3a-4a, ...).
    """
    n = len(points)
    if n < 3:
        return []

    ys = [p[1] for p in points]
    y_min = int(math.floor(min(ys)))
    y_max = int(math.ceil(max(ys)))

    pixels = []
    for y in range(y_min, y_max + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if y0 == y1:
                continue  # arestas horizontais nao geram intersecao
            # intervalo semiaberto evita contar o vertice duas vezes
            if (y0 <= yc < y1) or (y1 <= yc < y0):
                xs.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            x_start = int(math.ceil(xs[k] - 0.5))
            x_end = int(math.floor(xs[k + 1] - 0.5))
            for x in range(x_start, x_end + 1):
                pixels.append((x, y))
    return pixels
