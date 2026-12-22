import pygame
import Settings as S


class Button:
    def __init__(
        self,
        position: tuple[int, int],
        text: str,
        font: pygame.font.Font,
        size: tuple[int, int] = (160, 48),
        bg_color=S.ACCENT_PRIMARY,
        hover_color=S.ACCENT_PRIMARY_HOVER,
        text_color=S.TEXT_COLOR,
        border_color=None,
        radius: int = 10,
    ):
        self.rect = pygame.Rect(position[0], position[1], size[0], size[1])
        self.text = text
        self.font = font
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.text_color = text_color
        self.border_color = border_color
        self.radius = radius

        self.enabled = True
        self.hovered = False

    def update_hover(self, mouse_pos: tuple[int, int]):
        self.hovered = self.enabled and self.rect.collidepoint(mouse_pos)

    def is_clicked(self, event: pygame.event.Event) -> bool:
        return (
            self.enabled
            and event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )

    def draw(self, surface: pygame.Surface):
        if not self.enabled:
            fill, fg, border = S.BUTTON_DISABLED, S.TEXT_MUTED, S.PANEL_BORDER
        else:
            fill = self.hover_color if self.hovered else self.bg_color
            fg = self.text_color
            border = self.border_color

        pygame.draw.rect(surface, fill, self.rect, border_radius=self.radius)
        if border is not None:
            pygame.draw.rect(surface, border, self.rect, width=2, border_radius=self.radius)

        text_surf = self.font.render(self.text, True, fg)
        surface.blit(text_surf, text_surf.get_rect(center=self.rect.center))
