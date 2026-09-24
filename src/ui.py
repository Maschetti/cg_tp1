"""Widgets simples de interface, controlados apenas pelo mouse."""
import pygame

FONT_NAME = None


class Button:
    def __init__(self, rect, label, on_click, active=False):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.on_click = on_click
        self.active = active

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.on_click()
                return True
        return False

    def draw(self, surface, font):
        bg = (90, 140, 220) if self.active else (60, 60, 70)
        pygame.draw.rect(surface, bg, self.rect, border_radius=4)
        pygame.draw.rect(surface, (20, 20, 25), self.rect, 1, border_radius=4)
        text = font.render(self.label, True, (240, 240, 240))
        tr = text.get_rect(center=self.rect.center)
        surface.blit(text, tr)

