"""Transformacoes geometricas 2D via matrizes homogeneas 3x3.

Todas as transformacoes recebem os fatores informados pelo usuario em
tempo de execucao (sliders da interface) -- nenhum valor fica fixo no
codigo.
"""
import math


def mat_identity():
    return [[1, 0, 0], [0, 1, 0], [0, 0, 1]]


def mat_mult(a, b):
    result = [[0.0] * 3 for _ in range(3)]
    for i in range(3):
        for j in range(3):
            result[i][j] = sum(a[i][k] * b[k][j] for k in range(3))
    return result


def mat_translate(tx, ty):
    return [[1, 0, tx], [0, 1, ty], [0, 0, 1]]


def mat_scale(sx, sy, cx=0.0, cy=0.0):
    if cx or cy:
        to_origin = mat_translate(-cx, -cy)
        scale = [[sx, 0, 0], [0, sy, 0], [0, 0, 1]]
        back = mat_translate(cx, cy)
        return mat_mult(back, mat_mult(scale, to_origin))
    return [[sx, 0, 0], [0, sy, 0], [0, 0, 1]]


def mat_rotate(angle_deg, cx=0.0, cy=0.0):
    a = math.radians(angle_deg)
    c, s = math.cos(a), math.sin(a)
    rot = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    if cx or cy:
        to_origin = mat_translate(-cx, -cy)
        back = mat_translate(cx, cy)
        return mat_mult(back, mat_mult(rot, to_origin))
    return rot


def mat_reflect(axis, cx=0.0, cy=0.0):
    """axis: 'x', 'y' ou 'xy' (origem)."""
    if axis == "x":
        base = [[1, 0, 0], [0, -1, 0], [0, 0, 1]]
    elif axis == "y":
        base = [[-1, 0, 0], [0, 1, 0], [0, 0, 1]]
    elif axis == "xy":
        base = [[-1, 0, 0], [0, -1, 0], [0, 0, 1]]
    else:
        raise ValueError("axis deve ser 'x', 'y' ou 'xy'")
    if cx or cy:
        to_origin = mat_translate(-cx, -cy)
        back = mat_translate(cx, cy)
        return mat_mult(back, mat_mult(base, to_origin))
    return base


def apply_matrix(points, matrix):
    out = []
    for x, y in points:
        nx = matrix[0][0] * x + matrix[0][1] * y + matrix[0][2]
        ny = matrix[1][0] * x + matrix[1][1] * y + matrix[1][2]
        out.append([nx, ny])
    return out
