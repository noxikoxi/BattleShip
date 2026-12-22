import pygame
import Settings as S


class Block:
    """Represents a single cell on either the player's or opponent's board."""

    _hit_tint: pygame.Surface | None = None
    _sunk_tint: pygame.Surface | None = None

    def __init__(self, position: tuple[int, int]):
        self.rect = pygame.Rect(position[0], position[1], S.BLOCK_SIZE, S.BLOCK_SIZE)
        # Semantic state: 'water' | 'miss' | 'auto_clear' | 'hit' | 'sunk'
        self.state = "water"
        self.ship = None

        # Transient UI highlights
        self.selected = False
        self.hovered = False
        self.is_last_enemy_move = False

    @property
    def can_shoot(self) -> bool:
        return self.state == "water"

    def reset(self):
        self.state = "water"
        self.ship = None
        self.selected = False
        self.hovered = False
        self.is_last_enemy_move = False

    def draw(self, surface: pygame.Surface):
        """Draw the base cell tile (rendered underneath ships on the player's board)."""
        if self.state == "water":
            if self.selected:
                fill = S.WATER_SELECTED_FILL
            elif self.hovered:
                fill = S.WATER_HOVER_COLOR
            else:
                fill = S.WATER_COLOR
        elif self.state == "miss":
            fill = S.MISS_COLOR
        elif self.state == "auto_clear":
            fill = S.AUTO_CLEAR_COLOR
        elif self.state == "hit":
            fill = S.HIT_BG_COLOR
        elif self.state == "sunk":
            fill = S.SUNK_COLOR
        else:
            fill = S.WATER_COLOR

        pygame.draw.rect(surface, fill, self.rect, border_radius=4)

        if self.state == "water":
            if self.selected:
                pygame.draw.rect(surface, S.SELECTED_BLOCK_COLOR, self.rect, width=3, border_radius=4)
            elif self.hovered:
                pygame.draw.rect(surface, S.WATER_HOVER_BORDER, self.rect, width=2, border_radius=4)

    def draw_overlay(self, surface: pygame.Surface):
        """Draw shot markers on top of cells and ships."""
        cx, cy = self.rect.center

        if self.state == "miss":
            radius = max(5, S.BLOCK_SIZE // 6)
            pygame.draw.circle(surface, S.MISS_DOT_COLOR, (cx, cy), radius)
            pygame.draw.circle(surface, S.MISS_DOT_OUTLINE, (cx, cy), radius, 1)
        elif self.state == "auto_clear":
            pygame.draw.circle(surface, S.AUTO_CLEAR_DOT_COLOR, (cx, cy), 3)
        elif self.state == "hit":
            if Block._hit_tint is None:
                Block._hit_tint = pygame.Surface((S.BLOCK_SIZE, S.BLOCK_SIZE), pygame.SRCALPHA)
                pygame.draw.rect(Block._hit_tint, (*S.HIT_TINT_COLOR, 115), Block._hit_tint.get_rect(), border_radius=4)
            surface.blit(Block._hit_tint, self.rect.topleft)
            self._draw_cross(surface, S.TEXT_COLOR, S.BLOCK_SIZE // 4)
        elif self.state == "sunk":
            if Block._sunk_tint is None:
                Block._sunk_tint = pygame.Surface((S.BLOCK_SIZE, S.BLOCK_SIZE), pygame.SRCALPHA)
                pygame.draw.rect(Block._sunk_tint, (*S.SUNK_COLOR, 175), Block._sunk_tint.get_rect(), border_radius=4)
            surface.blit(Block._sunk_tint, self.rect.topleft)
            pygame.draw.rect(surface, S.SUNK_BORDER_COLOR, self.rect, width=2, border_radius=4)
            self._draw_cross(surface, S.SUNK_BORDER_COLOR, S.BLOCK_SIZE // 4 + 1)

        if self.is_last_enemy_move:
            pygame.draw.rect(surface, S.LAST_ENEMY_MOVE_COLOR, self.rect, width=3, border_radius=4)

    def _draw_cross(self, surface: pygame.Surface, color, pad: int):
        pygame.draw.line(
            surface,
            color,
            (self.rect.left + pad, self.rect.top + pad),
            (self.rect.right - pad, self.rect.bottom - pad),
            3,
        )
        pygame.draw.line(
            surface,
            color,
            (self.rect.right - pad, self.rect.top + pad),
            (self.rect.left + pad, self.rect.bottom - pad),
            3,
        )
