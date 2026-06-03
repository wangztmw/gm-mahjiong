"""Pygame renderer for Mahjong game"""

import pygame
import sys
import os
from tiles import Tile, TileType, SUIT_TILES, NUM_CHARS, WIND_NAMES, FLOWER_NAMES
from hand import Hand, Meld
from wall import RoundManager
from action import Action
from constants import *
from typing import List, Optional, Dict, Tuple


# ── Font management (Mac-optimized) ──────────────────────────────

_FONT_CACHE: Dict[int, pygame.font.Font] = {}
_CJK_FONT_PATH: Optional[str] = None


def _find_cjk_font_path() -> Optional[str]:
    """Find the best CJK font file on the system (Mac priority)"""
    candidates = [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
        "/System/Library/Fonts/CJKSymbolsFallback.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path

    # Fallback: search common directories
    for search_dir in ["/System/Library/Fonts", "/Library/Fonts",
                       os.path.expanduser("~/Library/Fonts")]:
        if not os.path.exists(search_dir):
            continue
        for root, dirs, files in os.walk(search_dir):
            for f in files:
                lower = f.lower()
                if lower.endswith(('.ttf', '.ttc', '.otf')):
                    if any(k in lower for k in ['hei', 'song', 'hira', 'cjk', 'pingfang']):
                        return os.path.join(root, f)
    return None


def _init_font_module() -> None:
    """Initialize the CJK font path once"""
    global _CJK_FONT_PATH
    if _CJK_FONT_PATH is None:
        _CJK_FONT_PATH = _find_cjk_font_path()


def get_font(size: int) -> pygame.font.Font:
    """Get a font that properly renders Chinese characters on Mac"""
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]

    _init_font_module()

    if _CJK_FONT_PATH:
        try:
            font = pygame.font.Font(_CJK_FONT_PATH, size)
            test = font.render("万", True, (0, 0, 0))
            if test.get_width() > 5:
                _FONT_CACHE[size] = font
                return font
        except Exception:
            pass

    # Fallback to SysFont
    for name in ["stheitimedium", "stheitilight", "songti", "hiraginosansgb"]:
        try:
            font = pygame.font.SysFont(name, size)
            test = font.render("万", True, (0, 0, 0))
            if test.get_width() > 5:
                _FONT_CACHE[size] = font
                return font
        except Exception:
            continue

    font = pygame.font.Font(None, size)
    _FONT_CACHE[size] = font
    return font


