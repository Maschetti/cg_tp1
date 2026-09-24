"""Estruturas de dados geometricas: pontos, retas e poligonos."""
import math


def _dist_point_segment(p, a, b):
    px, py = p
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy)


def _point_in_polygon(p, poly):
    x, y = p
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi
        ):
            inside = not inside
        j = i
    return inside


class Shape:
    """Base para qualquer objeto geometrico composto por vertices."""

    kind = "shape"
    color = (255, 255, 255)

    def __init__(self, points):
        self.points = [list(p) for p in points]
        self.selected = False

    def centroid(self):
        n = len(self.points)
        cx = sum(p[0] for p in self.points) / n
        cy = sum(p[1] for p in self.points) / n
        return cx, cy

    def bbox(self):
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        return min(xs), min(ys), max(xs), max(ys)

    def intersects_rect(self, rx0, ry0, rx1, ry1):
        bx0, by0, bx1, by1 = self.bbox()
        return not (bx1 < rx0 or bx0 > rx1 or by1 < ry0 or by0 > ry1)

    def hit(self, pos, tol=6):
        raise NotImplementedError


class PointShape(Shape):
    kind = "point"
    color = (255, 200, 60)

    def hit(self, pos, tol=6):
        return math.hypot(pos[0] - self.points[0][0], pos[1] - self.points[0][1]) <= tol + 3


class LineShape(Shape):
    kind = "line"
    color = (80, 200, 255)

    def hit(self, pos, tol=6):
        return _dist_point_segment(pos, self.points[0], self.points[1]) <= tol


class Polygon(Shape):
    kind = "polygon"
    color = (120, 255, 140)

    def hit(self, pos, tol=6):
        if _point_in_polygon(pos, self.points):
            return True
        n = len(self.points)
        for i in range(n):
            a = self.points[i]
            b = self.points[(i + 1) % n]
            if _dist_point_segment(pos, a, b) <= tol:
                return True
        return False


class Circle(Shape):
    """Armazenado como centro (self.points[0]) + raio (escalar), que e
    de fato o que define uma circunferencia -- nao um segundo ponto
    "na borda" carregado so pra derivar a distancia."""

    kind = "circle"
    color = (255, 140, 220)

    def __init__(self, center, radius):
        super().__init__([center])
        self.radius = radius

    def center(self):
        return self.points[0]

    def bbox(self):
        cx, cy = self.points[0]
        r = self.radius
        return cx - r, cy - r, cx + r, cy + r

    def hit(self, pos, tol=6):
        cx, cy = self.points[0]
        d = math.hypot(pos[0] - cx, pos[1] - cy)
        return d <= self.radius + tol
