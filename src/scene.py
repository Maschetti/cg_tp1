"""Gerencia os objetos da area de desenho: criacao via clique, selecao
(clique simples ou regiao retangular) e manipulacao direta (arrastar
para mover, alca de rotacao e alcas de escala nos cantos).

O gizmo (caixa + alcas) e tratado como um conjunto de pontos que sofre
exatamente a mesma transformacao aplicada aos objetos selecionados, de
modo que ele acompanha rigidamente a rotacao/translacao/escala do
objeto -- nao e recalculado como bounding box a cada frame, senao a
alca de rotacao "descolaria" do objeto enquanto ele gira."""
import math

import pygame

from .geometry import PointShape, LineShape, Polygon, Circle
from .transform import apply_matrix, mat_translate, mat_rotate, mat_scale
from .rasterize import LINE_ALGORITHMS, bresenham_circle
from .clip import CLIP_ALGORITHMS

MODE_POINT = "point"
MODE_LINE = "line"
MODE_POLYGON = "polygon"
MODE_CIRCLE = "circle"
MODE_SELECT = "select"
MODE_CLIP = "clip"

HANDLE_SIZE = 9
ROTATE_OFFSET = 34
DRAG_THRESHOLD = 4
GIZMO_PAD = 18

CORNER_NAMES = ("tl", "tr", "br", "bl")
GIZMO_KEYS = CORNER_NAMES + ("rotate",)

MODE_DESCRIPTIONS = {
    MODE_POINT: "Ponto: clique para posicionar.",
    MODE_LINE: "Reta: clique 1 = inicio, clique 2 = fim.",
    MODE_POLYGON: "Poligono: clique para adicionar vertices, botao direito fecha.",
    MODE_CIRCLE: "Circulo: clique 1 = centro, clique 2 = raio.",
    MODE_SELECT: (
        "Selecionar: clique num objeto ou arraste uma regiao. "
        "Arraste de dentro move; alca amarela gira; cantos escalam."
    ),
    MODE_CLIP: (
        "Recorte: arraste para definir a janela. Retas/poligonos sao "
        "recortados ao vivo ao desenhar -- a forma continua inteira "
        "por baixo, entao ainda da pra mover/selecionar normalmente, "
        "e limpar a janela mostra tudo de novo no tamanho original."
    ),
}


