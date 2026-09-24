"""Algoritmos de recorte (clipping) de segmentos de reta contra uma
janela retangular: Cohen-Sutherland (regioes codificadas) e
Liang-Barsky (equacao parametrica da reta).

Ambas as funcoes recebem os extremos do segmento e os limites da
janela e devolvem (x0, y0, x1, y1) recortado, ou None se o segmento
cai inteiramente fora da janela."""

INSIDE = 0
LEFT = 1
RIGHT = 2
TOP = 4
BOTTOM = 8


def _region_code(x, y, xmin, ymin, xmax, ymax):
    code = INSIDE
    if x < xmin:
        code |= LEFT
    elif x > xmax:
        code |= RIGHT
    if y < ymin:
        code |= TOP
    elif y > ymax:
        code |= BOTTOM
    return code


def cohen_sutherland_clip(x0, y0, x1, y1, xmin, ymin, xmax, ymax):
    code0 = _region_code(x0, y0, xmin, ymin, xmax, ymax)
    code1 = _region_code(x1, y1, xmin, ymin, xmax, ymax)

    while True:
        if code0 == 0 and code1 == 0:
            return (x0, y0, x1, y1)
        if code0 & code1 != 0:
            return None

        code_out = code0 if code0 != 0 else code1

        if code_out & TOP:
            x = x0 + (x1 - x0) * (ymin - y0) / (y1 - y0)
            y = ymin
        elif code_out & BOTTOM:
            x = x0 + (x1 - x0) * (ymax - y0) / (y1 - y0)
            y = ymax
        elif code_out & RIGHT:
            y = y0 + (y1 - y0) * (xmax - x0) / (x1 - x0)
            x = xmax
        else:  # LEFT
            y = y0 + (y1 - y0) * (xmin - x0) / (x1 - x0)
            x = xmin

        if code_out == code0:
            x0, y0 = x, y
            code0 = _region_code(x0, y0, xmin, ymin, xmax, ymax)
        else:
            x1, y1 = x, y
            code1 = _region_code(x1, y1, xmin, ymin, xmax, ymax)


def liang_barsky_clip(x0, y0, x1, y1, xmin, ymin, xmax, ymax):
    dx = x1 - x0
    dy = y1 - y0
    p = (-dx, dx, -dy, dy)
    q = (x0 - xmin, xmax - x0, y0 - ymin, ymax - y0)

    u0, u1 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if pi == 0:
            if qi < 0:
                return None
            continue
        t = qi / pi
        if pi < 0:
            if t > u1:
                return None
            if t > u0:
                u0 = t
        else:
            if t < u0:
                return None
            if t < u1:
                u1 = t

    nx0 = x0 + u0 * dx
    ny0 = y0 + u0 * dy
    nx1 = x0 + u1 * dx
    ny1 = y0 + u1 * dy
    return (nx0, ny0, nx1, ny1)


CLIP_ALGORITHMS = {
    "cohen_sutherland": cohen_sutherland_clip,
    "liang_barsky": liang_barsky_clip,
}
