import queue
import sys
import threading
import pygame

import Settings as S
from Server import Client, Server
from Classes.Block import Block
from Classes.Button import Button
from Classes.Player import Player
from Classes.TextInput import TextInput

STATE_MENU = "MENU"
STATE_WAITING = "WAITING"
STATE_PLAYING = "PLAYING"
STATE_GAME_OVER = "GAME_OVER"

_FONT_STACK = "Avenir Next, SF Pro Display, Segoe UI, Helvetica Neue, Arial"


def _make_font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont(_FONT_STACK, size, bold=bold)


class Game:
    def __init__(self):
        pygame.init()

        self.screen = pygame.display.set_mode((S.WIDTH, S.HEIGHT))
        pygame.display.set_caption("Battleships")
        self.clock = pygame.time.Clock()

        # Typography
        self.font_title = _make_font(44, bold=True)
        self.font_heading = _make_font(26, bold=True)
        self.font_label = _make_font(18, bold=True)
        self.font_body = _make_font(18)
        self.font_small = _make_font(15)
        self.font_coord = _make_font(16, bold=True)

        # State machine
        self.state = STATE_MENU
        self.error_text = ""
        self.status_text = ""

        # Networking & session management
        self.lan = Client()
        self.hosted_server: Server | None = None
        self.host_ip_display = ""
        self.net_queue: queue.Queue = queue.Queue()
        self._session_id = 0

        # Boards & match state
        self.player_board = self._create_board(S.OFFSET_X)
        self.opponent_board = self._create_board(S.OPPONENT_MAP_OFFSET_X)
        self.player = Player()
        self.opponent_name = ""
        self.your_turn = False
        self.selected_block: Block | None = None
        self.selected_pos: tuple[int, int] | None = None
        self.last_enemy_move: str | None = None
        self.last_enemy_block: Block | None = None
        self.game_over_status: str | None = None  # "WON" | "LOST"

        # UI Widgets
        self._dim_overlay = pygame.Surface((S.WIDTH, S.HEIGHT), pygame.SRCALPHA)
        self._dim_overlay.fill((*S.BOARD_BG, 170))
        self._build_menu_ui()
        self._build_waiting_ui()
        self._build_playing_ui()
        self._build_gameover_ui()

    @property
    def is_hosting(self) -> bool:
        return self.hosted_server is not None

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_menu_ui(self):
        card_w, card_h = 500, 450
        self.menu_card = pygame.Rect((S.WIDTH - card_w) // 2, (S.HEIGHT - card_h) // 2, card_w, card_h)
        field_w = 400
        field_x = self.menu_card.centerx - field_w // 2

        self.name_input = TextInput(
            (field_x, self.menu_card.y + 152, field_w, 46),
            self.font_body,
            placeholder="Enter your captain name...",
            max_length=14,
        )
        self.name_input.active = True

        self.ip_input = TextInput(
            (field_x, self.menu_card.y + 242, field_w, 46),
            self.font_body,
            placeholder="127.0.0.1 (blank for local PC)",
            max_length=25,
        )

        btn_w = 190
        btn_y = self.menu_card.y + 340
        self.host_btn = Button(
            (field_x, btn_y),
            "HOST GAME",
            self.font_label,
            size=(btn_w, 50),
            bg_color=S.ACCENT_SUCCESS,
            hover_color=S.ACCENT_SUCCESS_HOVER,
        )
        self.join_btn = Button(
            (field_x + field_w - btn_w, btn_y),
            "JOIN GAME",
            self.font_label,
            size=(btn_w, 50),
            bg_color=S.ACCENT_PRIMARY,
            hover_color=S.ACCENT_PRIMARY_HOVER,
        )

    def _build_waiting_ui(self):
        panel_size = S.BOARD_PIXEL_SIZE + 16
        self.waiting_panel = pygame.Rect(S.OPPONENT_MAP_OFFSET_X - 8, S.OFFSET_Y - 8, panel_size, panel_size)
        cx = self.waiting_panel.centerx

        self.reroll_btn = Button(
            (cx - 115, self.waiting_panel.y + 275),
            "REROLL FLEET",
            self.font_label,
            size=(230, 48),
            bg_color=S.BUTTON_SECONDARY,
            hover_color=S.BUTTON_SECONDARY_HOVER,
            border_color=S.PANEL_BORDER,
        )
        self.cancel_wait_btn = Button(
            (cx - 115, self.waiting_panel.y + 340),
            "CANCEL",
            self.font_label,
            size=(230, 46),
            bg_color=S.PANEL_BG,
            hover_color=S.ACCENT_DANGER_HOVER,
            border_color=S.ACCENT_DANGER,
        )

    def _build_playing_ui(self):
        btn_w, btn_h = 180, 50
        self.shoot_btn = Button(
            (S.WIDTH // 2 - btn_w // 2, S.HEIGHT - 102),
            "SHOOT",
            self.font_heading,
            size=(btn_w, btn_h),
            bg_color=S.ACCENT_DANGER,
            hover_color=S.ACCENT_DANGER_HOVER,
        )
        self.shoot_btn.enabled = False
        self.leave_btn = Button(
            (S.WIDTH - S.OFFSET_X - 110, S.HEIGHT - 95),
            "LEAVE",
            self.font_small,
            size=(110, 38),
            bg_color=S.BUTTON_SECONDARY,
            hover_color=S.ACCENT_DANGER_HOVER,
            border_color=S.PANEL_BORDER,
        )

    def _build_gameover_ui(self):
        modal_w, modal_h = 500, 290
        self.gameover_card = pygame.Rect((S.WIDTH - modal_w) // 2, (S.HEIGHT - modal_h) // 2, modal_w, modal_h)
        btn_w, gap = 185, 24
        start_x = self.gameover_card.centerx - btn_w - gap // 2
        btn_y = self.gameover_card.bottom - 78

        self.play_again_btn = Button(
            (start_x, btn_y),
            "BACK TO MENU",
            self.font_label,
            size=(btn_w, 48),
            bg_color=S.ACCENT_PRIMARY,
            hover_color=S.ACCENT_PRIMARY_HOVER,
        )
        self.quit_btn = Button(
            (start_x + btn_w + gap, btn_y),
            "QUIT",
            self.font_label,
            size=(btn_w, 48),
            bg_color=S.BUTTON_SECONDARY,
            hover_color=S.ACCENT_DANGER_HOVER,
            border_color=S.PANEL_BORDER,
        )

    # ------------------------------------------------------------------
    # Board & Match Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _create_board(offset_x: int) -> list[list[Block]]:
        step = S.BLOCK_SIZE + S.CELL_GAP
        return [
            [Block((col * step + offset_x, row * step + S.OFFSET_Y)) for col in range(S.MAP_SIZE)]
            for row in range(S.MAP_SIZE)
        ]

    def _clear_match_state(self, place_fleet: bool):
        self.selected_block = None
        self.selected_pos = None
        self.your_turn = False
        self.last_enemy_move = None
        self.last_enemy_block = None
        self.opponent_name = ""
        self.game_over_status = None
        self.shoot_btn.enabled = False
        self.shoot_btn.hovered = False
        self.leave_btn.hovered = False

        for row in self.opponent_board:
            for block in row:
                block.reset()

        if place_fleet:
            self.player.random_ship_placement(self.player_board)
        else:
            self.player.clear_fleet(self.player_board)

    def _enter_game_over(self, status: str):
        self.your_turn = False
        self.game_over_status = status
        self.state = STATE_GAME_OVER
        if self.selected_block is not None:
            self.selected_block.selected = False
            self.selected_block = None
            self.selected_pos = None
        self._clear_enemy_hover()
        self.shoot_btn.enabled = False
        self.shoot_btn.hovered = False
        self.leave_btn.hovered = False

    def cleanup_network(self):
        self._session_id += 1
        self.lan.close()
        if self.hosted_server is not None:
            self.hosted_server.stop()
            self.hosted_server = None
        self.host_ip_display = ""

    def return_to_menu(self, error_message: str = ""):
        self.cleanup_network()
        self._clear_match_state(place_fleet=False)
        self.error_text = error_message
        self.state = STATE_MENU
        self.name_input.active = True
        self.ip_input.active = False

    # ------------------------------------------------------------------
    # Connection & Networking Thread
    # ------------------------------------------------------------------
    def _validate_name(self) -> str | None:
        name = self.name_input.text.strip()
        if not name:
            self.error_text = "Please enter your name first."
            self.name_input.active = True
            self.ip_input.active = False
            return None
        return name

    def start_host(self):
        name = self._validate_name()
        if not name:
            return

        self.cleanup_network()
        self._clear_match_state(place_fleet=True)
        self.player.name = name
        self.error_text = ""

        server = Server(S.DEFAULT_PORT)
        try:
            server.start()
        except OSError as exc:
            self.error_text = f"Could not host on port {S.DEFAULT_PORT}: {exc.strerror or exc}"
            return

        self.hosted_server = server
        self.host_ip_display = f"{server.ip}:{server.port}"
        threading.Thread(daemon=True, target=server.run_once).start()

        lan = Client("127.0.0.1", S.DEFAULT_PORT)
        self.lan = lan
        self.status_text = "Waiting for opponent"
        self.state = STATE_WAITING
        threading.Thread(
            daemon=True,
            target=self._network_worker,
            args=(self._session_id, lan, name),
        ).start()

    def start_join(self):
        name = self._validate_name()
        if not name:
            return

        self.cleanup_network()
        self._clear_match_state(place_fleet=True)
        self.player.name = name
        self.error_text = ""

        lan = Client("127.0.0.1", S.DEFAULT_PORT)
        lan.update_ip(self.ip_input.text)
        self.lan = lan
        self.status_text = "Connecting to server"
        self.state = STATE_WAITING
        threading.Thread(
            daemon=True,
            target=self._network_worker,
            args=(self._session_id, lan, name),
        ).start()

    def _network_worker(self, session_id: int, lan: Client, player_name: str):
        """Runs in a daemon thread; uses its own Client and communicates via self.net_queue."""
        try:
            lan.connect(timeout=5.0)
        except (OSError, OverflowError):
            self.net_queue.put(
                ("CONNECT_ERROR", session_id, f"Could not connect to {lan.server_ip}:{lan.server_port}")
            )
            return

        self.net_queue.put(("CONNECTED", session_id, None))

        if not lan.send(player_name):
            self.net_queue.put(("DISCONNECTED", session_id, "Lost connection while sending name."))
            return

        opponent_name = lan.recv()
        if not opponent_name:
            self.net_queue.put(("DISCONNECTED", session_id, "Server closed while waiting for opponent."))
            return

        if not lan.send("READY"):
            self.net_queue.put(("DISCONNECTED", session_id, "Lost connection before match start."))
            return

        self.net_queue.put(("OPPONENT_JOINED", session_id, opponent_name))

        while True:
            message = lan.recv()
            if not message:
                self.net_queue.put(("DISCONNECTED", session_id, "Connection lost with server."))
                break

            self.net_queue.put(("NET_MSG", session_id, message))
            if message.split(" ")[0] in ("GAME_OVER", "ERROR"):
                break

    def _process_network_queue(self):
        while True:
            try:
                kind, session_id, payload = self.net_queue.get_nowait()
            except queue.Empty:
                break

            if session_id != self._session_id:
                continue

            if kind == "CONNECTED":
                self.status_text = "Waiting for opponent"
            elif kind == "CONNECT_ERROR":
                self.return_to_menu(payload)
            elif kind == "OPPONENT_JOINED":
                self.opponent_name = payload
                self.state = STATE_PLAYING
            elif kind == "NET_MSG":
                self._handle_server_message(payload)
            elif kind == "DISCONNECTED":
                if self.state != STATE_GAME_OVER:
                    self.return_to_menu(payload)

    # ------------------------------------------------------------------
    # Gameplay Protocol Logic (Main Thread Only)
    # ------------------------------------------------------------------
    def _handle_server_message(self, message: str):
        parts = message.split(" ")
        cmd = parts[0]

        if cmd == "SHOOT" and len(parts) > 1:
            self.handle_shot(parts[1])
        elif cmd == "SHIP" and len(parts) > 1:
            self.apply_shot_on_enemy_board(parts[1], ship=True, sunk=False)
            self.your_turn = True
        elif cmd == "SHIP_SUNK" and len(parts) > 1:
            won = self.apply_shot_on_enemy_board(parts[1], ship=True, sunk=True)
            self.your_turn = not won
        elif cmd == "WATER" and len(parts) > 1:
            self.apply_shot_on_enemy_board(parts[1], ship=False, sunk=False)
        elif cmd == "GAME_OVER":
            self._enter_game_over("LOST")
        elif cmd == "TURN":
            self.your_turn = True
        elif cmd == "ERROR":
            if self.state != STATE_GAME_OVER:
                self.return_to_menu("Opponent disconnected or server error.")

    def handle_shot(self, shoot: str):
        row_str, col_letter = shoot.split(":")
        row = int(row_str)
        col = S.LETTER_TO_DECIMAL[col_letter]

        self.last_enemy_move = f"{col_letter}{row + 1}"
        if self.last_enemy_block is not None:
            self.last_enemy_block.is_last_enemy_move = False

        target = self.player_board[row][col]
        target.is_last_enemy_move = True
        self.last_enemy_block = target

        if target.ship is not None:
            ship = target.ship
            if target.state == "water":
                ship.shots += 1
            if ship.is_sunk:
                for r, c in ship.cells():
                    self.player_board[r][c].state = "sunk"
                self.lan.send(
                    f"SHIP_SUNK {ship.start_block[0]},{ship.start_block[1]}:{ship.direction}:{ship.size}"
                )
            else:
                target.state = "hit"
                self.lan.send(f"SHIP {row}:{S.DECIMAL_TO_LETTER[col]}")
        else:
            target.state = "miss"
            self.lan.send(f"WATER {row}:{S.DECIMAL_TO_LETTER[col]}")
            self.your_turn = True

    def apply_shot_on_enemy_board(self, position: str, ship: bool = False, sunk: bool = False) -> bool:
        """Apply shot result on enemy board. Returns True if this shot won the game."""
        parts = position.split(":")

        if sunk:
            start_row, start_col = (int(v) for v in parts[0].split(","))
            direction = int(parts[1])
            size = int(parts[2])

            sunk_cells = []
            r, c = start_row, start_col
            for _ in range(size):
                self.opponent_board[r][c].state = "sunk"
                sunk_cells.append((r, c))
                if direction == 0:
                    c += 1
                else:
                    r += 1

            # Auto-mark safe halo around sunk ship (ships cannot touch even diagonally)
            for sr, sc in sunk_cells:
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        nr, nc = sr + dr, sc + dc
                        if 0 <= nr < S.MAP_SIZE and 0 <= nc < S.MAP_SIZE:
                            neighbor = self.opponent_board[nr][nc]
                            if neighbor.state == "water":
                                neighbor.state = "auto_clear"

            self.player.ships_destroyed += 1
            if self.player.ships_destroyed >= len(self.player.ships):
                self.lan.send("GAME_OVER")
                self._enter_game_over("WON")
                return True
            return False

        row = int(parts[0])
        col = S.LETTER_TO_DECIMAL[parts[1]]
        self.opponent_board[row][col].state = "hit" if ship else "miss"
        return False

    def fire_selected_shot(self):
        if self.state != STATE_PLAYING or not self.your_turn or self.selected_block is None:
            return

        row, col = self.selected_pos
        if not self.lan.send(f"SHOOT {row}:{S.DECIMAL_TO_LETTER[col]}"):
            self.return_to_menu("Lost connection while firing.")
            return

        self.your_turn = False
        self.selected_block.selected = False
        self.selected_block = None
        self.selected_pos = None

    # ------------------------------------------------------------------
    # Board Mouse Helpers
    # ------------------------------------------------------------------
    def _enemy_cell_at(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        rel_x = pos[0] - S.OPPONENT_MAP_OFFSET_X
        rel_y = pos[1] - S.OFFSET_Y
        if rel_x < 0 or rel_y < 0:
            return None

        step = S.BLOCK_SIZE + S.CELL_GAP
        col = rel_x // step
        row = rel_y // step
        if not (0 <= row < S.MAP_SIZE and 0 <= col < S.MAP_SIZE):
            return None

        if (rel_x % step) >= S.BLOCK_SIZE or (rel_y % step) >= S.BLOCK_SIZE:
            return None

        return row, col

    def _clear_enemy_hover(self):
        for row in self.opponent_board:
            for block in row:
                block.hovered = False

    def _update_enemy_hover(self, mouse_pos: tuple[int, int]):
        self._clear_enemy_hover()
        if self.state != STATE_PLAYING or not self.your_turn:
            return

        cell_pos = self._enemy_cell_at(mouse_pos)
        if cell_pos is not None:
            r, c = cell_pos
            if self.opponent_board[r][c].can_shoot:
                self.opponent_board[r][c].hovered = True

    def _click_enemy_board(self, pos: tuple[int, int]):
        cell_pos = self._enemy_cell_at(pos)
        if cell_pos is None:
            return

        row, col = cell_pos
        clicked = self.opponent_board[row][col]
        if not clicked.can_shoot:
            return

        if self.selected_block is clicked:
            self.fire_selected_shot()
            return

        if self.selected_block is not None:
            self.selected_block.selected = False

        self.selected_block = clicked
        self.selected_pos = (row, col)
        clicked.selected = True

    # ------------------------------------------------------------------
    # Event Handling
    # ------------------------------------------------------------------
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit_app()

            if self.state == STATE_MENU:
                self._handle_menu_event(event)
            elif self.state == STATE_WAITING:
                self._handle_waiting_event(event)
            elif self.state == STATE_PLAYING:
                self._handle_playing_event(event)
            elif self.state == STATE_GAME_OVER:
                self._handle_gameover_event(event)

    def _handle_menu_event(self, event: pygame.event.Event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.quit_app()

        res_name = self.name_input.handle_event(event)
        res_ip = self.ip_input.handle_event(event)

        if res_name == "tab":
            self.name_input.active = False
            self.ip_input.active = True
        elif res_ip == "tab":
            self.ip_input.active = False
            self.name_input.active = True
        elif res_name == "submit" or res_ip == "submit":
            self.start_join()

        if self.host_btn.is_clicked(event):
            self.start_host()
        elif self.join_btn.is_clicked(event):
            self.start_join()

    def _handle_waiting_event(self, event: pygame.event.Event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.return_to_menu()
            return

        if self.reroll_btn.is_clicked(event):
            self.player.random_ship_placement(self.player_board)
        elif self.cancel_wait_btn.is_clicked(event):
            self.return_to_menu()

    def _handle_playing_event(self, event: pygame.event.Event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.fire_selected_shot()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.shoot_btn.is_clicked(event):
                self.fire_selected_shot()
            elif self.leave_btn.is_clicked(event):
                self.return_to_menu()
            elif self.your_turn:
                self._click_enemy_board(event.pos)

    def _handle_gameover_event(self, event: pygame.event.Event):
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_q, pygame.K_ESCAPE):
            self.quit_app()
        elif self.play_again_btn.is_clicked(event):
            self.return_to_menu()
        elif self.quit_btn.is_clicked(event):
            self.quit_app()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def _draw_board_grid(self, board: list[list[Block]], with_ships: bool = False):
        for row in board:
            for block in row:
                block.draw(self.screen)
        if with_ships:
            self.player.ships_group.draw(self.screen)
        for row in board:
            for block in row:
                block.draw_overlay(self.screen)

    def _draw_board_frame(self, offset_x: int, title: str, subtitle: str = ""):
        frame = pygame.Rect(
            offset_x - 8,
            S.OFFSET_Y - 8,
            S.BOARD_PIXEL_SIZE + 16,
            S.BOARD_PIXEL_SIZE + 16,
        )
        pygame.draw.rect(self.screen, S.BOARD_BG, frame, border_radius=10)
        pygame.draw.rect(self.screen, S.PANEL_BORDER, frame, width=2, border_radius=10)

        title_surf = self.font_label.render(title, True, S.TEXT_COLOR)
        self.screen.blit(title_surf, (offset_x, S.OFFSET_Y - 56))
        if subtitle:
            sub_surf = self.font_small.render(subtitle, True, S.TEXT_MUTED)
            self.screen.blit(sub_surf, (offset_x + S.BOARD_PIXEL_SIZE - sub_surf.get_width(), S.OFFSET_Y - 54))

        step = S.BLOCK_SIZE + S.CELL_GAP
        for i in range(S.MAP_SIZE):
            col_label = self.font_coord.render(S.ALPHABET[i], True, S.TEXT_MUTED)
            col_cx = offset_x + i * step + S.BLOCK_SIZE // 2
            self.screen.blit(col_label, col_label.get_rect(center=(col_cx, S.OFFSET_Y - 22)))

            row_label = self.font_coord.render(str(i + 1), True, S.TEXT_MUTED)
            row_cy = S.OFFSET_Y + i * step + S.BLOCK_SIZE // 2
            self.screen.blit(row_label, row_label.get_rect(midright=(offset_x - 16, row_cy)))

    def _draw_hud(self):
        hud = pygame.Rect(S.OFFSET_X - 8, 16, S.WIDTH - 2 * (S.OFFSET_X - 8), 58)
        pygame.draw.rect(self.screen, S.PANEL_BG, hud, border_radius=12)
        pygame.draw.rect(self.screen, S.PANEL_BORDER, hud, width=1, border_radius=12)

        p_text = self.font_label.render(
            f"{self.player.name}   •   Fleet: {self.player.ships_remaining}/{S.TOTAL_SHIPS}",
            True,
            S.TEXT_COLOR,
        )
        self.screen.blit(p_text, (hud.x + 20, hud.centery - p_text.get_height() // 2))

        if self.state == STATE_WAITING:
            pill_text, pill_bg, pill_fg = "LOBBY", S.BUTTON_SECONDARY, S.ACCENT_WARNING
        elif self.state == STATE_GAME_OVER:
            if self.game_over_status == "WON":
                pill_text, pill_bg, pill_fg = "VICTORY", S.PILL_WIN_BG, S.ACCENT_SUCCESS
            else:
                pill_text, pill_bg, pill_fg = "DEFEAT", S.PILL_LOSS_BG, S.ACCENT_DANGER
        elif self.your_turn:
            pill_text, pill_bg, pill_fg = "YOUR TURN", S.PILL_WIN_BG, S.ACCENT_SUCCESS
        else:
            pill_text, pill_bg, pill_fg = "OPPONENT'S TURN", S.PILL_WAIT_BG, S.ACCENT_WARNING

        pill_surf = self.font_label.render(pill_text, True, pill_fg)
        pill_rect = pygame.Rect(0, 0, max(190, pill_surf.get_width() + 40), 36)
        pill_rect.center = hud.center
        pygame.draw.rect(self.screen, pill_bg, pill_rect, border_radius=18)
        pygame.draw.rect(self.screen, pill_fg, pill_rect, width=2, border_radius=18)
        self.screen.blit(pill_surf, pill_surf.get_rect(center=pill_rect.center))

        if self.opponent_name:
            enemy_left = S.TOTAL_SHIPS - self.player.ships_destroyed
            o_text = self.font_label.render(
                f"Enemy: {enemy_left}/{S.TOTAL_SHIPS}   •   {self.opponent_name}",
                True,
                S.TEXT_COLOR,
            )
        else:
            o_text = self.font_small.render("Waiting for opponent...", True, S.TEXT_MUTED)
        self.screen.blit(o_text, (hud.right - o_text.get_width() - 20, hud.centery - o_text.get_height() // 2))

    def _draw_menu(self):
        for x in range(0, S.WIDTH, 46):
            pygame.draw.line(self.screen, S.BG_GRID_COLOR, (x, 0), (x, S.HEIGHT), 1)
        for y in range(0, S.HEIGHT, 46):
            pygame.draw.line(self.screen, S.BG_GRID_COLOR, (0, y), (S.WIDTH, y), 1)

        card = self.menu_card
        pygame.draw.rect(self.screen, S.PANEL_BG, card, border_radius=16)
        pygame.draw.rect(self.screen, S.PANEL_BORDER, card, width=2, border_radius=16)

        accent_bar = pygame.Rect(card.x + 2, card.y + 2, card.width - 4, 6)
        pygame.draw.rect(self.screen, S.ACCENT_PRIMARY, accent_bar, border_top_left_radius=14, border_top_right_radius=14)

        title = self.font_title.render("BATTLESHIPS", True, S.TEXT_COLOR)
        self.screen.blit(title, title.get_rect(centerx=card.centerx, y=card.y + 32))

        subtitle = self.font_small.render("Two-Player LAN Naval Strategy", True, S.ACCENT_PRIMARY)
        self.screen.blit(subtitle, subtitle.get_rect(centerx=card.centerx, y=card.y + 84))

        name_lbl = self.font_small.render("CAPTAIN NAME", True, S.TEXT_MUTED)
        self.screen.blit(name_lbl, (self.name_input.rect.x, self.name_input.rect.y - 24))
        self.name_input.draw(self.screen)

        ip_lbl = self.font_small.render("SERVER IP (FOR JOINING)", True, S.TEXT_MUTED)
        self.screen.blit(ip_lbl, (self.ip_input.rect.x, self.ip_input.rect.y - 24))
        self.ip_input.draw(self.screen)

        if self.error_text:
            err = self.font_small.render(self.error_text, True, S.ACCENT_DANGER)
            self.screen.blit(err, err.get_rect(centerx=card.centerx, y=self.ip_input.rect.bottom + 14))

        self.host_btn.draw(self.screen)
        self.join_btn.draw(self.screen)

        hint = self.font_small.render("Tab: switch field  •  Enter: join game  •  Esc: quit", True, S.TEXT_MUTED)
        self.screen.blit(hint, hint.get_rect(centerx=S.WIDTH // 2, y=card.bottom + 22))

    def _draw_waiting(self):
        self._draw_hud()
        self._draw_board_frame(S.OFFSET_X, "YOUR FLEET", "Ready for battle")
        self._draw_board_grid(self.player_board, with_ships=True)

        panel = self.waiting_panel
        pygame.draw.rect(self.screen, S.PANEL_BG, panel, border_radius=12)
        pygame.draw.rect(self.screen, S.PANEL_BORDER, panel, width=2, border_radius=12)

        dots = "." * ((pygame.time.get_ticks() // 450) % 4)
        headline = self.font_heading.render(f"{self.status_text}{dots}", True, S.TEXT_COLOR)
        self.screen.blit(headline, headline.get_rect(centerx=panel.centerx, y=panel.y + 62))

        if self.is_hosting:
            badge_rect = pygame.Rect(panel.x + 42, panel.y + 125, panel.width - 84, 72)
            pygame.draw.rect(self.screen, S.BOARD_BG, badge_rect, border_radius=10)
            pygame.draw.rect(self.screen, S.ACCENT_PRIMARY, badge_rect, width=1, border_radius=10)

            lbl = self.font_small.render("SHARE THIS IP WITH PLAYER 2", True, S.TEXT_MUTED)
            self.screen.blit(lbl, lbl.get_rect(centerx=badge_rect.centerx, y=badge_rect.y + 12))

            ip_surf = self.font_heading.render(self.host_ip_display, True, S.ACCENT_PRIMARY)
            self.screen.blit(ip_surf, ip_surf.get_rect(centerx=badge_rect.centerx, y=badge_rect.y + 34))

            note = self.font_small.render("Playing on one PC? Player 2 can leave IP blank.", True, S.TEXT_MUTED)
            self.screen.blit(note, note.get_rect(centerx=panel.centerx, y=badge_rect.bottom + 14))
        else:
            info = self.font_body.render(f"Server: {self.lan.server_ip}:{self.lan.server_port}", True, S.ACCENT_PRIMARY)
            self.screen.blit(info, info.get_rect(centerx=panel.centerx, y=panel.y + 140))

        self.reroll_btn.draw(self.screen)
        self.cancel_wait_btn.draw(self.screen)

        tip = self.font_small.render("You can reroll your ship layout while waiting.", True, S.TEXT_MUTED)
        self.screen.blit(tip, tip.get_rect(centerx=S.OFFSET_X + S.BOARD_PIXEL_SIZE // 2, y=S.HEIGHT - 74))

    def _draw_playing_boards(self):
        self._draw_hud()

        self._draw_board_frame(S.OFFSET_X, "YOUR FLEET", f"{self.player.ships_remaining} active")
        self._draw_board_frame(
            S.OPPONENT_MAP_OFFSET_X,
            "ENEMY WATERS",
            f"{self.player.ships_destroyed}/{S.TOTAL_SHIPS} sunk",
        )

        self._draw_board_grid(self.player_board, with_ships=True)
        self._draw_board_grid(self.opponent_board, with_ships=False)

        # Footer left: legend matching actual board markers
        legend_y = S.HEIGHT - 76
        self._draw_legend_item(S.OFFSET_X, legend_y, S.TEXT_COLOR, "Hit", fill_bg=S.HIT_BG_COLOR, cross=True)
        self._draw_legend_item(
            S.OFFSET_X + 95,
            legend_y,
            S.SUNK_BORDER_COLOR,
            "Sunk",
            fill_bg=S.SUNK_COLOR,
            border_color=S.SUNK_BORDER_COLOR,
            cross=True,
        )
        self._draw_legend_item(S.OFFSET_X + 205, legend_y, S.MISS_DOT_COLOR, "Miss", fill_bg=S.MISS_COLOR, circle=True)

        # Footer center: Shoot button + hint
        self.shoot_btn.draw(self.screen)

        if self.state == STATE_PLAYING:
            if self.your_turn:
                hint_txt = (
                    "Click target again, press Space/Enter, or click Shoot"
                    if self.selected_block is not None
                    else "Select a target cell on Enemy Waters"
                )
            else:
                hint_txt = f"Waiting for {self.opponent_name} to fire..."
            hint_surf = self.font_small.render(hint_txt, True, S.TEXT_MUTED)
            self.screen.blit(hint_surf, hint_surf.get_rect(centerx=S.WIDTH // 2, y=S.HEIGHT - 36))

        # Footer right: last enemy move + Leave button
        move_txt = f"Last enemy shot: {self.last_enemy_move}" if self.last_enemy_move else "No enemy shots yet"
        move_color = S.LAST_ENEMY_MOVE_COLOR if self.last_enemy_move else S.TEXT_MUTED
        move_surf = self.font_small.render(move_txt, True, move_color)
        self.screen.blit(
            move_surf,
            (
                self.leave_btn.rect.left - move_surf.get_width() - 22,
                self.leave_btn.rect.centery - move_surf.get_height() // 2,
            ),
        )
        self.leave_btn.draw(self.screen)

    def _draw_legend_item(
        self,
        x: int,
        y: int,
        color,
        label: str,
        fill_bg,
        border_color=S.PANEL_BORDER,
        cross: bool = False,
        circle: bool = False,
    ):
        box = pygame.Rect(x, y - 9, 18, 18)
        pygame.draw.rect(self.screen, fill_bg, box, border_radius=4)
        if cross:
            pygame.draw.line(self.screen, color, (box.x + 4, box.y + 4), (box.right - 4, box.bottom - 4), 2)
            pygame.draw.line(self.screen, color, (box.right - 4, box.y + 4), (box.x + 4, box.bottom - 4), 2)
        elif circle:
            pygame.draw.circle(self.screen, color, box.center, 4)
        pygame.draw.rect(self.screen, border_color, box, width=1, border_radius=4)
        txt = self.font_small.render(label, True, S.TEXT_MUTED)
        self.screen.blit(txt, (box.right + 8, y - txt.get_height() // 2))

    def _draw_gameover_overlay(self):
        self.screen.blit(self._dim_overlay, (0, 0))

        card = self.gameover_card
        won = self.game_over_status == "WON"
        accent = S.ACCENT_SUCCESS if won else S.ACCENT_DANGER

        pygame.draw.rect(self.screen, S.PANEL_BG, card, border_radius=16)
        pygame.draw.rect(self.screen, accent, card, width=2, border_radius=16)

        title = self.font_title.render("VICTORY!" if won else "DEFEAT", True, accent)
        self.screen.blit(title, title.get_rect(centerx=card.centerx, y=card.y + 36))

        summary = (
            f"You sank all of {self.opponent_name}'s ships!"
            if won
            else f"{self.opponent_name} sank your entire fleet."
        )
        sub_surf = self.font_body.render(summary, True, S.TEXT_COLOR)
        self.screen.blit(sub_surf, sub_surf.get_rect(centerx=card.centerx, y=card.y + 104))

        stats = self.font_small.render(
            f"Your ships left: {self.player.ships_remaining}/{S.TOTAL_SHIPS}"
            f"   •   Enemy ships sunk: {self.player.ships_destroyed}/{S.TOTAL_SHIPS}",
            True,
            S.TEXT_MUTED,
        )
        self.screen.blit(stats, stats.get_rect(centerx=card.centerx, y=card.y + 148))

        self.play_again_btn.draw(self.screen)
        self.quit_btn.draw(self.screen)

    def draw(self):
        self.screen.fill(S.BG_COLOR)

        if self.state == STATE_MENU:
            self._draw_menu()
        elif self.state == STATE_WAITING:
            self._draw_waiting()
        elif self.state == STATE_PLAYING:
            self._draw_playing_boards()
        elif self.state == STATE_GAME_OVER:
            self._draw_playing_boards()
            self._draw_gameover_overlay()

    def update(self):
        self._process_network_queue()
        mouse_pos = pygame.mouse.get_pos()

        if self.state == STATE_MENU:
            self.host_btn.update_hover(mouse_pos)
            self.join_btn.update_hover(mouse_pos)
        elif self.state == STATE_WAITING:
            self.reroll_btn.update_hover(mouse_pos)
            self.cancel_wait_btn.update_hover(mouse_pos)
        elif self.state == STATE_PLAYING:
            self._update_enemy_hover(mouse_pos)
            self.shoot_btn.enabled = self.your_turn and self.selected_block is not None
            self.shoot_btn.update_hover(mouse_pos)
            self.leave_btn.update_hover(mouse_pos)
        elif self.state == STATE_GAME_OVER:
            self.play_again_btn.update_hover(mouse_pos)
            self.quit_btn.update_hover(mouse_pos)

    def quit_app(self):
        self.cleanup_network()
        pygame.quit()
        sys.exit()

    def run(self):
        while True:
            self.handle_events()
            self.update()
            self.draw()
            pygame.display.update()
            self.clock.tick(S.FPS)


if __name__ == "__main__":
    Game().run()
