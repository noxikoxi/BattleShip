import random
import pygame
import Settings as S
from Classes.Ship import Ship


class Player:
    def __init__(self):
        self.ships_group = pygame.sprite.Group()
        self.ships: list[Ship] = []
        self.name = "Player"
        self.ships_destroyed = 0

    @property
    def ships_remaining(self) -> int:
        return sum(1 for ship in self.ships if not ship.is_sunk)

    def clear_fleet(self, board):
        self.ships_group.empty()
        self.ships.clear()
        self.ships_destroyed = 0
        for row in board:
            for block in row:
                block.reset()

    def random_ship_placement(self, board):
        """Randomly place the full fleet on board without touching (including diagonals)."""
        for _restart in range(50):
            self.clear_fleet(board)
            if self._try_place_all(board):
                return
        raise RuntimeError("Failed to generate a valid ship placement.")

    def _try_place_all(self, board) -> bool:
        for ship_size in sorted(S.START_SHIPS.keys(), reverse=True):
            for _ in range(S.START_SHIPS[ship_size]):
                if not self._place_single_ship(board, ship_size):
                    return False
        return True

    def _place_single_ship(self, board, ship_size: int) -> bool:
        for _attempt in range(300):
            row = random.randint(0, S.MAP_SIZE - 1)
            col = random.randint(0, S.MAP_SIZE - 1)
            dirs = [0, 1]
            random.shuffle(dirs)

            for direction in dirs:
                if self._can_place(board, row, col, direction, ship_size):
                    ship = Ship(ship_size, (row, col), direction, self.ships_group)
                    self.ships.append(ship)
                    for r, c in ship.cells():
                        board[r][c].ship = ship
                    return True
        return False

    @staticmethod
    def _can_place(board, start_row: int, start_col: int, direction: int, size: int) -> bool:
        end_row = start_row + (size - 1 if direction == 1 else 0)
        end_col = start_col + (size - 1 if direction == 0 else 0)
        if end_row >= S.MAP_SIZE or end_col >= S.MAP_SIZE:
            return False

        for r in range(max(0, start_row - 1), min(S.MAP_SIZE, end_row + 2)):
            for c in range(max(0, start_col - 1), min(S.MAP_SIZE, end_col + 2)):
                if board[r][c].ship is not None:
                    return False
        return True
