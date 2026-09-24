"""TP1 de Computacao Grafica - Transformacoes Geometricas 2D.

Interface controlada por mouse: cliques na area de desenho criam
pontos/retas/poligonos; no modo "Selecionar", clique escolhe um objeto
(ou arraste para selecionar por regiao retangular) e a manipulacao das
transformacoes e feita diretamente sobre o objeto -- arrastar de dentro
move (translacao), a alca amarela gira (rotacao) e as alcas dos cantos
escalam, sempre com o fator vindo do proprio gesto do mouse. Reflexao
X/Y/XY fica em botoes, ja que nao tem um "fator" continuo associado.
"""
import pygame

from src.scene import (
    Scene, MODE_POINT, MODE_LINE, MODE_POLYGON, MODE_CIRCLE, MODE_SELECT, MODE_CLIP,
)
from src.ui import Button
from src.transform import mat_reflect

WIDTH, HEIGHT = 1150, 780
PANEL_WIDTH = 230
CANVAS_RECT = pygame.Rect(0, 0, WIDTH - PANEL_WIDTH, HEIGHT)
BG_COLOR = (25, 25, 30)
PANEL_COLOR = (35, 35, 42)


def build_panel(scene):
    px = CANVAS_RECT.right + 15
    buttons = []

    mode_buttons = [
        ("Ponto", MODE_POINT),
        ("Reta", MODE_LINE),
        ("Poligono", MODE_POLYGON),
        ("Circulo", MODE_CIRCLE),
        ("Selecionar / Mover", MODE_SELECT),
        ("Recorte (janela)", MODE_CLIP),
    ]
    y = 15
    for label, mode in mode_buttons:
        btn = Button((px, y, PANEL_WIDTH - 30, 28), label, lambda m=mode: scene.set_mode(m))
        buttons.append(btn)
        y += 34

    y += 6
    finish_btn = Button((px, y, PANEL_WIDTH - 30, 28), "Fechar poligono", scene.finish_polygon)
    buttons.append(finish_btn)
    y += 40

    half = (PANEL_WIDTH - 30 - 6) // 2
    algo_buttons = [
        ("DDA", "dda"),
        ("Bresenham", "bresenham"),
    ]
    algo_btn_objs = []
    for i, (label, algo) in enumerate(algo_buttons):
        bx = px + i * (half + 6)
        btn = Button((bx, y, half, 26), label, lambda a=algo: scene.set_line_algorithm(a))
        buttons.append(btn)
        algo_btn_objs.append(btn)
    y += 40

    clip_algo_buttons = [
        ("Cohen-Sutherland", "cohen_sutherland"),
        ("Liang-Barsky", "liang_barsky"),
    ]
    clip_algo_btn_objs = []
    for label, algo in clip_algo_buttons:
        btn = Button((px, y, PANEL_WIDTH - 30, 26), label, lambda a=algo: scene.set_clip_algorithm(a))
        buttons.append(btn)
        clip_algo_btn_objs.append(btn)
        y += 32

    y += 8
    clear_clip_btn = Button(
        (px, y, PANEL_WIDTH - 30, 26), "Limpar janela de recorte", scene.clear_clip_window
    )
    buttons.append(clear_clip_btn)
    y += 46

    reflect_x_btn = Button(
        (px, y, PANEL_WIDTH - 30, 26), "Refletir X",
        lambda: scene.apply_transform_to_selected(lambda cx, cy: mat_reflect("x", cx, cy)),
    )
    buttons.append(reflect_x_btn)
    y += 32

    reflect_y_btn = Button(
        (px, y, PANEL_WIDTH - 30, 26), "Refletir Y",
        lambda: scene.apply_transform_to_selected(lambda cx, cy: mat_reflect("y", cx, cy)),
    )
    buttons.append(reflect_y_btn)
    y += 32

    reflect_xy_btn = Button(
        (px, y, PANEL_WIDTH - 30, 26), "Refletir XY",
        lambda: scene.apply_transform_to_selected(lambda cx, cy: mat_reflect("xy", cx, cy)),
    )
    buttons.append(reflect_xy_btn)
    y += 46

    clear_btn = Button((px, y, PANEL_WIDTH - 30, 26), "Limpar selecao", scene.clear_selection)
    buttons.append(clear_btn)
    y += 32

    delete_btn = Button((px, y, PANEL_WIDTH - 30, 26), "Excluir selecionados", scene.delete_selected)
    buttons.append(delete_btn)
    y += 32

    clear_all_btn = Button((px, y, PANEL_WIDTH - 30, 26), "Limpar tudo", scene.clear_all)
    buttons.append(clear_all_btn)

    return (
        buttons,
        mode_buttons,
        list(zip(algo_btn_objs, [a for _, a in algo_buttons])),
        list(zip(clip_algo_btn_objs, [a for _, a in clip_algo_buttons])),
    )


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("CG TP1 - Transformacoes Geometricas 2D")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 14)

    scene = Scene(CANVAS_RECT)
    buttons, mode_buttons, algo_buttons, clip_algo_buttons = build_panel(scene)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            consumed = False
            for btn in buttons:
                if btn.handle_event(event):
                    consumed = True
                    break

            if not consumed:
                if event.type == pygame.MOUSEBUTTONDOWN:
                    scene.handle_mouse_down(event.pos, event.button)
                elif event.type == pygame.MOUSEBUTTONUP:
                    scene.handle_mouse_up(event.pos, event.button)
                elif event.type == pygame.MOUSEMOTION:
                    scene.handle_mouse_motion(event.pos)

        for btn, (label, mode) in zip(buttons[: len(mode_buttons)], mode_buttons):
            btn.active = scene.mode == mode
        for btn, algo in algo_buttons:
            btn.active = scene.line_algorithm == algo
        for btn, algo in clip_algo_buttons:
            btn.active = scene.clip_algorithm == algo

        screen.fill(BG_COLOR)
        pygame.draw.rect(screen, (18, 18, 22), CANVAS_RECT)
        scene.draw(screen, font)

        pygame.draw.rect(screen, PANEL_COLOR, (CANVAS_RECT.right, 0, PANEL_WIDTH, HEIGHT))
        for btn in buttons:
            btn.draw(screen, font)

        hint = f"Algoritmo de reta ativo: {scene.line_algorithm.upper()}"
        hint_surf = font.render(hint, True, (150, 150, 150))
        screen.blit(hint_surf, (10, HEIGHT - 20))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
