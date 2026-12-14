"""Gera as medicoes e figuras usadas no relatorio tecnico (relatorio.tex).

Uso (a partir da raiz do projeto):  py relatorio/benchmark.py
Saidas: relatorio/resultados.tex (macros/tabelas) e relatorio/figuras/*.png
"""
import math
import os
import random
import struct
import sys
import time
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.rasterize import dda_line, bresenham_line, bresenham_circle, scanline_fill  # noqa: E402
from src.clip import cohen_sutherland_clip, liang_barsky_clip  # noqa: E402
from src.antialiasing import (  # noqa: E402
    supersample_line, supersample_circle, area_sample_line, area_sample_circle,
)

OUT = os.path.join(ROOT, "relatorio")
FIG = os.path.join(OUT, "figuras")
random.seed(42)


def bench(fn, args_list, reps=3):
    best = float("inf")
    for _ in range(reps):
        t0 = time.perf_counter()
        for a in args_list:
            fn(*a)
        best = min(best, time.perf_counter() - t0)
    return best / len(args_list) * 1e6  # microssegundos por chamada


# ------------------------------------------------------------------ PNG
def save_png(path, w, h, pixels, scale=1):
    """pixels: lista de linhas de (r,g,b). Amplia por 'scale' (vizinho mais proximo)."""
    raw = bytearray()
    for y in range(h * scale):
        raw.append(0)
        row = pixels[y // scale]
        for x in range(w * scale):
            raw.extend(row[x // scale])

    def chunk(tag, data):
        c = tag + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w * scale, h * scale, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def canvas(w, h, bg=(255, 255, 255)):
    return [[bg for _ in range(w)] for _ in range(h)]


def put(img, x, y, c, alpha=1.0):
    h, w = len(img), len(img[0])
    if 0 <= x < w and 0 <= y < h:
        bg = img[y][x]
        img[y][x] = tuple(int(c[i] * alpha + bg[i] * (1 - alpha)) for i in range(3))


# ------------------------------------------------------------------ 1. Retas
results = {}
N = 2000
lines = [(random.uniform(0, 900), random.uniform(0, 700),
          random.uniform(0, 900), random.uniform(0, 700)) for _ in range(N)]

results["dda_us"] = bench(dda_line, lines)
results["bres_us"] = bench(bresenham_line, lines)

diff_lines = 0
diff_pixels = 0
total_pixels = 0
same_count = 0
max_dev_dda = 0.0
max_dev_bres = 0.0
for l in lines:
    a = dda_line(*l)
    b = bresenham_line(*l)
    total_pixels += len(b)
    if len(a) == len(b):
        same_count += 1
    sa, sb = set(a), set(b)
    d = len(sa ^ sb)
    if d:
        diff_lines += 1
        diff_pixels += len(sa - sb)
    # desvio perpendicular maximo em relacao a reta ideal (extremos arredondados)
    x0, y0, x1, y1 = (round(v) for v in l)
    L = math.hypot(x1 - x0, y1 - y0) or 1
    for pts, key in ((a, "dda"), (b, "bres")):
        m = max(abs((x1 - x0) * (y0 - py) - (x0 - px) * (y1 - y0)) / L for px, py in pts)
        if key == "dda":
            max_dev_dda = max(max_dev_dda, m)
        else:
            max_dev_bres = max(max_dev_bres, m)

results["n_lines"] = N
results["avg_px_line"] = total_pixels / N
results["same_count_pct"] = 100 * same_count / N
results["diff_lines_pct"] = 100 * diff_lines / N
results["diff_px_pct"] = 100 * diff_pixels / total_pixels
results["dev_dda"] = max_dev_dda
results["dev_bres"] = max_dev_bres

# tempo por comprimento
len_rows = []
for L in (10, 100, 500, 1000):
    args = []
    for _ in range(300):
        ang = random.uniform(0, 2 * math.pi)
        x0, y0 = 1000, 1000
        args.append((x0, y0, x0 + L * math.cos(ang), y0 + L * math.sin(ang)))
    len_rows.append((L, bench(dda_line, args), bench(bresenham_line, args)))

# ------------------------------------------------------------------ 2. Circulo
circ_rows = []
for r in (10, 50, 100, 300):
    args = [(500, 500, r)] * 200
    t = bench(bresenham_circle, args)
    n = len(bresenham_circle(500, 500, r))
    circ_rows.append((r, n, t, 2 * math.pi * r))

# ------------------------------------------------------------------ 3. Scanline
def regular_poly(n, r, cx=400, cy=400):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]

fill_rows = []
for n, r in ((3, 100), (8, 100), (32, 100), (8, 300)):
    poly = regular_poly(n, r)
    px = scanline_fill(poly)
    area = 0.5 * abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n)))
    t = bench(scanline_fill, [(poly,)] * 20)
    fill_rows.append((n, r, len(px), area, t))

