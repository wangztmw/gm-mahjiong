"""Game state machine and main loop for Mahjong"""

import pygame
import sys
import time
from typing import Optional, List, Dict

from tiles import Tile
from hand import Hand, Meld
from wall import RoundManager
from action import Action, check_actions, check_self_draw_actions, resolve_conflicts
from player import Player, HumanPlayer
from ai import AIPlayer
from llm_ai import LLMAIPlayer
from llm_config import load_config, save_config, get_effective_config, test_connection, LLM_PRESETS, PRESET_KEYS
from fan import calculate_fan
from renderer import MahjongRenderer
from constants import *


class GameState:
    MENU = "menu"
    LLM_CONFIG = "llm_config"
    DEALING = "dealing"
    PLAYER_DRAW = "player_draw"
    PLAYER_TURN = "player_turn"
    PLAYER_DISCARD = "player_discard"
    AI_TURN = "ai_turn"
    ACTION_PROMPT = "action_prompt"
    SETTLEMENT = "settlement"
    DRAW = "draw"


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE
        )
        pygame.display.set_caption("国标麻将 - Chinese National Standard Mahjong")
        self.clock = pygame.time.Clock()
        self.game_surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.renderer = MahjongRenderer(self.game_surface)

        # Game mode
        self.num_players: int = 4
        self.is_dealer: bool = True
        self.ai_mode: str = "offline"  # "offline" or "llm"
        self.llm_config: Dict = load_config()
        self.llm_test_result: str = ""

        # Players
        self.players: List[Player] = []

        # Round manager
        self.round_mgr = RoundManager()

        # Game state
        self.state = GameState.MENU
        self.selected_tile: Optional[Tile] = None
        self.hover_idx: int = -1
        self.pending_actions: List[Action] = []
        self.message: str = ""
        self.message_time: float = 0
        self.ai_timer: float = 0
        self.ai_delay: float = 0.5
        self.winner_id: int = -1
        self.fan_result = None
        self.is_self_draw_win: bool = False
        self.dealer: int = 0
        self.round_wind: int = 0
        self.round_number: int = 1

        # Menu button rects (set by renderer)
        self._menu_btns: Dict = {}

        # Text input state for LLM config
        self._active_input: str = ""  # "api_key", "base_url", "model", or ""
        self._input_cursor_blink: float = 0
        self._show_api_key: bool = False  # toggle to show/hide API key

    def _init_players(self) -> None:
        """Create players based on num_players and ai_mode"""
        self.players = [HumanPlayer(0, "你")]
        if self.num_players == 3:
            names = ["", "南家", "西家"]
            count = 2
        else:
            names = ["", "东家", "南家", "西家"]
            count = 3

        for i in range(1, count + 1):
            if self.ai_mode == "llm":
                player = LLMAIPlayer(i, names[i], self.llm_config)
            else:
                player = AIPlayer(i, names[i])
            self.players.append(player)

    @property
    def allow_chi(self) -> bool:
        return self.num_players == 4

    def _scale_pos(self, pos: tuple) -> tuple:
        win_w, win_h = self.screen.get_size()
        sx = SCREEN_WIDTH / win_w
        sy = SCREEN_HEIGHT / win_h
        return (int(pos[0] * sx), int(pos[1] * sy))

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0

            self._update(dt)
            self._render()

            win_w, win_h = self.screen.get_size()
            if (win_w, win_h) != (SCREEN_WIDTH, SCREEN_HEIGHT):
                scaled = pygame.transform.smoothscale(self.game_surface, (win_w, win_h))
                self.screen.blit(scaled, (0, 0))
            else:
                self.screen.blit(self.game_surface, (0, 0))

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE:
                    self.screen = pygame.display.set_mode(
                        (event.w, event.h), pygame.RESIZABLE
                    )
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    self._handle_click(self._scale_pos(event.pos))
                elif event.type == pygame.MOUSEMOTION:
                    self._handle_hover(self._scale_pos(event.pos))
                elif event.type == pygame.KEYDOWN:
                    self._handle_key(event)

            pygame.display.flip()

        pygame.quit()
        sys.exit()

    def _handle_key(self, event) -> None:
        """Handle keyboard input"""
        if self.state == GameState.LLM_CONFIG and self._active_input:
            if event.key == pygame.K_BACKSPACE:
                field = self._active_input
                self.llm_config[field] = self.llm_config.get(field, "")[:-1]
            elif event.key == pygame.K_RETURN:
                self._active_input = ""
            elif event.key == pygame.K_TAB:
                fields = ["api_key", "base_url", "model"]
                idx = fields.index(self._active_input) if self._active_input in fields else -1
                self._active_input = fields[(idx + 1) % len(fields)]
            elif event.key == pygame.K_ESCAPE:
                self._active_input = ""
            elif event.key == pygame.K_v and (event.mod & pygame.KMOD_CTRL or event.mod & pygame.KMOD_META):
                # Cmd+V / Ctrl+V paste from clipboard
                try:
                    import subprocess
                    result = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=2)
                    pasted = result.stdout.strip()
                    if pasted:
                        field = self._active_input
                        self.llm_config[field] = self.llm_config.get(field, "") + pasted
                except Exception:
                    pass
            elif event.unicode and event.unicode.isprintable():
                field = self._active_input
                self.llm_config[field] = self.llm_config.get(field, "") + event.unicode
            return

        if event.key == pygame.K_ESCAPE:
            if self.state == GameState.LLM_CONFIG:
                self.state = GameState.MENU
            elif self.state != GameState.MENU:
                self.state = GameState.MENU
            else:
                running = False
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.state == GameState.MENU:
                self._start_round()
            elif self.state in (GameState.SETTLEMENT, GameState.DRAW):
                self._next_round()

    def _start_round(self) -> None:
        if not self.players:
            self._init_players()

        for p in self.players:
            p.reset_hand()
            p.is_dealer = (p.player_id == self.dealer)

        self.round_mgr.start_round(self.dealer, self.round_wind, self.num_players)
        for i, player in enumerate(self.players):
            player.hand = self.round_mgr.hands[i]

        # Inject round_mgr into LLM players
        for p in self.players:
            if isinstance(p, LLMAIPlayer):
                p.set_round_mgr(self.round_mgr)

        self.selected_tile = None
        self.hover_idx = -1
        self.pending_actions = []
        self.winner_id = -1
        self.fan_result = None
        self.is_self_draw_win = False

        if self.round_mgr.hands[self.dealer].can_win():
            self.state = GameState.PLAYER_DRAW if self.dealer == 0 else GameState.AI_TURN
        else:
            if self.round_mgr.current_player == 0:
                self.state = GameState.PLAYER_DRAW
            else:
                self.state = GameState.AI_TURN
                self.ai_timer = 0

        mode = "三人" if self.num_players == 3 else "四人"
        ai = "大模型" if self.ai_mode == "llm" else "离线"
        self._show_message(f"第{self.round_number}局 {mode}麻将({ai}) 庄家: {self.players[self.dealer].name}")

    def _handle_click(self, pos: tuple) -> None:
        if self.state == GameState.MENU:
            self._handle_menu_click(pos)
        elif self.state == GameState.LLM_CONFIG:
            self._handle_llm_config_click(pos)
        elif self.state == GameState.PLAYER_TURN:
            btn = self.renderer.get_button_at_pos(pos)
            if btn:
                self._handle_action_button(btn)
                return
            tile = self.renderer.get_tile_at_pos(pos)
            if tile:
                if tile == self.selected_tile:
                    self._player_discard(tile)
                else:
                    self.selected_tile = tile
        elif self.state == GameState.ACTION_PROMPT:
            btn = self.renderer.get_button_at_pos(pos)
            if btn:
                self._handle_action_button(btn)
        elif self.state in (GameState.SETTLEMENT, GameState.DRAW):
            self._next_round()

    def _handle_menu_click(self, pos: tuple) -> None:
        btns = self._menu_btns
        # Dealer toggle
        if btns.get("dealer_on") and btns["dealer_on"].collidepoint(pos):
            self.is_dealer = True
        elif btns.get("dealer_off") and btns["dealer_off"].collidepoint(pos):
            self.is_dealer = False
        # AI mode toggle
        elif btns.get("ai_offline") and btns["ai_offline"].collidepoint(pos):
            self.ai_mode = "offline"
        elif btns.get("ai_llm") and btns["ai_llm"].collidepoint(pos):
            self.ai_mode = "llm"
        # LLM config button
        elif btns.get("llm_settings") and btns["llm_settings"].collidepoint(pos):
            self.state = GameState.LLM_CONFIG
            self._active_input = ""
        # Start game
        elif btns.get("start_3p") and btns["start_3p"].collidepoint(pos):
            self.num_players = 3
            self._init_players()
            self.dealer = 0 if self.is_dealer else 1
            self.round_number = 1
            self.round_wind = 0
            self._start_round()
        elif btns.get("start_4p") and btns["start_4p"].collidepoint(pos):
            self.num_players = 4
            self._init_players()
            self.dealer = 0 if self.is_dealer else 1
            self.round_number = 1
            self.round_wind = 0
            self._start_round()

    def _handle_llm_config_click(self, pos: tuple) -> None:
        btns = self._menu_btns
        # Provider selection
        for key in PRESET_KEYS:
            btn_key = f"provider_{key}"
            if btns.get(btn_key) and btns[btn_key].collidepoint(pos):
                self.llm_config["provider"] = key
                preset = LLM_PRESETS[key]
                if key != "custom":
                    self.llm_config["base_url"] = preset["base_url"]
                    self.llm_config["model"] = preset["model"]
                return

        # Input field clicks
        for field in ["api_key", "base_url", "model"]:
            btn_key = f"input_{field}"
            if btns.get(btn_key) and btns[btn_key].collidepoint(pos):
                self._active_input = field
                return

        # Show/hide API key toggle
        if btns.get("toggle_key") and btns["toggle_key"].collidepoint(pos):
            self._show_api_key = not self._show_api_key
            return

        # Test connection
        if btns.get("test_btn") and btns["test_btn"].collidepoint(pos):
            ok, msg = test_connection(self.llm_config)
            self.llm_test_result = msg
            return

        # Save & back
        if btns.get("save_btn") and btns["save_btn"].collidepoint(pos):
            save_config(self.llm_config)
            self.llm_test_result = "已保存"
            self.state = GameState.MENU
            return

        # Back without save
        if btns.get("back_btn") and btns["back_btn"].collidepoint(pos):
            self.state = GameState.MENU
            return

        # Click elsewhere deselects input
        self._active_input = ""

    def _handle_hover(self, pos: tuple) -> None:
        if self.state == GameState.PLAYER_TURN:
            self.hover_idx = -1
            for i, (rect, tile) in enumerate(self.renderer.tile_rects):
                if rect.collidepoint(pos):
                    self.hover_idx = i
                    break

    def _handle_action_button(self, btn: dict) -> None:
        action = btn["action"]

        if action.action_type == Action.PASS:
            self.pending_actions = []
            self.state = GameState.PLAYER_TURN if self.round_mgr.current_player == 0 else GameState.AI_TURN
            return

        if action.action_type == Action.WIN:
            self._handle_win(self.round_mgr.current_player, True)
            return

        if action.action_type == Action.PONG:
            self.round_mgr.do_pong(0, self.round_mgr.last_discard)
            self._show_message("碰!")
            self.pending_actions = []
            self.state = GameState.PLAYER_TURN
            return

        if action.action_type == Action.CHI:
            self.round_mgr.do_chi(0, action.tiles)
            self._show_message("吃!")
            self.pending_actions = []
            self.state = GameState.PLAYER_TURN
            return

        if action.action_type == Action.KONG:
            self.round_mgr.do_kong(0, self.round_mgr.last_discard, "kong")
            self._show_message("杠!")
            self.state = GameState.PLAYER_DRAW
            self.pending_actions = []
            return

        if action.action_type == Action.AN_KONG:
            tile = action.tiles[0]
            self.round_mgr.do_kong(0, tile, "an_kong")
            self._show_message("暗杠!")
            self.state = GameState.PLAYER_DRAW
            self.pending_actions = []
            return

        if action.action_type == Action.JIA_KONG:
            tile = action.tiles[0]
            self.round_mgr.do_kong(0, tile, "jia_kong")
            self._show_message("加杠!")
            self.state = GameState.PLAYER_DRAW
            self.pending_actions = []
            return

    def _player_discard(self, tile: Tile) -> None:
        if not self.round_mgr.hands[0].has_tile(tile):
            return
        self.round_mgr.discard_tile(0, tile)
        self.selected_tile = None

        self._check_ai_actions_on_discard(0, tile)
        if self.state == GameState.SETTLEMENT:
            return

        if self.round_mgr.current_player != 0:
            self._advance_to_next_player()
            return

        self.round_mgr.next_player()
        self._advance_to_next_player()

    def _handle_win(self, player_id: int, is_self_draw: bool) -> None:
        self.winner_id = player_id
        self.is_self_draw_win = is_self_draw
        self.pending_actions = []

        hand = self.round_mgr.hands[player_id]
        win_tile = self.round_mgr.last_discard if not is_self_draw else hand.tiles[-1]

        self.fan_result = calculate_fan(
            hand, win_tile, is_self_draw,
            self.round_mgr.seat_winds[player_id],
            self.round_mgr.round_wind,
            is_kong_win=False,
            is_last_tile=self.round_mgr.wall.remaining <= 0,
        )

        if self.fan_result:
            score = self.fan_result.score
            num_others = self.num_players - 1
            self.players[player_id].score += score * num_others
            for i in range(self.num_players):
                if i != player_id:
                    self.players[i].score -= score

        self.state = GameState.SETTLEMENT

    def _next_round(self) -> None:
        if self.winner_id != self.dealer:
            self.dealer = (self.dealer + 1) % self.num_players
            if self.dealer == 0:
                self.round_wind = (self.round_wind + 1) % self.num_players
        self.round_number += 1
        self._start_round()

    def _update(self, dt: float) -> None:
        if self.message and time.time() - self.message_time > 2.0:
            self.message = ""

        if self.state == GameState.PLAYER_DRAW:
            closed = len(self.round_mgr.hands[0].tiles)
            melds = len(self.round_mgr.hands[0].melds)
            expected_wait = 13 - 3 * melds

            if closed == expected_wait:
                tile = self.round_mgr.draw_tile(0)
                if tile is None:
                    self.state = GameState.DRAW
                    return

                actions = check_self_draw_actions(self.players[0].hand, tile, 0)
                win_actions = [a for a in actions if a.action_type == Action.WIN]
                kong_actions = [a for a in actions if a.action_type in (Action.AN_KONG, Action.JIA_KONG)]

                if win_actions or kong_actions:
                    self.pending_actions = actions

            self.state = GameState.PLAYER_TURN

        elif self.state == GameState.AI_TURN:
            self.ai_timer += dt
            if self.ai_timer < self.ai_delay:
                return

            pid = self.round_mgr.current_player
            player = self.players[pid]
            closed = len(player.hand.tiles)
            melds = len(player.hand.melds)
            expected_wait = 13 - 3 * melds
            expected_discard = 14 - 3 * melds

            if closed == expected_wait:
                tile = self.round_mgr.draw_tile(pid)
                if tile is None:
                    self.state = GameState.DRAW
                    return

                actions = check_self_draw_actions(player.hand, tile, pid)

                win_actions = [a for a in actions if a.action_type == Action.WIN]
                if win_actions:
                    self._handle_win(pid, True)
                    return

                kong_actions = [a for a in actions if a.action_type in (Action.AN_KONG, Action.JIA_KONG)]
                if kong_actions:
                    chosen = player.choose_action(actions)
                    if chosen.action_type == Action.AN_KONG:
                        self.round_mgr.do_kong(pid, chosen.tiles[0], "an_kong")
                        self._show_message(f"{player.name} 暗杠!")
                        self.ai_timer = 0
                        return
                    elif chosen.action_type == Action.JIA_KONG:
                        self.round_mgr.do_kong(pid, chosen.tiles[0], "jia_kong")
                        self._show_message(f"{player.name} 加杠!")
                        self.ai_timer = 0
                        return

            if closed >= expected_discard or closed == expected_wait + 1:
                discard = player.choose_discard()
                if not discard and player.hand.tiles:
                    discard = player.hand.tiles[-1]

                if discard:
                    self.round_mgr.discard_tile(pid, discard)

                    human_actions = check_actions(
                        self.players[0].hand, discard, 0,
                        is_self_draw=False, allow_chi=self.allow_chi
                    )
                    if human_actions:
                        self.pending_actions = human_actions
                        self.state = GameState.ACTION_PROMPT
                        return

                    self._check_ai_actions_on_discard(pid, discard)
                    if self.state == GameState.SETTLEMENT:
                        return

                    if self.round_mgr.current_player == pid:
                        self.round_mgr.next_player()
            else:
                self.round_mgr.next_player()

            self._advance_to_next_player()

    def _render(self) -> None:
        if self.state == GameState.MENU:
            self._menu_btns = self.renderer.draw_menu(
                self.is_dealer, self.ai_mode
            )
            return

        if self.state == GameState.LLM_CONFIG:
            self._menu_btns = self.renderer.draw_llm_config(
                self.llm_config, self._active_input, self.llm_test_result,
                self._show_api_key
            )
            return

        self.renderer.draw_table()

        for i, player in enumerate(self.players):
            is_current = (self.round_mgr.current_player == i)
            self.renderer.draw_hand(
                player.hand, i, is_current,
                self.selected_tile if i == 0 else None,
                self.hover_idx if i == 0 else -1,
                self.num_players
            )

        self.renderer.draw_discards(self.round_mgr.discards, self.round_mgr, self.num_players)

        for i, player in enumerate(self.players):
            self.renderer.draw_player_info(
                i, player.name,
                self.round_mgr.current_player == i,
                len(player.hand.tiles),
                player.score,
                player.is_dealer,
                self.num_players
            )

        self.renderer.draw_wind_indicator(self.round_mgr.round_wind, self.round_mgr.dealer)
        self.renderer.draw_remaining(self.round_mgr.wall.remaining)

        hint = ""
        if self.state == GameState.PLAYER_TURN:
            if self.selected_tile:
                hint = f"已选中: {self.selected_tile}  再次点击出牌"
            else:
                hint = "你的回合 - 点击选牌，再次点击出牌"
        elif self.state == GameState.PLAYER_DRAW:
            hint = "摸牌中..."
        elif self.state == GameState.AI_TURN:
            hint = "AI思考中..." if self.ai_mode == "llm" else "电脑思考中..."
        elif self.state == GameState.ACTION_PROMPT:
            hint = "选择操作"
        self.renderer.draw_status(self.state, hint)

        if self.state == GameState.PLAYER_TURN and self.pending_actions:
            self.renderer.draw_action_buttons(self.pending_actions)
        elif self.state == GameState.PLAYER_TURN and not self.pending_actions:
            # Check if human can win right now and show Hu button
            if self.round_mgr.hands[0].can_win():
                last_tile = self.round_mgr.hands[0].tiles[-1]
                win_action = Action(Action.WIN, [last_tile], player_id=0,
                                     priority=100)
                self.renderer.draw_action_buttons([win_action])
        elif self.state == GameState.ACTION_PROMPT:
            self.renderer.draw_action_buttons(self.pending_actions)

        if self.message:
            self.renderer.draw_message(self.message)

        if self.state == GameState.SETTLEMENT:
            self.renderer.draw_settlement(
                self.winner_id, self.fan_result,
                self.players, self.is_self_draw_win,
                round_mgr=self.round_mgr
            )

        if self.state == GameState.DRAW:
            self.renderer.draw_draw_result()

    def _advance_to_next_player(self) -> None:
        if self.round_mgr.current_player == 0:
            self.state = GameState.PLAYER_DRAW
        else:
            self.state = GameState.AI_TURN
            self.ai_timer = 0

    def _check_ai_actions_on_discard(self, discarder_pid: int, discard: Tile) -> None:
        other_actions = {}
        for other_pid in range(self.num_players):
            if other_pid == discarder_pid or other_pid == 0:
                continue
            acts = check_actions(
                self.players[other_pid].hand, discard, other_pid,
                is_self_draw=False, allow_chi=self.allow_chi
            )
            if acts:
                other_actions[other_pid] = acts

        if other_actions:
            result = resolve_conflicts(other_actions)
            if result:
                apid, action = result
                if action.action_type == Action.WIN:
                    self._handle_win(apid, False)
                elif action.action_type == Action.PONG:
                    self.round_mgr.do_pong(apid, discard)
                    self._show_message(f"{self.players[apid].name} 碰!")
                elif action.action_type == Action.KONG:
                    self.round_mgr.do_kong(apid, discard, "kong")
                    self._show_message(f"{self.players[apid].name} 杠!")

    def _show_message(self, msg: str) -> None:
        self.message = msg
        self.message_time = time.time()