class TileRenderer:
    """Renders individual tiles using Pygame"""

    _cache: Dict = {}

    @classmethod
    def render_tile(cls, tile: Tile, width: int = TILE_W, height: int = TILE_H,
                    face_up: bool = True, selected: bool = False,
                    hover: bool = False, small: bool = False) -> pygame.Surface:
        """Render a single tile as a Pygame surface"""
        cache_key = (tile.code, width, height, face_up, selected, hover)
        if cache_key in cls._cache:
            return cls._cache[cache_key]

        surf = pygame.Surface((width, height), pygame.SRCALPHA)

        if not face_up:
            cls._draw_tile_back(surf, width, height)
        else:
            cls._draw_tile_face(surf, tile, width, height, selected, hover)

        cls._cache[cache_key] = surf
        return surf

    @classmethod
    def _draw_tile_back(cls, surf: pygame.Surface, w: int, h: int):
        """Draw tile back"""
        pygame.draw.rect(surf, TILE_SHADOW, (2, 2, w - 2, h - 2), border_radius=4)
        pygame.draw.rect(surf, TILE_BACK, (0, 0, w - 2, h - 2), border_radius=4)
        pygame.draw.rect(surf, TILE_BACK_PATTERN, (4, 4, w - 10, h - 10), border_radius=3)
        cx, cy = (w - 2) // 2, (h - 2) // 2
        pts = [(cx, cy - 10), (cx + 7, cy), (cx, cy + 10), (cx - 7, cy)]
        pygame.draw.polygon(surf, (60, 120, 200), pts)
        pygame.draw.polygon(surf, (80, 150, 220), pts, 1)

    @classmethod
    def _draw_tile_face(cls, surf: pygame.Surface, tile: Tile, w: int, h: int,
                         selected: bool, hover: bool):
        """Draw tile face"""
        bg = TILE_SELECTED if selected else (TILE_HOVER if hover else TILE_BG)
        offset_y = -8 if selected else 0

        pygame.draw.rect(surf, TILE_SHADOW, (2, 2 + offset_y, w - 2, h - 2), border_radius=4)
        pygame.draw.rect(surf, bg, (0, offset_y, w - 2, h - 2), border_radius=4)
        pygame.draw.rect(surf, TILE_BORDER, (0, offset_y, w - 2, h - 2), 1, border_radius=4)

        color = cls._get_tile_color(tile)

        if tile.is_flower:
            cls._draw_flower(surf, tile, w, h, offset_y, color)
        elif tile.tile_type == TileType.JIAN and tile.value == 0:  # 中
            font = get_font(h // 2)
            text = font.render("中", True, color)
            rect = text.get_rect(center=(w // 2 - 1, h // 2 + offset_y))
            surf.blit(text, rect)
        elif tile.tile_type == TileType.JIAN and tile.value == 1:  # 发
            font = get_font(h // 2)
            text = font.render("發", True, color)
            rect = text.get_rect(center=(w // 2 - 1, h // 2 + offset_y))
            surf.blit(text, rect)
        elif tile.tile_type == TileType.JIAN and tile.value == 2:  # 白
            pygame.draw.rect(surf, COLOR_BAI, (8, 8 + offset_y, w - 18, h - 18), 2, border_radius=2)
        elif tile.is_suit:
            cls._draw_suit_tile(surf, tile, w, h, offset_y, color)
        elif tile.is_wind:
            font = get_font(h // 2)
            text = font.render(tile.display_char, True, color)
            rect = text.get_rect(center=(w // 2 - 1, h // 2 + offset_y))
            surf.blit(text, rect)

    @classmethod
    def _draw_suit_tile(cls, surf: pygame.Surface, tile: Tile, w: int, h: int,
                         offset_y: int, color: Tuple):
        """Draw a suit tile (万/条/筒)"""
        num_font = get_font(h // 3)
        num_text = num_font.render(tile.display_char, True, color)
        num_rect = num_text.get_rect(center=(w // 2 - 1, h // 3 + offset_y))
        surf.blit(num_text, num_rect)

        suit_font = get_font(h // 4)
        suit_text = suit_font.render(tile.display_suit, True, color)
        suit_rect = suit_text.get_rect(center=(w // 2 - 1, h * 2 // 3 + offset_y))
        surf.blit(suit_text, suit_rect)

    @classmethod
    def _draw_flower(cls, surf: pygame.Surface, tile: Tile, w: int, h: int,
                      offset_y: int, color: Tuple):
        """Draw a flower tile"""
        font = get_font(h // 3)
        text = font.render(tile.display_char, True, color)
        rect = text.get_rect(center=(w // 2 - 1, h // 2 + offset_y))
        surf.blit(text, rect)

    @staticmethod
    def _get_tile_color(tile: Tile) -> Tuple:
        if tile.tile_type == TileType.WAN:
            return COLOR_WAN
        elif tile.tile_type == TileType.TIAO:
            return COLOR_TIAO
        elif tile.tile_type == TileType.TONG:
            return COLOR_TONG
        elif tile.tile_type == TileType.FENG:
            return COLOR_FENG
        elif tile.tile_type == TileType.JIAN:
            if tile.value == 0:
                return COLOR_ZHONG
            elif tile.value == 1:
                return COLOR_FA
            else:
                return COLOR_BAI
        elif tile.tile_type == TileType.HUA:
            return COLOR_HUA
        return BLACK

    @classmethod
    def clear_cache(cls):
        cls._cache.clear()


class MahjongRenderer:
    """Main renderer for the Mahjong game"""

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.tile_renderer = TileRenderer()
        self.font = get_font(24)
        self.small_font = get_font(18)
        self.tiny_font = get_font(14)
        self.big_font = get_font(48)
        self.title_font = get_font(64)
        self.buttons: List[Dict] = []
        self.tile_rects: List[Tuple[pygame.Rect, Tile]] = []

    def draw_table(self) -> None:
        """Draw the mahjong table background"""
        self.screen.fill(BG_COLOR)
        table_rect = pygame.Rect(20, 20, SCREEN_WIDTH - 40, SCREEN_HEIGHT - 40)
        pygame.draw.rect(self.screen, TABLE_COLOR, table_rect, border_radius=20)
        pygame.draw.rect(self.screen, TABLE_BORDER, table_rect, 3, border_radius=20)

    def draw_hand(self, hand: Hand, player_id: int, is_current: bool,
                  selected_tile: Optional[Tile] = None, hover_idx: int = -1,
                  num_players: int = 4) -> None:
        """Draw a player's hand with melds"""
        if player_id == 0:
            self.tile_rects.clear()
        tiles = hand.closed_tiles
        melds = hand.melds

        if player_id == 0:
            self._draw_bottom_hand(tiles, melds, is_current, selected_tile, hover_idx)
        elif num_players == 3:
            # 3-player: 1=right, 2=left (no top)
            if player_id == 1:
                self._draw_right_hand(tiles, melds, is_current)
            elif player_id == 2:
                self._draw_left_hand(tiles, melds, is_current)
        else:
            # 4-player: 1=right, 2=top, 3=left
            if player_id == 1:
                self._draw_right_hand(tiles, melds, is_current)
            elif player_id == 2:
                self._draw_top_hand(tiles, melds, is_current)
            elif player_id == 3:
                self._draw_left_hand(tiles, melds, is_current)

    # ── Bottom player (Human) ──────────────────────────────────

    def _draw_bottom_hand(self, tiles: List[Tile], melds: List[Meld],
                           is_current: bool, selected_tile: Optional[Tile],
                           hover_idx: int) -> None:
        """Draw bottom player's hand (human) - face up"""
        y = BOTTOM_HAND_Y
        # Calculate total width: tiles + gap + melds
        tiles_width = len(tiles) * (TILE_W + TILE_GAP) - TILE_GAP
        melds_width = 0
        if melds:
            melds_width = MELD_GAP  # leading gap
            for meld in melds:
                melds_width += len(meld.tiles[:3]) * (TILE_SMALL_W + 2) - 2 + MELD_GAP
        total_width = tiles_width + melds_width
        start_x = (SCREEN_WIDTH - total_width) // 2

        # Draw closed tiles
        for i, tile in enumerate(tiles):
            is_selected = (tile == selected_tile)
            is_hover = (i == hover_idx)
            tile_surf = self.tile_renderer.render_tile(
                tile, TILE_W, TILE_H, True, is_selected, is_hover
            )
            x = start_x + i * (TILE_W + TILE_GAP)
            self.screen.blit(tile_surf, (x, y))
            self.tile_rects.append((pygame.Rect(x, y - (8 if is_selected else 0),
                                                 TILE_W, TILE_H), tile))

        # Draw melds to the right of hand
        if melds:
            meld_x = start_x + tiles_width + MELD_GAP
            meld_y = y + (TILE_H - TILE_SMALL_H) // 2
            for meld in melds:
                for j, tile in enumerate(meld.tiles[:3]):
                    tile_surf = self.tile_renderer.render_tile(
                        tile, TILE_SMALL_W, TILE_SMALL_H, True
                    )
                    self.screen.blit(tile_surf, (meld_x, meld_y))
                    meld_x += TILE_SMALL_W + 2
                meld_x += MELD_GAP

    # ── Top player (AI) ────────────────────────────────────────

    def _draw_top_hand(self, tiles: List[Tile], melds: List[Meld], is_current: bool) -> None:
        """Draw top player's hand - face down, melds face up below"""
        # Hand tiles (face down)
        hand_width = len(tiles) * (TILE_SMALL_W + 2) - 2
        melds_width = 0
        if melds:
            melds_width = MELD_GAP
            for meld in melds:
                melds_width += len(meld.tiles[:3]) * (TILE_SMALL_W + 2) - 2 + MELD_GAP
        total_width = max(hand_width, melds_width)
        start_x = (SCREEN_WIDTH - total_width) // 2

        for i, tile in enumerate(tiles):
            tile_surf = self.tile_renderer.render_tile(
                tile, TILE_SMALL_W, TILE_SMALL_H, False
            )
            x = start_x + i * (TILE_SMALL_W + 2)
            self.screen.blit(tile_surf, (x, TOP_HAND_Y))

        # Melds below hand
        if melds:
            meld_x = start_x
            meld_y = TOP_MELD_Y
            for meld in melds:
                for j, tile in enumerate(meld.tiles[:3]):
                    tile_surf = self.tile_renderer.render_tile(
                        tile, TILE_SMALL_W, TILE_SMALL_H, True
                    )
                    self.screen.blit(tile_surf, (meld_x, meld_y))
                    meld_x += TILE_SMALL_W + 2
                meld_x += MELD_GAP

    # ── Right player (AI) ──────────────────────────────────────

    def _draw_right_hand(self, tiles: List[Tile], melds: List[Meld], is_current: bool) -> None:
        """Draw right player's hand - face down, melds face up to the left"""
        # Hand tiles (face down, vertical stack)
        hand_x = RIGHT_HAND_X
        start_y = (SCREEN_HEIGHT - len(tiles) * 20) // 2

        for i, tile in enumerate(tiles):
            tile_surf = self.tile_renderer.render_tile(
                tile, TILE_SMALL_W, TILE_SMALL_H, False
            )
            y = start_y + i * 20
            self.screen.blit(tile_surf, (hand_x, y))

        # Melds to the left of hand, stacked vertically
        if melds:
            meld_x = RIGHT_MELD_X
            meld_y = start_y
            for meld in melds:
                for j, tile in enumerate(meld.tiles[:3]):
                    tile_surf = self.tile_renderer.render_tile(
                        tile, TILE_SMALL_W, TILE_SMALL_H, True
                    )
                    self.screen.blit(tile_surf, (meld_x, meld_y))
                    meld_y += TILE_SMALL_H + 2
                meld_y += 4  # gap between meld groups

    # ── Left player (AI) ───────────────────────────────────────

    def _draw_left_hand(self, tiles: List[Tile], melds: List[Meld], is_current: bool) -> None:
        """Draw left player's hand - face down, melds face up to the right"""
        # Hand tiles (face down, vertical stack)
        hand_x = LEFT_HAND_X
        start_y = (SCREEN_HEIGHT - len(tiles) * 20) // 2

        for i, tile in enumerate(tiles):
            tile_surf = self.tile_renderer.render_tile(
                tile, TILE_SMALL_W, TILE_SMALL_H, False
            )
            y = start_y + i * 20
            self.screen.blit(tile_surf, (hand_x, y))

        # Melds to the right of hand, stacked vertically
        if melds:
            meld_x = LEFT_MELD_X
            meld_y = start_y
            for meld in melds:
                for j, tile in enumerate(meld.tiles[:3]):
                    tile_surf = self.tile_renderer.render_tile(
                        tile, TILE_SMALL_W, TILE_SMALL_H, True
                    )
                    self.screen.blit(tile_surf, (meld_x, meld_y))
                    meld_y += TILE_SMALL_H + 2
                meld_y += 4  # gap between meld groups

    # ── Discards ───────────────────────────────────────────────

    def draw_discards(self, discards: List[List[Tile]], round_mgr: RoundManager,
                       num_players: int = 4) -> None:
        """Draw all players' discard piles"""
        if num_players == 3:
            positions = [DISCARD_BOTTOM, DISCARD_RIGHT, DISCARD_LEFT]
        else:
            positions = [DISCARD_BOTTOM, DISCARD_RIGHT, DISCARD_TOP, DISCARD_LEFT]

        for pid, discard_list in enumerate(discards):
            if not discard_list:
                continue
            bx, by = positions[pid]
            cols = min(len(discard_list), 12)

            for i, tile in enumerate(discard_list):
                row = i // cols
                col = i % cols
                is_last = (i == len(discard_list) - 1 and
                          pid == round_mgr.last_discard_player)

                tile_surf = self.tile_renderer.render_tile(
                    tile, TILE_MINI_W, TILE_MINI_H, True
                )

                if pid == 0:  # Bottom
                    x = bx - (cols * (TILE_MINI_W + 2)) // 2 + col * (TILE_MINI_W + 2)
                    y = by + row * (TILE_MINI_H + 2)
                elif pid == 1:  # Right
                    x = bx + row * (TILE_MINI_H + 2)
                    y = by - (cols * (TILE_MINI_W + 2)) // 2 + col * (TILE_MINI_W + 2)
                elif pid == 2:  # Top
                    x = bx - (cols * (TILE_MINI_W + 2)) // 2 + col * (TILE_MINI_W + 2)
                    y = by + row * (TILE_MINI_H + 2)
                else:  # Left
                    x = bx - row * (TILE_MINI_H + 2)
                    y = by - (cols * (TILE_MINI_W + 2)) // 2 + col * (TILE_MINI_W + 2)

                if is_last:
                    highlight = pygame.Surface((TILE_MINI_W + 2, TILE_MINI_H + 2), pygame.SRCALPHA)
                    highlight.fill((255, 255, 100, 80))
                    self.screen.blit(highlight, (x - 1, y - 1))

                self.screen.blit(tile_surf, (x, y))

    # ── Info displays ──────────────────────────────────────────

    def draw_wind_indicator(self, round_wind: int, dealer: int) -> None:
        """Draw round wind and dealer indicator"""
        text = f"场风: {WIND_NAMES[round_wind]}  庄: 玩家{dealer + 1}"
        surf = self.small_font.render(text, True, GOLD)
        self.screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, INFO_BAR_Y))

    def draw_remaining(self, remaining: int) -> None:
        """Draw remaining wall tiles count"""
        text = f"余牌: {remaining}"
        surf = self.small_font.render(text, True, WHITE)
        self.screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, INFO_BAR_REMAIN_Y))

    def draw_status(self, state: str, hint: str = "") -> None:
        """Draw current game state and hint"""
        state_names = {
            "menu": "", "dealing": "发牌中...",
            "player_draw": "摸牌", "player_turn": "你的回合 - 点击选牌，再次点击出牌",
            "player_discard": "出牌", "ai_turn": "电脑思考中...",
            "action_prompt": "选择操作", "game_over": "游戏结束",
            "settlement": "结算", "draw": "流局",
        }
        label = state_names.get(state, state)
        if hint:
            label = hint
        surf = self.small_font.render(label, True, YELLOW)
        self.screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, BOTTOM_STATUS_Y))

    def draw_player_info(self, player_id: int, name: str, is_current: bool,
                          tile_count: int, score: int, is_dealer: bool,
                          num_players: int = 4) -> None:
        """Draw player name and info"""
        if num_players == 3:
            positions = [
                (SCREEN_WIDTH // 2, BOTTOM_INFO_Y),    # Bottom
                (SCREEN_WIDTH - 120, RIGHT_INFO_Y),     # Right
                (120, LEFT_INFO_Y),                       # Left
            ]
        else:
            positions = [
                (SCREEN_WIDTH // 2, BOTTOM_INFO_Y),    # Bottom
                (SCREEN_WIDTH - 120, RIGHT_INFO_Y),     # Right
                (SCREEN_WIDTH // 2, TOP_INFO_Y),         # Top
                (120, LEFT_INFO_Y),                       # Left
            ]
        x, y = positions[player_id]

        color = YELLOW if is_current else WHITE
        dealer_mark = " [庄]" if is_dealer else ""
        text = f"{name}{dealer_mark} ({tile_count}张) {score}分"
        surf = self.small_font.render(text, True, color)
        self.screen.blit(surf, (x - surf.get_width() // 2, y))

    # ── Action buttons ─────────────────────────────────────────

    def draw_action_buttons(self, actions: List, callback_data: Optional[dict] = None) -> None:
        """Draw action buttons (吃/碰/杠/胡/过)"""
        self.buttons.clear()
        if not actions:
            return

        action_labels = {
            "chi": "吃", "pong": "碰", "kong": "明杠",
            "an_kong": "暗杠", "jia_kong": "加杠",
            "win": "胡!", "pass": "过"
        }
        action_colors = {
            "chi": (60, 150, 60), "pong": (60, 60, 180),
            "kong": (180, 60, 60), "an_kong": (180, 100, 60),
            "jia_kong": (180, 130, 60), "win": (220, 40, 40),
            "pass": (100, 100, 100),
        }

        # Add pass option
        all_actions = list(actions) + [type(actions[0])(Action.PASS, player_id=actions[0].player_id)]

        total_w = len(all_actions) * 90
        start_x = (SCREEN_WIDTH - total_w) // 2
        y = ACTION_BTN_Y

        # Background panel
        panel = pygame.Surface((total_w + 20, 55), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 180))
        self.screen.blit(panel, (start_x - 10, y - 8))

        for i, action in enumerate(all_actions):
            label = action_labels.get(action.action_type, action.action_type)
            color = action_colors.get(action.action_type, BUTTON_COLOR)
            x = start_x + i * 90

            rect = pygame.Rect(x, y, 80, 40)
            pygame.draw.rect(self.screen, color, rect, border_radius=6)
            pygame.draw.rect(self.screen, WHITE, rect, 1, border_radius=6)

            text_surf = self.font.render(label, True, WHITE)
            text_rect = text_surf.get_rect(center=rect.center)
            self.screen.blit(text_surf, text_rect)

            self.buttons.append({
                "rect": rect,
                "action": action,
                "label": label,
            })

    def draw_waiting_tiles(self, tiles: List[Tile]) -> None:
        """Draw waiting tiles indicator"""
        if not tiles:
            return
        text = "听牌: "
        for t in tiles:
            text += str(t) + " "
        surf = self.small_font.render(text, True, YELLOW)
        self.screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, BOTTOM_INFO_Y - 25))

    # ── Message / overlays ─────────────────────────────────────

    def draw_message(self, message: str, duration: int = 2000) -> None:
        """Draw a centered message"""
        surf = self.big_font.render(message, True, GOLD)
        rect = surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 40))
        bg = pygame.Surface((rect.width + 40, rect.height + 20), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 180))
        self.screen.blit(bg, (rect.x - 20, rect.y - 10))
        self.screen.blit(surf, rect)

    def draw_settlement(self, winner_id: int, fan_result, players: list,
                         is_self_draw: bool, round_mgr=None) -> None:
        """Draw settlement screen with winner's hand revealed"""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))

        cx = SCREEN_WIDTH // 2
        title = "自摸!" if is_self_draw else "点炮!"
        title_surf = self.title_font.render(title, True, GOLD)
        title_rect = title_surf.get_rect(center=(cx, 120))
        self.screen.blit(title_surf, title_rect)

        winner_name = players[winner_id].name
        winner_surf = self.big_font.render(f"{winner_name} 胡牌", True, YELLOW)
        winner_rect = winner_surf.get_rect(center=(cx, 180))
        self.screen.blit(winner_surf, winner_rect)

        # Show winner's hand tiles face-up
        cur_y = 230
        if round_mgr is not None:
            from llm_ai import tile_to_str, melds_to_str
            hand = round_mgr.hands[winner_id]

            # Hand label
            hand_label = self.font.render("手牌:", True, WHITE)
            self.screen.blit(hand_label, (cx - 420, cur_y))
            cur_y += 30

            # Draw closed tiles as small face-up tiles
            tile_w, tile_h = 36, 50
            gap = 3
            start_x = cx - 420
            x = start_x
            for tile in hand.closed_tiles:
                self._draw_mini_tile(x, cur_y, tile_w, tile_h, tile, face_up=True)
                x += tile_w + gap
                if x > cx + 420:
                    x = start_x
                    cur_y += tile_h + gap
            cur_y += tile_h + 10

            # Draw melds
            if hand.melds:
                meld_label = self.font.render("副露:", True, WHITE)
                self.screen.blit(meld_label, (cx - 420, cur_y))
                cur_y += 25
                x = start_x
                for meld in hand.melds:
                    for tile in meld.tiles:
                        self._draw_mini_tile(x, cur_y, tile_w, tile_h, tile, face_up=True)
                        x += tile_w + gap
                    x += 10
                cur_y += tile_h + 10

            # Draw flowers
            if hand.flowers:
                flower_label = self.font.render("花牌:", True, WHITE)
                self.screen.blit(flower_label, (cx - 420, cur_y))
                cur_y += 25
                x = start_x
                for tile in hand.flowers:
                    self._draw_mini_tile(x, cur_y, tile_w, tile_h, tile, face_up=True)
                    x += tile_w + gap
                cur_y += tile_h + 10

        # Fan details
        if fan_result:
            y_pos = max(cur_y, 460)
            for fan_name, fan_value in fan_result.fans:
                text = f"{fan_name}  {fan_value}番"
                surf = self.font.render(text, True, WHITE)
                self.screen.blit(surf, (cx - 150, y_pos))
                y_pos += 32

            total_surf = self.big_font.render(
                f"总计: {fan_result.total_fan}番  {fan_result.score}分", True, GOLD
            )
            total_rect = total_surf.get_rect(center=(cx, y_pos + 25))
            self.screen.blit(total_surf, total_rect)

        prompt = self.font.render("点击任意处或按回车继续", True, WHITE)
        prompt_rect = prompt.get_rect(center=(cx, SCREEN_HEIGHT - 80))
        self.screen.blit(prompt, prompt_rect)

    def _draw_mini_tile(self, x: int, y: int, w: int, h: int,
                         tile: Tile, face_up: bool = True) -> None:
        """Draw a small tile for settlement display"""
        if face_up:
            # Tile background
            pygame.draw.rect(self.screen, (240, 235, 220),
                             (x, y, w, h), border_radius=4)
            pygame.draw.rect(self.screen, (180, 170, 150),
                             (x, y, w, h), 1, border_radius=4)
            # Tile text
            char = tile.display_char
            suit = tile.display_suit
            color = TileRenderer._get_tile_color(tile)
            char_surf = self.small_font.render(char, True, color)
            char_rect = char_surf.get_rect(centerx=x + w // 2, centery=y + h // 2 - 6)
            self.screen.blit(char_surf, char_rect)
            if suit:
                suit_surf = self.tiny_font.render(suit, True, color)
                suit_rect = suit_surf.get_rect(centerx=x + w // 2, centery=y + h // 2 + 14)
                self.screen.blit(suit_surf, suit_rect)
        else:
            pygame.draw.rect(self.screen, (60, 100, 160),
                             (x, y, w, h), border_radius=4)
            pygame.draw.rect(self.screen, (40, 70, 130),
                             (x, y, w, h), 1, border_radius=4)

    def draw_draw_result(self) -> None:
        """Draw draw (流局) result"""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))

        title_surf = self.title_font.render("流局", True, YELLOW)
        title_rect = title_surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 40))
        self.screen.blit(title_surf, title_rect)

        prompt = self.font.render("点击任意处或按回车继续", True, WHITE)
        prompt_rect = prompt.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40))
        self.screen.blit(prompt, prompt_rect)

    # ── Menu ───────────────────────────────────────────────────

    def draw_menu(self, is_dealer: bool = True, ai_mode: str = "offline") -> Dict:
        """Draw main menu - returns dict of button rects"""
        from llm_config import get_effective_config, load_config
        self.screen.fill(DARK_GREEN)
        btns = {}

        # Title
        title = self.title_font.render("国标麻将", True, GOLD)
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 90)))

        subtitle = self.small_font.render("Chinese National Standard Mahjong", True, GRAY)
        self.screen.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, 140)))

        # ── Row 1: Dealer selection ──
        y1 = 180
        label = self.font.render("做庄:", True, WHITE)
        self.screen.blit(label, (SCREEN_WIDTH // 2 - 170, y1))

        btn_dealer_on = pygame.Rect(SCREEN_WIDTH // 2 - 40, y1 - 4, 90, 36)
        on_color = (40, 130, 70) if is_dealer else (70, 70, 70)
        pygame.draw.rect(self.screen, on_color, btn_dealer_on, border_radius=6)
        pygame.draw.rect(self.screen, GOLD if is_dealer else GRAY, btn_dealer_on, 2, border_radius=6)
        self.screen.blit(self.font.render("做庄", True, WHITE),
                         self.font.render("做庄", True, WHITE).get_rect(center=btn_dealer_on.center))
        btns["dealer_on"] = btn_dealer_on

        btn_dealer_off = pygame.Rect(SCREEN_WIDTH // 2 + 70, y1 - 4, 90, 36)
        off_color = (130, 50, 50) if not is_dealer else (70, 70, 70)
        pygame.draw.rect(self.screen, off_color, btn_dealer_off, border_radius=6)
        pygame.draw.rect(self.screen, GOLD if not is_dealer else GRAY, btn_dealer_off, 2, border_radius=6)
        self.screen.blit(self.font.render("不做庄", True, WHITE),
                         self.font.render("不做庄", True, WHITE).get_rect(center=btn_dealer_off.center))
        btns["dealer_off"] = btn_dealer_off

        # ── Row 2: AI mode selection ──
        y2 = 240
        label2 = self.font.render("对手:", True, WHITE)
        self.screen.blit(label2, (SCREEN_WIDTH // 2 - 170, y2))

        btn_ai_offline = pygame.Rect(SCREEN_WIDTH // 2 - 40, y2 - 4, 90, 36)
        c1 = (40, 130, 70) if ai_mode == "offline" else (70, 70, 70)
        pygame.draw.rect(self.screen, c1, btn_ai_offline, border_radius=6)
        pygame.draw.rect(self.screen, GOLD if ai_mode == "offline" else GRAY, btn_ai_offline, 2, border_radius=6)
        self.screen.blit(self.font.render("离线AI", True, WHITE),
                         self.font.render("离线AI", True, WHITE).get_rect(center=btn_ai_offline.center))
        btns["ai_offline"] = btn_ai_offline

        btn_ai_llm = pygame.Rect(SCREEN_WIDTH // 2 + 70, y2 - 4, 120, 36)
        c2 = (60, 90, 150) if ai_mode == "llm" else (70, 70, 70)
        pygame.draw.rect(self.screen, c2, btn_ai_llm, border_radius=6)
        pygame.draw.rect(self.screen, GOLD if ai_mode == "llm" else GRAY, btn_ai_llm, 2, border_radius=6)
        self.screen.blit(self.font.render("大模型", True, WHITE),
                         self.font.render("大模型", True, WHITE).get_rect(center=btn_ai_llm.center))
        btns["ai_llm"] = btn_ai_llm

        # LLM settings button (only show when LLM mode)
        if ai_mode == "llm":
            cfg = get_effective_config(load_config())
            info = f"{cfg['name']} | {cfg['model']}"
            info_surf = self.small_font.render(info, True, GRAY)
            self.screen.blit(info_surf, (SCREEN_WIDTH // 2 - info_surf.get_width() // 2, y2 + 38))

            btn_settings = pygame.Rect(SCREEN_WIDTH // 2 + 200, y2 - 4, 80, 36)
            pygame.draw.rect(self.screen, (90, 70, 40), btn_settings, border_radius=6)
            pygame.draw.rect(self.screen, GOLD, btn_settings, 1, border_radius=6)
            self.screen.blit(self.small_font.render("设置", True, WHITE),
                             self.small_font.render("设置", True, WHITE).get_rect(center=btn_settings.center))
            btns["llm_settings"] = btn_settings

        # ── Row 3-4: Start buttons ──
        btn_4p = pygame.Rect(SCREEN_WIDTH // 2 - 150, 330, 300, 55)
        pygame.draw.rect(self.screen, (40, 110, 70), btn_4p, border_radius=10)
        pygame.draw.rect(self.screen, GOLD, btn_4p, 2, border_radius=10)
        self.screen.blit(self.big_font.render("四人麻将", True, WHITE),
                         self.big_font.render("四人麻将", True, WHITE).get_rect(center=btn_4p.center))
        hint4 = self.small_font.render("碰杠吃胡 | 经典玩法", True, GRAY)
        self.screen.blit(hint4, (SCREEN_WIDTH // 2 - hint4.get_width() // 2, 393))
        btns["start_4p"] = btn_4p

        btn_3p = pygame.Rect(SCREEN_WIDTH // 2 - 150, 420, 300, 55)
        pygame.draw.rect(self.screen, (60, 90, 130), btn_3p, border_radius=10)
        pygame.draw.rect(self.screen, GOLD, btn_3p, 2, border_radius=10)
        self.screen.blit(self.big_font.render("三人麻将", True, WHITE),
                         self.big_font.render("三人麻将", True, WHITE).get_rect(center=btn_3p.center))
        hint3 = self.small_font.render("碰杠胡 | 不允许吃", True, GRAY)
        self.screen.blit(hint3, (SCREEN_WIDTH // 2 - hint3.get_width() // 2, 483))
        btns["start_3p"] = btn_3p

        # Instructions
        instructions = [
            "点击手牌选中，再次点击出牌",
            "出现碰/杠/胡时点击对应按钮",
            "按 回车/空格 开始 | Esc 返回菜单",
            "8番起胡 | 国标规则",
        ]
        y = 530
        for line in instructions:
            surf = self.small_font.render(line, True, GRAY)
            self.screen.blit(surf, surf.get_rect(center=(SCREEN_WIDTH // 2, y)))
            y += 26

        return btns

    def draw_llm_config(self, config: dict, active_input: str, test_result: str,
                         show_api_key: bool = False) -> Dict:
        """Draw LLM configuration panel"""
        from llm_config import LLM_PRESETS, PRESET_KEYS
        self.screen.fill(DARK_GREEN)
        btns = {}

        cx = SCREEN_WIDTH // 2

        # Title
        title = self.big_font.render("大模型设置", True, GOLD)
        self.screen.blit(title, title.get_rect(center=(cx, 60)))

        # Provider selection
        y = 120
        label = self.font.render("模型提供商:", True, WHITE)
        self.screen.blit(label, (cx - 260, y))

        provider = config.get("provider", "deepseek")
        x_off = cx - 80
        for key in PRESET_KEYS:
            preset = LLM_PRESETS[key]
            btn_rect = pygame.Rect(x_off, y - 4, 100, 34)
            is_active = (provider == key)
            color = (40, 120, 70) if is_active else (60, 60, 60)
            pygame.draw.rect(self.screen, color, btn_rect, border_radius=6)
            pygame.draw.rect(self.screen, GOLD if is_active else GRAY, btn_rect, 2 if is_active else 1, border_radius=6)
            self.screen.blit(self.small_font.render(preset["name"], True, WHITE),
                             self.small_font.render(preset["name"], True, WHITE).get_rect(center=btn_rect.center))
            btns[f"provider_{key}"] = btn_rect
            x_off += 115

        # Input fields
        y = 200
        fields = [
            ("api_key", "API Key:", True),
            ("base_url", "Base URL:", False),
            ("model", "模型名称:", False),
        ]
        for field_key, label_text, is_secret in fields:
            label = self.font.render(label_text, True, WHITE)
            self.screen.blit(label, (cx - 260, y))

            input_rect = pygame.Rect(cx - 60, y - 4, 340, 34)
            is_active = (active_input == field_key)
            border_color = GOLD if is_active else GRAY
            pygame.draw.rect(self.screen, (30, 30, 30), input_rect, border_radius=4)
            pygame.draw.rect(self.screen, border_color, input_rect, 2, border_radius=4)

            value = config.get(field_key, "")
            if is_secret and value and not show_api_key:
                display = "*" * min(len(value), 28)
            else:
                display = value[-35:] if len(value) > 35 else value

            if is_active:
                display += "|"
            text_surf = self.small_font.render(display, True, WHITE)
            self.screen.blit(text_surf, (input_rect.x + 8, input_rect.y + 8))

            btns[f"input_{field_key}"] = input_rect

            # Show/hide toggle for API key
            if is_secret:
                toggle_rect = pygame.Rect(cx + 290, y - 4, 50, 34)
                toggle_color = (80, 80, 40) if show_api_key else (60, 60, 60)
                pygame.draw.rect(self.screen, toggle_color, toggle_rect, border_radius=4)
                pygame.draw.rect(self.screen, GRAY, toggle_rect, 1, border_radius=4)
                eye = "隐" if show_api_key else "显"
                self.screen.blit(self.small_font.render(eye, True, WHITE),
                                 self.small_font.render(eye, True, WHITE).get_rect(center=toggle_rect.center))
                btns["toggle_key"] = toggle_rect

            y += 55

        # Hint
        hint = self.small_font.render("点击输入框输入 | Cmd+V粘贴 | Tab切换 | Enter确认", True, GRAY)
        self.screen.blit(hint, hint.get_rect(center=(cx, y + 10)))

        # Test result
        if test_result:
            color = (100, 255, 100) if "成功" in test_result else (255, 100, 100)
            result_surf = self.font.render(test_result, True, color)
            self.screen.blit(result_surf, result_surf.get_rect(center=(cx, y + 50)))

        # Buttons
        btn_y = y + 90

        # Test connection
        test_btn = pygame.Rect(cx - 200, btn_y, 120, 40)
        pygame.draw.rect(self.screen, (60, 90, 130), test_btn, border_radius=8)
        pygame.draw.rect(self.screen, WHITE, test_btn, 1, border_radius=8)
        self.screen.blit(self.font.render("测试连接", True, WHITE),
                         self.font.render("测试连接", True, WHITE).get_rect(center=test_btn.center))
        btns["test_btn"] = test_btn

        # Save
        save_btn = pygame.Rect(cx - 50, btn_y, 120, 40)
        pygame.draw.rect(self.screen, (40, 120, 60), save_btn, border_radius=8)
        pygame.draw.rect(self.screen, WHITE, save_btn, 1, border_radius=8)
        self.screen.blit(self.font.render("保存", True, WHITE),
                         self.font.render("保存", True, WHITE).get_rect(center=save_btn.center))
        btns["save_btn"] = save_btn

        # Back
        back_btn = pygame.Rect(cx + 100, btn_y, 120, 40)
        pygame.draw.rect(self.screen, (100, 60, 60), back_btn, border_radius=8)
        pygame.draw.rect(self.screen, WHITE, back_btn, 1, border_radius=8)
        self.screen.blit(self.font.render("返回", True, WHITE),
                         self.font.render("返回", True, WHITE).get_rect(center=back_btn.center))
        btns["back_btn"] = back_btn

        return btns

    # ── Hit testing ────────────────────────────────────────────

    def get_tile_at_pos(self, pos: Tuple[int, int]) -> Optional[Tile]:
        """Get the tile at mouse position"""
        for rect, tile in self.tile_rects:
            if rect.collidepoint(pos):
                return tile
        return None

    def get_button_at_pos(self, pos: Tuple[int, int]) -> Optional[Dict]:
        """Get the action button at mouse position"""
        for button in self.buttons:
            if button["rect"].collidepoint(pos):
                return button
        return None