# ------------------------------------------------------------------ 4. Recorte
W = (200, 150, 700, 550)
cases = {
    "aceite trivial (dentro)": lambda: (random.uniform(210, 690), random.uniform(160, 540),
                                       random.uniform(210, 690), random.uniform(160, 540)),
    "rejeição trivial (fora)": lambda: (random.uniform(0, 190), random.uniform(0, 140),
                                       random.uniform(0, 190), random.uniform(0, 700)),
    "cruza a janela": lambda: (random.uniform(0, 150), random.uniform(0, 700),
                              random.uniform(750, 900), random.uniform(0, 700)),
    "aleatório": lambda: (random.uniform(0, 900), random.uniform(0, 700),
                         random.uniform(0, 900), random.uniform(0, 700)),
}
clip_rows = []
max_err = 0.0
mismatch = 0
for name, gen in cases.items():
    segs = [gen() + W for _ in range(5000)]
    tcs = bench(cohen_sutherland_clip, segs)
    tlb = bench(liang_barsky_clip, segs)
    for s in segs:
        a = cohen_sutherland_clip(*s)
        b = liang_barsky_clip(*s)
        if (a is None) != (b is None):
            mismatch += 1
        elif a is not None:
            # compara como conjunto de extremos
            e = min(max(abs(a[i] - b[i]) for i in range(4)),
                    max(abs(a[0] - b[2]), abs(a[1] - b[3]), abs(a[2] - b[0]), abs(a[3] - b[1])))
            max_err = max(max_err, e)
    clip_rows.append((name, tcs, tlb, tcs / tlb))
results["clip_mismatch"] = mismatch
results["clip_maxerr"] = max_err

# ------------------------------------------------------------------ 5. Antialiasing
aa_lines = [(random.uniform(50, 850), random.uniform(50, 650),
             random.uniform(50, 850), random.uniform(50, 650)) for _ in range(100)]
aa_rows = [("Sem AA (Bresenham)", bench(bresenham_line, aa_lines),
            sum(len(bresenham_line(*l)) for l in aa_lines) / len(aa_lines))]
for f in (2, 3, 4, 6, 8):
    fn = lambda *l, f=f: supersample_line(*l, factor=f)
    aa_rows.append((f"SSAA ${f}\\times{f}$", bench(fn, aa_lines, reps=2),
                    sum(len(fn(*l)) for l in aa_lines) / len(aa_lines)))
for wdt in (1.0, 2.0):
    fn = lambda *l, wdt=wdt: area_sample_line(*l, line_width=wdt)
    aa_rows.append((f"Área (esp. {wdt:.0f}\\,px)", bench(fn, aa_lines[:30], reps=2),
                    sum(len(fn(*l)) for l in aa_lines[:30]) / 30))

# Custo da area-sampling em funcao da inclinacao (caixa envolvente)
slope_rows = []
for ang in (0, 15, 45):
    a = math.radians(ang)
    l = (100, 100, 100 + 400 * math.cos(a), 100 + 400 * math.sin(a))
    t = bench(lambda *x: area_sample_line(*x), [l] * 3)
    ts = bench(lambda *x: supersample_line(*x, factor=4), [l] * 3)
    slope_rows.append((ang, t, ts))

# ------------------------------------------------------------------ Figuras
S = 10  # ampliacao


