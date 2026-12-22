import os
import pygame
import Settings as S

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ASSET_MAP = {
    1: "PatrolBoat1.png",
    2: "Cruiser1.png",
    3: "BattleShip.png",
    4: "AircraftCarrier1.png",
}


class Ship(pygame.sprite.Sprite):
    _sprite_cache: dict[tuple[int, int], pygame.Surface] = {}

    def __init__(self, size: int, start_block: tuple[int, int], direction: int, *groups):
        """
        :param size: Ship length in blocks (1..4)
        :param start_block: (row, col)
        :param direction: 0 = horizontal, 1 = vertical
        """
        super().__init__(*groups)
        self.size = size
        self.start_block = start_block
        self.direction = direction
        self.shots = 0

        self.image = self._get_surface(size, direction)
        self.rect = self.image.get_rect(
            topleft=(
                start_block[1] * (S.BLOCK_SIZE + S.CELL_GAP) + S.OFFSET_X,
                start_block[0] * (S.BLOCK_SIZE + S.CELL_GAP) + S.OFFSET_Y,
            )
        )

    @classmethod
    def _get_surface(cls, size: int, direction: int) -> pygame.Surface:
        key = (size, direction)
        cached = cls._sprite_cache.get(key)
        if cached is not None:
            return cached

        asset_path = os.path.join(_BASE_DIR, "Assets", _ASSET_MAP.get(size, "PatrolBoat1.png"))
        span = S.BLOCK_SIZE * size + S.CELL_GAP * (size - 1)
        surf = pygame.transform.scale(pygame.image.load(asset_path).convert_alpha(), (span, S.BLOCK_SIZE))
        if direction == 1:
            surf = pygame.transform.rotate(surf, 90)
        cls._sprite_cache[key] = surf
        return surf

    @property
    def is_sunk(self) -> bool:
        return self.shots >= self.size

    def cells(self) -> list[tuple[int, int]]:
        row, col = self.start_block
        if self.direction == 0:
            return [(row, col + i) for i in range(self.size)]
        return [(row + i, col) for i in range(self.size)]

    def __repr__(self):
        return f"Ship(size={self.size}, start_block={self.start_block}, direction={self.direction})"
