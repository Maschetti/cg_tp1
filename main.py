"""TP2 de Computacao Grafica - Transformacoes Geometricas 2D + Antialiasing."""
import ctypes
import sys
import pygame

from src.scene import (
    Scene,
    MODE_POINT, MODE_LINE, MODE_POLYGON, MODE_CIRCLE, MODE_SELECT, MODE_CLIP,
    AA_NONE, AA_SUPERSAMPLING, AA_AREA, CANVAS_BG,
)
from src.ui import Button
from src.transform import mat_reflect

# Evita deslocamento de coordenadas de clique em monitores Windows com escala DPI > 100%
if sys.platform == "win32":
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

WIDTH, HEIGHT = 1180, 780
PANEL_WIDTH = 250
CANVAS_RECT = pygame.Rect(0, 0, WIDTH - PANEL_WIDTH, HEIGHT)
BG_COLOR = (25, 25, 30)
PANEL_COLOR = (35, 35, 42)


def build_panel(scene):
    px = CANVAS_RECT.right + 15
    pw = PANEL_WIDTH - 30
    buttons = []

    mode_buttons = [
        ("Ponto", MODE_POINT),
        ("Reta", MODE_LINE),
        ("Poligono", MODE_POLYGON),
        ("Circulo", MODE_CIRCLE),
        ("Selecionar / Mover", MODE_SELECT),
        ("Recorte (janela)", MODE_CLIP),
    ]
    y = 10
    for label, mode in mode_buttons:
        btn = Button((px, y, pw, 24), label, lambda m=mode: scene.set_mode(m))
        buttons.append(btn)
        y += 28

    y += 2
    finish_btn = Button((px, y, pw, 25), "Fechar poligono", scene.finish_polygon)
    buttons.append(finish_btn)
    y += 28

    fill_btn = Button((px, y, pw, 24), "Preencher poligonos", scene.toggle_fill)
    buttons.append(fill_btn)
    y += 32

    # Algoritmos base de reta
    half = (pw - 6) // 2
    algo_buttons = [("DDA", "dda"), ("Bresenham", "bresenham")]
    algo_btn_objs = []
    for i, (label, algo) in enumerate(algo_buttons):
        bx = px + i * (half + 6)
        btn = Button((bx, y, half, 24), label, lambda a=algo: scene.set_line_algorithm(a))
        buttons.append(btn)
        algo_btn_objs.append(btn)
    y += 32

    # --- Controles de Antialiasing ---
    aa_modes = [
        ("Sem Antialiasing", AA_NONE),
        ("AA: Supersampling", AA_SUPERSAMPLING),
        ("AA: Amostragem Area", AA_AREA),
    ]
    aa_btn_objs = []
    for label, aa_m in aa_modes:
        btn = Button((px, y, pw, 24), label, lambda m=aa_m: scene.set_aa_mode(m))
        buttons.append(btn)
        aa_btn_objs.append(btn)
        y += 27

    # Ajuste de parametros de AA (- / +)
    btn_w = 34
    label_w = pw - 2 * btn_w - 8

    ssaa_minus = Button((px, y, btn_w, 24), "-", lambda: scene.adjust_ssaa_factor(-1))
    ssaa_info = Button((px + btn_w + 4, y, label_w, 24), "", lambda: None)
    ssaa_plus = Button((px + btn_w + label_w + 8, y, btn_w, 24), "+", lambda: scene.adjust_ssaa_factor(1))
    buttons.extend([ssaa_minus, ssaa_info, ssaa_plus])
    y += 27

    area_minus = Button((px, y, btn_w, 24), "-", lambda: scene.adjust_area_width(-0.25))
    area_info = Button((px + btn_w + 4, y, label_w, 24), "", lambda: None)
    area_plus = Button((px + btn_w + label_w + 8, y, btn_w, 24), "+", lambda: scene.adjust_area_width(0.25))
    buttons.extend([area_minus, area_info, area_plus])
    y += 32

    # Algoritmos de Recorte
    clip_algo_buttons = [
        ("Cohen-Sutherland", "cohen_sutherland"),
        ("Liang-Barsky", "liang_barsky"),
    ]
    clip_algo_btn_objs = []
    for label, algo in clip_algo_buttons:
        btn = Button((px, y, pw, 24), label, lambda a=algo: scene.set_clip_algorithm(a))
        buttons.append(btn)
        clip_algo_btn_objs.append(btn)
        y += 27

    clear_clip_btn = Button((px, y, pw, 24), "Limpar janela recorte", scene.clear_clip_window)
    buttons.append(clear_clip_btn)
    y += 32

    # Reflexoes
    third = (pw - 8) // 3
    ref_buttons = [("Ref X", "x"), ("Ref Y", "y"), ("Ref XY", "xy")]
    for i, (label, axis) in enumerate(ref_buttons):
        bx = px + i * (third + 4)
        btn = Button(
            (bx, y, third, 24), label,
            lambda ax=axis: scene.apply_transform_to_selected(lambda cx, cy: mat_reflect(ax, cx, cy)),
        )
        buttons.append(btn)
    y += 32

    # Limpeza / Exclusao / Exportacao
    clear_btn = Button((px, y, pw, 24), "Limpar selecao", scene.clear_selection)
    buttons.append(clear_btn)
    y += 27

    delete_btn = Button((px, y, pw, 24), "Excluir selecionados", scene.delete_selected)
    buttons.append(delete_btn)
    y += 27

    clear_all_btn = Button((px, y, pw, 24), "Limpar tudo", scene.clear_all)
    buttons.append(clear_all_btn)
    y += 32

    export_btn = Button((px, y, pw, 26), "Exportar PNG", scene.export_png)
    buttons.append(export_btn)

    return (
        buttons,
        mode_buttons,
        list(zip(algo_btn_objs, [a for _, a in algo_buttons])),
        list(zip(aa_btn_objs, [m for _, m in aa_modes])),
        ssaa_info,
        area_info,
        list(zip(clip_algo_btn_objs, [a for _, a in clip_algo_buttons])),
        fill_btn,
    )


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("CG TP1 - Transformacoes 2D e Antialiasing")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 13)

    scene = Scene(CANVAS_RECT)
    (
        buttons,
        mode_buttons,
        algo_buttons,
        aa_buttons,
        ssaa_info,
        area_info,
        clip_algo_buttons,
        fill_btn,
    ) = build_panel(scene)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    scene.finish_polygon()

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

        for btn, (_, mode) in zip(buttons[: len(mode_buttons)], mode_buttons):
            btn.active = scene.mode == mode
        for btn, algo in algo_buttons:
            btn.active = scene.line_algorithm == algo
        for btn, aa_m in aa_buttons:
            btn.active = scene.aa_mode == aa_m
        for btn, algo in clip_algo_buttons:
            btn.active = scene.clip_algorithm == algo
        fill_btn.active = scene.fill_polygons

        ssaa_info.label = f"Grade: {scene.ssaa_factor}x{scene.ssaa_factor}"
        area_info.label = f"Espess.: {scene.area_width:.2f}px"

        screen.fill(BG_COLOR)
        pygame.draw.rect(screen, CANVAS_BG, CANVAS_RECT)
        scene.draw(screen, font)

        pygame.draw.rect(screen, PANEL_COLOR, (CANVAS_RECT.right, 0, PANEL_WIDTH, HEIGHT))
        for btn in buttons:
            btn.draw(screen, font)

        aa_desc = {
            AA_NONE: "OFF",
            AA_SUPERSAMPLING: f"SUPERSAMPLING ({scene.ssaa_factor}x{scene.ssaa_factor})",
            AA_AREA: f"AMOSTRAGEM POR AREA (esp={scene.area_width:.2f}px)",
        }[scene.aa_mode]
        hint = f"Reta: {scene.line_algorithm.upper()} | Antialiasing: {aa_desc}"
        hint_surf = font.render(hint, True, (150, 150, 150))
        screen.blit(hint_surf, (10, HEIGHT - 20))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()