class Scene:
    def __init__(self, canvas_rect):
        self.canvas_rect = canvas_rect
        self.shapes = []
        self.mode = MODE_POINT
        self.pending_points = []
        self.line_algorithm = "bresenham"

        # selecao por regiao retangular
        self.select_start = None
        self.select_rect = None

        # janela de recorte (retangulo) e algoritmo escolhido
        self.clip_algorithm = "cohen_sutherland"
        self.clip_start = None
        self.clip_rect = None

        # gizmo: pontos rigidos que acompanham a selecao (None = precisa recalcular)
        self.gizmo_points = None

        # estado do arraste ativo
        self.drag_mode = None  # None | 'move' | 'rotate' | 'tl'/'tr'/'br'/'bl'
        self.drag_pivot = None
        self.drag_start_pos = None
        self.drag_snapshot = None  # {id(shape): [[x,y],...]}
        self.drag_gizmo_snapshot = None  # {'tl': [x,y], ...}
        self.status_text = ""
        self.mouse_pos = None

    def set_mode(self, mode):
        self.pending_points = []
        self.mode = mode

    def set_line_algorithm(self, name):
        self.line_algorithm = name

    def set_clip_algorithm(self, name):
        self.clip_algorithm = name

    def clear_clip_window(self):
        self.clip_start = None
        self.clip_rect = None

    def _inside_canvas(self, pos):
        return self.canvas_rect.collidepoint(pos)

    def _clamp(self, pos):
        """Limita uma posicao aos limites da area de desenho (janela)."""
        x = max(self.canvas_rect.left, min(self.canvas_rect.right - 1, pos[0]))
        y = max(self.canvas_rect.top, min(self.canvas_rect.bottom - 1, pos[1]))
        return (x, y)

    def get_mode_description(self):
        return MODE_DESCRIPTIONS.get(self.mode, "")

    def finish_polygon(self):
        if len(self.pending_points) >= 3:
            self.shapes.append(Polygon(self.pending_points))
        self.pending_points = []

    # ------------------------------------------------------------------
    # Selecao
    # ------------------------------------------------------------------
    def selected_shapes(self):
        return [s for s in self.shapes if s.selected]

    def _select_only(self, shape):
        for s in self.shapes:
            s.selected = s is shape
        self.gizmo_points = None

    def clear_selection(self):
        for s in self.shapes:
            s.selected = False
        self.gizmo_points = None

    def delete_selected(self):
        self.shapes = [s for s in self.shapes if not s.selected]
        self.gizmo_points = None

    def clear_all(self):
        self.shapes = []
        self.pending_points = []
        self.gizmo_points = None
        self.select_start = None
        self.select_rect = None
        self.drag_mode = None
        self.drag_snapshot = None
        self.drag_gizmo_snapshot = None
        self.status_text = ""

    def hit_test_shape(self, pos):
        for shape in reversed(self.shapes):
            if shape.hit(pos):
                return shape
        return None

    def selection_bbox(self, pad=GIZMO_PAD):
        """Usa shape.bbox() (nao os pontos crus) para que formas como o
        Circulo -- cujos pontos sao [centro, ponto_da_borda] -- tenham a
        caixa e o pivo calculados sobre a extensao real do objeto."""
        selected = self.selected_shapes()
        if not selected:
            return None
        x0s, y0s, x1s, y1s = [], [], [], []
        for s in selected:
            bx0, by0, bx1, by1 = s.bbox()
            x0s.append(bx0)
            y0s.append(by0)
            x1s.append(bx1)
            y1s.append(by1)
        return (min(x0s) - pad, min(y0s) - pad, max(x1s) + pad, max(y1s) + pad)

    def _selection_pivot(self):
        bbox = self.selection_bbox(pad=0)
        if not bbox:
            return None
        x0, y0, x1, y1 = bbox
        return (x0 + x1) / 2, (y0 + y1) / 2

    def get_selection_info(self):
        """Linhas de texto descrevendo o(s) objeto(s) selecionado(s)."""
        selected = self.selected_shapes()
        if not selected:
            return []
        if len(selected) > 1:
            return [f"{len(selected)} objetos selecionados"]

        s = selected[0]
        if s.kind == "point":
            x, y = s.points[0]
            return ["Ponto selecionado", f"posicao = ({x:.0f}, {y:.0f})"]
        if s.kind == "line":
            (x0, y0), (x1, y1) = s.points
            return ["Reta selecionada", f"({x0:.0f}, {y0:.0f}) -> ({x1:.0f}, {y1:.0f})"]
        if s.kind == "polygon":
            return ["Poligono selecionado", f"{len(s.points)} vertices"]
        if s.kind == "circle":
            cx, cy = s.center()
            return ["Circulo selecionado", f"centro = ({cx:.0f}, {cy:.0f})  raio = {s.radius:.1f}"]
        return []

    def _rebuild_gizmo_points(self):
        bbox = self.selection_bbox()
        if not bbox:
            self.gizmo_points = None
            return
        x0, y0, x1, y1 = bbox
        cx = (x0 + x1) / 2
        self.gizmo_points = {
            "tl": [x0, y0],
            "tr": [x1, y0],
            "br": [x1, y1],
            "bl": [x0, y1],
            "rotate": [cx, y0 - ROTATE_OFFSET],
        }

    def gizmo_handles(self):
        """Retorna {'tl':(x,y), 'tr':.., 'br':.., 'bl':.., 'rotate':(x,y)}."""
        if not self.selected_shapes():
            self.gizmo_points = None
            return None
        if self.gizmo_points is None:
            self._rebuild_gizmo_points()
        return self.gizmo_points

    def hit_test_handle(self, pos):
        handles = self.gizmo_handles()
        if not handles:
            return None
        for name in GIZMO_KEYS:
            hp = handles[name]
            r = HANDLE_SIZE if name != "rotate" else HANDLE_SIZE + 2
            if math.hypot(pos[0] - hp[0], pos[1] - hp[1]) <= r:
                return name
        return None

    # ------------------------------------------------------------------
    # Eventos de mouse
    # ------------------------------------------------------------------
    def handle_mouse_down(self, pos, button):
        # limpa qualquer estado de arraste/selecao residual antes de comecar algo novo
        self.select_start = None
        self.select_rect = None
        self.clip_start = None

        if not self._inside_canvas(pos):
            return
        x, y = pos

        if self.mode == MODE_CLIP and button == 1:
            self.clip_start = (x, y)
            self.clip_rect = pygame.Rect(x, y, 0, 0)
            return

        if self.mode == MODE_POINT and button == 1:
            self.shapes.append(PointShape([[x, y]]))
            return

        if self.mode == MODE_LINE and button == 1:
            self.pending_points.append([x, y])
            if len(self.pending_points) == 2:
                self.shapes.append(LineShape(self.pending_points))
                self.pending_points = []
            return

        if self.mode == MODE_POLYGON and button == 1:
            self.pending_points.append([x, y])
            return
        if self.mode == MODE_POLYGON and button == 3:
            self.finish_polygon()
            return

        if self.mode == MODE_CIRCLE and button == 1:
            self.pending_points.append([x, y])
            if len(self.pending_points) == 2:
                center, edge = self.pending_points
                radius = math.hypot(edge[0] - center[0], edge[1] - center[1])
                self.shapes.append(Circle(center, radius))
                self.pending_points = []
            return

        if self.mode == MODE_SELECT and button == 1:
            handle = self.hit_test_handle(pos)
            if handle:
                self._start_handle_drag(handle, pos)
                return

            shape = self.hit_test_shape(pos)
            if shape:
                if not shape.selected:
                    self._select_only(shape)
                self._start_move_drag(pos)
                return

            self.clear_selection()
            self.select_start = pos
            self.select_rect = pygame.Rect(x, y, 0, 0)

    def _snapshot_selected(self):
        snap = {}
        for s in self.selected_shapes():
            entry = {"points": [list(p) for p in s.points]}
            if s.kind == "circle":
                entry["radius"] = s.radius
            snap[id(s)] = entry
        return snap

    def _start_move_drag(self, pos):
        self.drag_mode = "move"
        self.drag_start_pos = pos
        self.drag_snapshot = self._snapshot_selected()
        self.drag_gizmo_snapshot = {k: list(v) for k, v in self.gizmo_handles().items()}

    def _start_handle_drag(self, handle, pos):
        handles = self.gizmo_handles()
        x0, y0 = handles["tl"]
        x1, y1 = handles["br"]
        pivot = ((x0 + x1) / 2, (y0 + y1) / 2)
        self.drag_mode = handle
        self.drag_pivot = pivot
        self.drag_start_pos = pos
        self.drag_snapshot = self._snapshot_selected()
        self.drag_gizmo_snapshot = {k: list(v) for k, v in handles.items()}

    def handle_mouse_motion(self, pos):
        pos = self._clamp(pos)
        self.mouse_pos = pos

        if self.drag_mode == "move":
            dx = pos[0] - self.drag_start_pos[0]
            dy = pos[1] - self.drag_start_pos[1]
            matrix = mat_translate(dx, dy)
            self._apply_from_snapshot(matrix)
            self.status_text = f"Translacao: dx={dx:.0f} dy={dy:.0f}"
            return

        if self.drag_mode == "rotate":
            cx, cy = self.drag_pivot
            start_angle = math.degrees(math.atan2(
                self.drag_start_pos[1] - cy, self.drag_start_pos[0] - cx
            ))
            cur_angle = math.degrees(math.atan2(pos[1] - cy, pos[0] - cx))
            delta = cur_angle - start_angle
            matrix = mat_rotate(delta, cx, cy)
            self._apply_from_snapshot(matrix)
            self.status_text = f"Rotacao: {delta:.1f} graus"
            return

        if self.drag_mode in CORNER_NAMES:
            cx, cy = self.drag_pivot
            sx0 = self.drag_start_pos[0] - cx
            sy0 = self.drag_start_pos[1] - cy
            sx1 = pos[0] - cx
            sy1 = pos[1] - cy
            sx = sx1 / sx0 if abs(sx0) > 1e-6 else 1.0
            sy = sy1 / sy0 if abs(sy0) > 1e-6 else 1.0
            matrix = mat_scale(sx, sy, cx, cy)
            self._apply_from_snapshot(matrix)
            self.status_text = f"Escala: sx={sx:.2f} sy={sy:.2f}"
            return

        if self.mode == MODE_SELECT and self.select_start:
            x0, y0 = self.select_start
            x1, y1 = pos
            self.select_rect = pygame.Rect(
                min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)
            )
            return

        if self.mode == MODE_CLIP and self.clip_start:
            x0, y0 = self.clip_start
            x1, y1 = pos
            self.clip_rect = pygame.Rect(
                min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)
            )

    def _apply_from_snapshot(self, matrix):
        # so uma escala (arrasto de canto) muda o tamanho de um circulo;
        # mover/girar sao isometrias, o raio fica igual.
        scale_factor = None
        if self.drag_mode in CORNER_NAMES:
            scale_factor = math.sqrt(abs(matrix[0][0] * matrix[1][1]))

        for shape in self.selected_shapes():
            entry = self.drag_snapshot.get(id(shape))
            if entry is None:
                continue
            shape.points = apply_matrix(entry["points"], matrix)
            if shape.kind == "circle" and scale_factor is not None:
                shape.radius = entry["radius"] * scale_factor

        if self.drag_gizmo_snapshot is not None:
            keys = list(self.drag_gizmo_snapshot.keys())
            pts = [self.drag_gizmo_snapshot[k] for k in keys]
            new_pts = apply_matrix(pts, matrix)
            self.gizmo_points = {k: p for k, p in zip(keys, new_pts)}

    def handle_mouse_up(self, pos, button):
        if self.drag_mode is not None:
            self.drag_mode = None
            self.drag_pivot = None
            self.drag_start_pos = None
            self.drag_snapshot = None
            self.drag_gizmo_snapshot = None
            self.status_text = ""
            return

        if self.mode == MODE_SELECT and button == 1 and self.select_rect:
            if self.select_rect.width > DRAG_THRESHOLD or self.select_rect.height > DRAG_THRESHOLD:
                rx0, ry0 = self.select_rect.topleft
                rx1, ry1 = self.select_rect.bottomright
                for shape in self.shapes:
                    shape.selected = shape.intersects_rect(rx0, ry0, rx1, ry1)
                self.gizmo_points = None
            self.select_start = None
            self.select_rect = None

        if self.mode == MODE_CLIP and button == 1 and self.clip_start:
            if self.clip_rect and (
                self.clip_rect.width <= DRAG_THRESHOLD and self.clip_rect.height <= DRAG_THRESHOLD
            ):
                self.clip_rect = None
            self.clip_start = None

    # ------------------------------------------------------------------
    # Transformacoes discretas (sem gesto de arrastar natural)
    # ------------------------------------------------------------------
    def apply_transform_to_selected(self, matrix_fn):
        """matrix_fn(cx, cy) -> matriz 3x3; pivo = centro da caixa da selecao."""
        selected = self.selected_shapes()
        if not selected:
            return
        cx, cy = self._selection_pivot()
        matrix = matrix_fn(cx, cy)
        scale_factor = math.sqrt(abs(matrix[0][0] * matrix[1][1]))
        for shape in selected:
            shape.points = apply_matrix(shape.points, matrix)
            if shape.kind == "circle":
                shape.radius *= scale_factor
        if self.gizmo_points is not None:
            keys = list(self.gizmo_points.keys())
            pts = [self.gizmo_points[k] for k in keys]
            new_pts = apply_matrix(pts, matrix)
            self.gizmo_points = {k: p for k, p in zip(keys, new_pts)}

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def _plot(self, surface, points, color):
        canvas = self.canvas_rect
        for x, y in points:
            if canvas.collidepoint(x, y):
                surface.set_at((int(x), int(y)), color)

    def _draw_line(self, surface, a, b, color):
        algo = LINE_ALGORITHMS[self.line_algorithm]
        self._plot(surface, algo(a[0], a[1], b[0], b[1]), color)

    def _draw_segment(self, surface, a, b, color):
        """Desenha uma aresta/reta -- se houver uma janela de recorte
        ativa, primeiro recorta o segmento contra ela (Cohen-Sutherland
        ou Liang-Barsky, ao vivo, sem alterar os pontos originais da
        forma) e so desenha a parte visivel. Como o recorte e so um
        efeito de renderizacao, mover a forma ou limpar a janela nunca
        perde geometria -- o objeto sempre guarda seu tamanho real."""
        if self.clip_rect:
            clip_fn = CLIP_ALGORITHMS[self.clip_algorithm]
            xmin, ymin = self.clip_rect.left, self.clip_rect.top
            xmax, ymax = self.clip_rect.right, self.clip_rect.bottom
            result = clip_fn(a[0], a[1], b[0], b[1], xmin, ymin, xmax, ymax)
            if result is None:
                return
            a = (result[0], result[1])
            b = (result[2], result[3])
        self._draw_line(surface, a, b, color)

    def _draw_grid(self, surface, spacing=24, color=(34, 34, 41)):
        r = self.canvas_rect
        for gx in range(r.left, r.right, spacing):
            for gy in range(r.top, r.bottom, spacing):
                surface.set_at((gx, gy), color)

    def draw(self, surface, font=None):
        self._draw_grid(surface)

        for shape in self.shapes:
            color = (255, 90, 90) if shape.selected else shape.color
            if shape.kind == "point":
                if self.clip_rect and not self.clip_rect.collidepoint(shape.points[0]):
                    continue
                pygame.draw.circle(surface, color, shape.points[0], 4)
            elif shape.kind == "line":
                self._draw_segment(surface, shape.points[0], shape.points[1], color)
            elif shape.kind == "polygon":
                pts = shape.points
                n = len(pts)
                for i in range(n):
                    self._draw_segment(surface, pts[i], pts[(i + 1) % n], color)
                for p in pts:
                    if self.clip_rect and not self.clip_rect.collidepoint(p):
                        continue
                    pygame.draw.circle(surface, color, p, 3)
            elif shape.kind == "circle":
                self._plot(surface, bresenham_circle(*shape.center(), shape.radius), color)
                pygame.draw.circle(surface, color, [round(c) for c in shape.center()], 2)

        if self.pending_points:
            for p in self.pending_points:
                pygame.draw.circle(surface, (255, 255, 255), p, 3)
            if self.mode == MODE_POLYGON and len(self.pending_points) >= 2:
                pygame.draw.lines(surface, (200, 200, 200), False, self.pending_points, 1)
            elif self.mode == MODE_CIRCLE and len(self.pending_points) == 1:
                pass

        if self.select_rect and (self.select_rect.width > 1 or self.select_rect.height > 1):
            pygame.draw.rect(surface, (180, 180, 190), self.select_rect, 1)

        if self.clip_rect and (self.clip_rect.width > 1 or self.clip_rect.height > 1):
            self._draw_dashed_rect(surface, self.clip_rect, (255, 160, 40))

        self._draw_gizmo(surface)

        if font:
            self._draw_top_left_box(surface, font)
            self._draw_position_box(surface, font)

    @staticmethod
    def _wrap_text(font, text, max_width):
        """Quebra o texto em varias linhas para caber em max_width pixels."""
        words = text.split(" ")
        lines = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if font.size(candidate)[0] <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines

    def _draw_text_box(self, surface, lines_colors, anchor_pos, align="left", max_width=None):
        """lines_colors: lista de (texto, cor). anchor_pos: canto onde a
        caixa deve ficar. align='left' ancora pelo topo-esquerda,
        'right' ancora pelo topo-direita (a caixa cresce para a esquerda).
        max_width, se informado, quebra linhas longas em varias linhas
        para nao estourar a largura da area de desenho."""
        if not lines_colors:
            return
        pad = 6
        if max_width is not None:
            wrapped = []
            for f, text, color in lines_colors:
                for line in self._wrap_text(f, text, max_width - pad * 2):
                    wrapped.append((f, line, color))
            lines_colors = wrapped

        rendered = [(f.render(text, True, color)) for f, text, color in lines_colors]
        w = max(r.get_width() for r in rendered) + pad * 2
        h = sum(r.get_height() for r in rendered) + pad * 2

        if align == "left":
            box = pygame.Rect(anchor_pos[0], anchor_pos[1], w, h)
        else:
            box = pygame.Rect(anchor_pos[0] - w, anchor_pos[1], w, h)

        bg = pygame.Surface((w, h), pygame.SRCALPHA)
        bg.fill((15, 15, 20, 200))
        surface.blit(bg, box.topleft)
        pygame.draw.rect(surface, (80, 80, 95), box, 1)

        y = box.y + pad
        for r in rendered:
            if align == "left":
                surface.blit(r, (box.x + pad, y))
            else:
                surface.blit(r, (box.right - pad - r.get_width(), y))
            y += r.get_height()

    def _draw_top_left_box(self, surface, font):
        entries = [(font, self.get_mode_description(), (170, 190, 220))]
        if self.status_text:
            entries.append((font, self.status_text, (255, 220, 90)))
        else:
            for line in self.get_selection_info():
                entries.append((font, line, (200, 220, 255)))
        max_width = min(360, self.canvas_rect.width - 40)
        self._draw_text_box(
            surface, entries, (self.canvas_rect.x + 10, self.canvas_rect.y + 10), "left", max_width
        )

    def _draw_position_box(self, surface, font):
        if self.mouse_pos is None:
            return
        x, y = self.mouse_pos
        text = f"Pos: ({int(x - self.canvas_rect.x)}, {int(y - self.canvas_rect.y)})"
        entries = [(font, text, (200, 220, 255))]
        self._draw_text_box(surface, entries, (self.canvas_rect.right - 10, self.canvas_rect.y + 10), "right")

    def _draw_dashed_line(self, surface, a, b, color, dash=6, gap=5):
        ax, ay = a
        bx, by = b
        dist = math.hypot(bx - ax, by - ay)
        if dist == 0:
            return
        dx, dy = (bx - ax) / dist, (by - ay) / dist
        step = dash + gap
        i = 0
        while True:
            start = i * step
            if start >= dist:
                break
            end = min(start + dash, dist)
            pygame.draw.line(
                surface, color,
                (ax + dx * start, ay + dy * start),
                (ax + dx * end, ay + dy * end), 1,
            )
            i += 1

    def _draw_dashed_rect(self, surface, rect, color):
        x0, y0, x1, y1 = rect.left, rect.top, rect.right, rect.bottom
        self._draw_dashed_line(surface, (x0, y0), (x1, y0), color)
        self._draw_dashed_line(surface, (x1, y0), (x1, y1), color)
        self._draw_dashed_line(surface, (x1, y1), (x0, y1), color)
        self._draw_dashed_line(surface, (x0, y1), (x0, y0), color)

    def _draw_gizmo(self, surface):
        handles = self.gizmo_handles()
        if not handles:
            return

        quad = [tuple(handles[k]) for k in CORNER_NAMES]
        pygame.draw.polygon(surface, (90, 160, 255), quad, 1)

        top_mid = (
            (handles["tl"][0] + handles["tr"][0]) / 2,
            (handles["tl"][1] + handles["tr"][1]) / 2,
        )
        rp = handles["rotate"]
        pygame.draw.line(surface, (90, 160, 255), top_mid, rp, 1)
        pygame.draw.circle(surface, (255, 210, 60), rp, HANDLE_SIZE // 2 + 2)
        pygame.draw.circle(surface, (30, 30, 35), rp, HANDLE_SIZE // 2 + 2, 1)

        for name in CORNER_NAMES:
            hp = handles[name]
            hr = pygame.Rect(0, 0, HANDLE_SIZE, HANDLE_SIZE)
            hr.center = hp
            pygame.draw.rect(surface, (90, 160, 255), hr)
            pygame.draw.rect(surface, (20, 20, 25), hr, 1)
