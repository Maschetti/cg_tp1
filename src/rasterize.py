"""Algoritmos de rasterizacao: DDA e Bresenham para retas, Bresenham
para circunferencia. Cada funcao devolve a lista de pixels (x, y)
inteiros que devem ser acesos."""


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
