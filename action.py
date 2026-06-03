"""Action detection (chi, pong, kong, win) for Mahjong"""

from tiles import Tile, TileType, SUIT_TILES
from hand import Hand, Meld
from typing import List, Optional, Dict, Tuple


class Action:
    CHI = "chi"
    PONG = "pong"
    KONG = "kong"         # 明杠 (exposed kong from discard)
    AN_KONG = "an_kong"   # 暗杠 (concealed kong from hand)
    JIA_KONG = "jia_kong" # 加杠 (added kong to existing pong)
    WIN = "win"
    PASS = "pass"

    def __init__(self, action_type: str, tiles: List[Tile] = None,
                 player_id: int = -1, priority: int = 0):
        self.action_type = action_type
        self.tiles = tiles or []
        self.player_id = player_id
        self.priority = priority

    def __repr__(self):
        names = {
            "chi": "吃", "pong": "碰", "kong": "明杠",
            "an_kong": "暗杠", "jia_kong": "加杠",
            "win": "胡", "pass": "过"
        }
        tile_str = "".join(str(t) for t in self.tiles) if self.tiles else ""
        return f"{names.get(self.action_type, '?')}{tile_str}"


# Priority: win > kong > pong > chi
PRIORITY = {
    Action.WIN: 100,
    Action.KONG: 50,
    Action.PONG: 40,
    Action.CHI: 30,
    Action.AN_KONG: 20,
    Action.JIA_KONG: 20,
}


def check_actions(hand: Hand, discarded_tile: Tile, player_id: int,
                  is_self_draw: bool = False, is_first_turn: bool = False,
                  allow_chi: bool = True) -> List[Action]:
    """Check all possible actions for a player given a discarded tile"""
    actions = []

    # Win check
    hand.tiles.append(discarded_tile)
    if hand.can_win():
        actions.append(Action(Action.WIN, [discarded_tile], player_id, PRIORITY[Action.WIN]))
    hand.tiles.pop()

    if is_self_draw:
        # Self-draw actions (暗杠, 加杠, 自摸)
        for an_kong in _find_concealed_kongs(hand, player_id):
            actions.append(an_kong)
        for jia_kong in _find_added_kongs(hand, player_id):
            actions.append(jia_kong)
        hand.tiles.append(discarded_tile)
        if hand.can_win():
            actions.append(Action(Action.WIN, [discarded_tile], player_id, PRIORITY[Action.WIN]))
        hand.tiles.pop()
    else:
        # Other player's discard actions
        # Pong
        if _can_pong(hand, discarded_tile):
            actions.append(Action(Action.PONG, [discarded_tile] * 3, player_id, PRIORITY[Action.PONG]))

        # Kong (明杠)
        if _can_kong(hand, discarded_tile):
            actions.append(Action(Action.KONG, [discarded_tile] * 4, player_id, PRIORITY[Action.KONG]))

        # Chi (only in 4-player mode)
        if allow_chi:
            chi_options = _find_chi_options(hand, discarded_tile, player_id)
            actions.extend(chi_options)

    return actions


def check_self_draw_actions(hand: Hand, drawn_tile: Tile, player_id: int) -> List[Action]:
    """Check actions after drawing a tile"""
    actions = []

    # Win (自摸)
    if hand.can_win():
        actions.append(Action(Action.WIN, [drawn_tile], player_id, PRIORITY[Action.WIN]))

    # Concealed kong (暗杠)
    counter = hand.tile_counter()
    for code, count in counter.items():
        if count == 4:
            parts = code.split("_")
            if len(parts) == 2:
                tile = Tile(parts[0], int(parts[1]))
                actions.append(Action(Action.AN_KONG, [tile] * 4, player_id, PRIORITY[Action.AN_KONG]))

    # Added kong (加杠)
    for meld in hand.melds:
        if meld.meld_type == Meld.PUNG and len(meld.tiles) == 3:
            meld_tile = meld.tiles[0]
            if hand.has_tile(meld_tile):
                actions.append(Action(Action.JIA_KONG, [meld_tile], player_id, PRIORITY[Action.JIA_KONG]))

    return actions


def _can_pong(hand: Hand, tile: Tile) -> bool:
    count = sum(1 for t in hand.tiles if t == tile)
    return count >= 2


def _can_kong(hand: Hand, tile: Tile) -> bool:
    count = sum(1 for t in hand.tiles if t == tile)
    return count >= 3


def _find_chi_options(hand: Hand, tile: Tile, player_id: int) -> List[Action]:
    """Find possible chi (吃) combinations"""
    if not tile.is_suit:
        return []

    options = []
    tile_type = tile.tile_type
    value = tile.value

    # Case 1: tile is first of sequence (1,2,3)
    if value <= 7:
        t2 = Tile(tile_type, value + 1)
        t3 = Tile(tile_type, value + 2)
        if hand.has_tile(t2) and hand.has_tile(t3):
            options.append(Action(Action.CHI, [tile, t2, t3], player_id, PRIORITY[Action.CHI]))

    # Case 2: tile is middle of sequence (1,2,3)
    if 2 <= value <= 8:
        t1 = Tile(tile_type, value - 1)
        t3 = Tile(tile_type, value + 1)
        if hand.has_tile(t1) and hand.has_tile(t3):
            options.append(Action(Action.CHI, [t1, tile, t3], player_id, PRIORITY[Action.CHI]))

    # Case 3: tile is last of sequence (1,2,3)
    if value >= 3:
        t1 = Tile(tile_type, value - 2)
        t2 = Tile(tile_type, value - 1)
        if hand.has_tile(t1) and hand.has_tile(t2):
            options.append(Action(Action.CHI, [t1, t2, tile], player_id, PRIORITY[Action.CHI]))

    return options


def _find_concealed_kongs(hand: Hand, player_id: int) -> List[Action]:
    """Find concealed kong (暗杠) options"""
    actions = []
    counter = hand.tile_counter()
    for code, count in counter.items():
        if count == 4:
            parts = code.split("_")
            if len(parts) == 2:
                tile = Tile(parts[0], int(parts[1]))
                actions.append(Action(Action.AN_KONG, [tile] * 4, player_id, PRIORITY[Action.AN_KONG]))
    return actions


def _find_added_kongs(hand: Hand, player_id: int) -> List[Action]:
    """Find added kong (加杠) options"""
    actions = []
    for meld in hand.melds:
        if meld.meld_type == Meld.PUNG and len(meld.tiles) == 3:
            meld_tile = meld.tiles[0]
            if hand.has_tile(meld_tile):
                actions.append(Action(Action.JIA_KONG, [meld_tile], player_id, PRIORITY[Action.JIA_KONG]))
    return actions


def resolve_conflicts(all_actions: Dict[int, List[Action]]) -> Optional[Tuple[int, Action]]:
    """Resolve action conflicts among multiple players. Returns (player_id, action) or None."""
    best_priority = -1
    best_player = -1
    best_action = None

    for player_id, actions in all_actions.items():
        for action in actions:
            if action.priority > best_priority:
                best_priority = action.priority
                best_player = player_id
                best_action = action

    if best_action and best_action.action_type != Action.PASS:
        return (best_player, best_action)
    return None