def fig_lines():
    w, h = 42, 16
    img = canvas(w * 2 + 3, h)
    seg = (1, 2, 40, 13)
    for x, y in dda_line(*seg):
        put(img, x, y, (30, 80, 200))
    for x, y in bresenham_line(*seg):
        put(img, x + w + 3, y, (200, 60, 40))
    for y in range(h):
        for x in range(w, w + 3):
            img[y][x] = (190, 190, 190)
    save_png(os.path.join(FIG, "retas_dda_bresenham.png"), len(img[0]), h, img, S)

    # diferenca sobreposta numa reta onde os algoritmos divergem
    w2, h2 = 40, 20
    img = canvas(w2, h2)
    # procura o segmento (dentro da imagem) com mais pixels divergentes
    best = None
    for x1 in range(20, 39):
        for y1 in range(5, 19):
            sa, sb = set(dda_line(1, 1, x1, y1)), set(bresenham_line(1, 1, x1, y1))
            if best is None or len(sa - sb) > best[0]:
                best = (len(sa - sb), (1, 1, x1, y1))
    seg = best[1]
    a, b = set(dda_line(*seg)), set(bresenham_line(*seg))
    for x, y in a & b:
        put(img, x, y, (60, 60, 60))
    for x, y in a - b:
        put(img, x, y, (30, 80, 200))
    for x, y in b - a:
        put(img, x, y, (200, 60, 40))
    save_png(os.path.join(FIG, "retas_diferenca.png"), w2, h2, img, S)
    return len(a - b)


def fig_circle_fill():
    w, h = 70, 34
    img = canvas(w, h)
    for x, y in bresenham_circle(16, 16, 14):
        put(img, x, y, (20, 20, 20))
    poly = [(38, 3), (66, 10), (58, 30), (44, 20), (36, 28)]
    for x, y in scanline_fill(poly):
        put(img, x, y, (170, 170, 170))
    n = len(poly)
    for i in range(n):
        for x, y in bresenham_line(*poly[i], *poly[(i + 1) % n]):
            put(img, x, y, (20, 20, 20))
    save_png(os.path.join(FIG, "circulo_scanline.png"), w, h, img, S)


def fig_aa():
    w, h = 36, 22
    seg = (2, 3, 33, 18)
    panels = []
    titles = []
    img = canvas(w, h)
    for x, y in bresenham_line(*seg):
        put(img, x, y, (0, 0, 0))
    panels.append(img)
    for f in (2, 4, 8):
        img = canvas(w, h)
        for x, y, al in supersample_line(*seg, factor=f):
            put(img, x, y, (0, 0, 0), al)
        panels.append(img)
    img = canvas(w, h)
    for x, y, al in area_sample_line(*seg, line_width=1.0):
        put(img, x, y, (0, 0, 0), al)
    panels.append(img)
    names = ["aa_none", "aa_ssaa2", "aa_ssaa4", "aa_ssaa8", "aa_area"]
    for p, nm in zip(panels, names):
        save_png(os.path.join(FIG, nm + ".png"), w, h, p, S)

    w, h = 30, 30
    img = canvas(w * 3 + 4, h)
    for x, y in bresenham_circle(14, 14, 12):
        put(img, x, y, (0, 0, 0))
    for x, y, al in supersample_circle(14, 14, 12, factor=4):
        put(img, x + w + 2, y, (0, 0, 0), al)
    for x, y, al in area_sample_circle(14, 14, 12, line_width=1.0):
        put(img, x + 2 * w + 4, y, (0, 0, 0), al)
    for y in range(h):
        for x in (w, w + 1, 2 * w + 2, 2 * w + 3):
            img[y][x] = (190, 190, 190)
    save_png(os.path.join(FIG, "aa_circulo.png"), len(img[0]), h, img, S)


def fig_clip():
    w, h = 90, 60
    img = canvas(w, h)
    xmin, ymin, xmax, ymax = 20, 12, 70, 46
    segs = [(5, 5, 85, 55), (10, 40, 50, 2), (35, 38, 62, 22), (2, 52, 88, 50), (75, 5, 88, 30)]
    for s in segs:
        for x, y in bresenham_line(*s):
            put(img, x, y, (200, 200, 200))
    for s in segs:
        r = liang_barsky_clip(*s, xmin, ymin, xmax, ymax)
        if r:
            for x, y in bresenham_line(*r):
                put(img, x, y, (200, 50, 40))
    for x in range(xmin, xmax + 1):
        for y in (ymin, ymax):
            if x % 2 == 0:
                put(img, x, y, (240, 150, 30))
    for y in range(ymin, ymax + 1):
        for x in (xmin, xmax):
            if y % 2 == 0:
                put(img, x, y, (240, 150, 30))
    save_png(os.path.join(FIG, "recorte.png"), w, h, img, 8)


