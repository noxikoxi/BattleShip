import pygame
import Settings as S


class TextInput:
    """Single-line rounded text input widget rendered in Pygame."""

    def __init__(
        self,
        rect,
        font: pygame.font.Font,
        placeholder: str = "",
        text: str = "",
        max_length: int = 24,
    ):
        self.rect = pygame.Rect(rect)
        self.font = font
        self.placeholder = placeholder
        self.text = text
        self.max_length = max_length
        self.active = False

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Process a Pygame event. Returns 'submit', 'tab', or None."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.active = self.rect.collidepoint(event.pos)
            return None

        if not self.active or event.type != pygame.KEYDOWN:
            return None

        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            return "submit"
        if event.key == pygame.K_TAB:
            return "tab"
        if event.key == pygame.K_BACKSPACE:
            self.text = self.text[:-1]
            return None

        if event.mod & (pygame.KMOD_CTRL | pygame.KMOD_META):
            if event.key == pygame.K_v:
                self._paste_from_clipboard()
            return None

        if event.unicode and event.unicode.isprintable() and len(self.text) < self.max_length:
            self.text += event.unicode
        return None

    def _paste_from_clipboard(self):
        try:
            if not pygame.scrap.get_init():
                pygame.scrap.init()
            raw = pygame.scrap.get(pygame.SCRAP_TEXT)
            if not raw:
                return
            pasted = raw.decode("utf-8", errors="ignore").replace("\x00", "").strip()
            for ch in pasted:
                if len(self.text) >= self.max_length:
                    break
                if ch.isprintable():
                    self.text += ch
        except (pygame.error, AttributeError):
            pass

    def draw(self, surface: pygame.Surface):
        border_color = S.ACCENT_PRIMARY if self.active else S.PANEL_BORDER
        border_width = 2 if self.active else 1

        pygame.draw.rect(surface, S.BOARD_BG, self.rect, border_radius=8)
        pygame.draw.rect(surface, border_color, self.rect, width=border_width, border_radius=8)

        padding_x = 14
        clip_rect = pygame.Rect(
            self.rect.x + padding_x,
            self.rect.y,
            self.rect.width - 2 * padding_x,
            self.rect.height,
        )

        if self.text:
            text_surf = self.font.render(self.text, True, S.TEXT_COLOR)
        else:
            text_surf = self.font.render(self.placeholder, True, S.TEXT_MUTED)

        text_y = self.rect.centery - text_surf.get_height() // 2
        text_x = clip_rect.x
        if self.text and text_surf.get_width() > clip_rect.width - 4:
            text_x = clip_rect.right - text_surf.get_width() - 4

        prev_clip = surface.get_clip()
        surface.set_clip(clip_rect)
        surface.blit(text_surf, (text_x, text_y))

        if self.active and (pygame.time.get_ticks() // 500) % 2 == 0:
            caret_x = text_x + (text_surf.get_width() if self.text else 0) + 2
            pygame.draw.line(
                surface,
                S.ACCENT_PRIMARY,
                (caret_x, self.rect.y + 10),
                (caret_x, self.rect.bottom - 10),
                2,
            )

        surface.set_clip(prev_clip)