diff_fig = fig_lines()
fig_circle_fill()
fig_aa()
fig_clip()

# ------------------------------------------------------------------ Saida LaTeX
def f(v, d=1):
    return f"{v:.{d}f}".replace(".", "{,}")


with open(os.path.join(OUT, "resultados.tex"), "w", encoding="utf-8") as out:
    w = out.write
    w("% Arquivo gerado automaticamente por benchmark.py -- nao editar a mao.\n")
    w(f"\\newcommand{{\\pyver}}{{{sys.version.split()[0]}}}\n")
    w(f"\\newcommand{{\\nLinhas}}{{{N}}}\n")
    w(f"\\newcommand{{\\tDDA}}{{{f(results['dda_us'])}}}\n")
    w(f"\\newcommand{{\\tBres}}{{{f(results['bres_us'])}}}\n")
    w(f"\\newcommand{{\\razaoRetas}}{{{f(results['dda_us'] / results['bres_us'], 2)}}}\n")
    w(f"\\newcommand{{\\pxMedio}}{{{f(results['avg_px_line'])}}}\n")
    w(f"\\newcommand{{\\retasDiferentes}}{{{f(results['diff_lines_pct'])}}}\n")
    w(f"\\newcommand{{\\pxDiferentes}}{{{f(results['diff_px_pct'], 2)}}}\n")
    w(f"\\newcommand{{\\mesmoTamanho}}{{{f(results['same_count_pct'])}}}\n")
    w(f"\\newcommand{{\\desvioDDA}}{{{f(results['dev_dda'], 3)}}}\n")
    w(f"\\newcommand{{\\desvioBres}}{{{f(results['dev_bres'], 3)}}}\n")
    w(f"\\newcommand{{\\clipDivergencias}}{{{results['clip_mismatch']}}}\n")
    mant, expo = f"{results['clip_maxerr']:.1e}".split("e")
    w(f"\\newcommand{{\\clipErroMax}}{{${mant.replace('.', '{,}')}\\times 10^{{{int(expo)}}}$}}\n")
    w(f"\\newcommand{{\\pxDiffFigura}}{{{diff_fig}}}\n")

    w("\\newcommand{\\tabelaComprimento}{%\n")
    for L, a, b in len_rows:
        w(f"{L} & {f(a)} & {f(b)} & {f(a / b, 2)} \\\\\n")
    w("}\n")
    w("\\newcommand{\\tabelaCirculo}{%\n")
    for r, n, t, per in circ_rows:
        w(f"{r} & {n} & {f(per)} & {f(t)} \\\\\n")
    w("}\n")
    w("\\newcommand{\\tabelaScanline}{%\n")
    for n, r, px, area, t in fill_rows:
        w(f"{n} & {r} & {px} & {f(area)} & {f(100 * (px - area) / area, 2)} & {f(t / 1000, 2)} \\\\\n")
    w("}\n")
    w("\\newcommand{\\tabelaRecorte}{%\n")
    for name, a, b, ratio in clip_rows:
        w(f"{name.capitalize()} & {f(a, 2)} & {f(b, 2)} & {f(ratio, 2)} \\\\\n")
    w("}\n")
    base = aa_rows[0][1]
    w("\\newcommand{\\tabelaAA}{%\n")
    for name, t, px in aa_rows:
        w(f"{name} & {f(t)} & {f(px)} & {f(t / base)}$\\times$ \\\\\n")
    w("}\n")
    w("\\newcommand{\\tabelaInclinacao}{%\n")
    for ang, t, ts in slope_rows:
        w(f"{ang}\\textdegree & {f(t / 1000, 2)} & {f(ts / 1000, 2)} \\\\\n")
    w("}\n")

print(results)
for r in (len_rows, circ_rows, fill_rows, clip_rows, aa_rows, slope_rows):
    for row in r:
        print(row)
