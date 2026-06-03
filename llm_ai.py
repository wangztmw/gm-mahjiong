"""LLM-powered AI player for Mahjong"""

import requests
from tiles import Tile, TileType
from hand import Hand, Meld
from action import Action
from ai import AIPlayer
from llm_config import get_effective_config
from typing import List, Optional, Dict


WIND_NAMES = ["东", "南", "西", "北"]
MELD_NAMES = {"pung": "碰", "chow": "吃", "kong": "杠", "pair": "对"}
ACTION_NAMES = {
    Action.CHI: "吃", Action.PONG: "碰", Action.KONG: "明杠",
    Action.AN_KONG: "暗杠", Action.JIA_KONG: "加杠",
    Action.WIN: "胡", Action.PASS: "过",
}


def tile_to_str(tile: Tile) -> str:
    """Convert tile to human-readable string"""
    if tile.is_flower:
        return tile.display_char
    if tile.tile_type == TileType.FENG:
        return WIND_NAMES[tile.value] + "风"
    if tile.tile_type == TileType.JIAN:
        return ["中", "发", "白"][tile.value]
    return tile.display_char + tile.display_suit


def hand_to_str(hand: Hand) -> str:
    """Serialize hand tiles to string"""
    return " ".join(tile_to_str(t) for t in hand.closed_tiles)


def melds_to_str(melds: List[Meld]) -> str:
    """Serialize melds to string"""
    if not melds:
        return "无"
    parts = []
    for m in melds:
        name = MELD_NAMES.get(m.meld_type, m.meld_type)
        tiles_str = "".join(tile_to_str(t) for t in m.tiles[:3])
        parts.append(f"{name}({tiles_str})")
    return " ".join(parts)


def action_to_str(action: Action) -> str:
    """Convert action to display string"""
    name = ACTION_NAMES.get(action.action_type, action.action_type)
    if action.tiles:
        tiles_str = "".join(tile_to_str(t) for t in action.tiles[:3])
        return f"{name}({tiles_str})"
    return name


def parse_tile_from_str(text: str, hand: Hand) -> Optional[Tile]:
    """Try to match a tile name string to a tile in hand"""
    text = text.strip()
    for tile in hand.tiles:
        if tile_to_str(tile) == text:
            return tile
    # Fuzzy match: try without suit suffix
    for tile in hand.tiles:
        if tile.display_char in text and tile.display_suit in text:
            return tile
    return None


class LLMAIPlayer(AIPlayer):
    """AI player powered by LLM API (OpenAI-compatible)"""

    def __init__(self, player_id: int, name: str = "", llm_config: Optional[Dict] = None):
        super().__init__(player_id, name)
        self.llm_config = llm_config or {}
        self._round_mgr = None  # set by game

    def set_round_mgr(self, round_mgr) -> None:
        """Inject round manager for game state access"""
        self._round_mgr = round_mgr

    def _call_llm(self, prompt: str) -> Optional[str]:
        """Call LLM API and return response text"""
        config = get_effective_config(self.llm_config)
        if not config["api_key"] or not config["base_url"]:
            return None

        try:
            url = f"{config['base_url'].rstrip('/')}/chat/completions"
            resp = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {config['api_key']}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": config["model"],
                    "messages": [
                        {"role": "system", "content": "你是一个国标麻将AI玩家，根据牌面做出最优决策。只回复操作名称或牌名，不要解释。"},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": 50,
                    "temperature": 0.7,
                },
                timeout=15,
            )
            if resp.status_code == 200:
                data = resp.json()
                return data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            return None
        except Exception:
            return None

    def _build_game_state_str(self) -> str:
        """Build game state description string"""
        if not self._round_mgr:
            return ""
        lines = []
        lines.append(f"场风: {WIND_NAMES[self._round_mgr.round_wind]}")
        lines.append(f"你的门风: {WIND_NAMES[self._round_mgr.seat_winds[self.player_id]]}")
        lines.append(f"余牌: {self._round_mgr.wall.remaining}张")
        # Discard piles of other players
        for pid in range(self._round_mgr.num_players):
            if pid == self.player_id:
                continue
            discards_str = " ".join(tile_to_str(t) for t in self._round_mgr.discards[pid])
            lines.append(f"玩家{pid}弃牌: {discards_str or '无'}")
        return "\n".join(lines)

    def choose_action(self, actions: List[Action], context: dict = None) -> Action:
        """Choose action via LLM, fallback to greedy"""
        if not actions:
            return Action(Action.PASS, player_id=self.player_id)

        # Always win if possible
        win_actions = [a for a in actions if a.action_type == Action.WIN]
        if win_actions:
            return win_actions[0]

        # Build prompt
        lines = [
            "你的手牌: " + hand_to_str(self.hand),
            "你的副露: " + melds_to_str(self.hand.melds),
            self._build_game_state_str(),
        ]

        # Add context about what triggered this action
        if context:
            if "drawn_tile" in context:
                lines.append(f"刚摸到: {tile_to_str(context['drawn_tile'])}")
            if "discarded_tile" in context:
                lines.append(f"别人打出了: {tile_to_str(context['discarded_tile'])}")

        # List available actions
        action_strs = [action_to_str(a) for a in actions]
        lines.append(f"可选操作: {' / '.join(action_strs)}")
        lines.append('请只回复操作名称，如"碰"或"过"。')

        prompt = "\n".join(lines)
        response = self._call_llm(prompt)

        if response:
            # Parse response
            response = response.strip()
            for action in actions:
                action_name = ACTION_NAMES.get(action.action_type, action.action_type)
                if action_name in response:
                    return action

        # Fallback to greedy algorithm
        return super().choose_action(actions, context)

    def choose_discard(self) -> Optional[Tile]:
        """Choose discard tile via LLM, fallback to greedy"""
        lines = [
            "你的手牌: " + hand_to_str(self.hand),
            "你的副露: " + melds_to_str(self.hand.melds),
            self._build_game_state_str(),
        ]
        if self.hand.is_waiting():
            waiting = self.hand.get_waiting_tiles()
            waiting_str = " ".join(tile_to_str(t) for t in waiting)
            lines.append(f"听牌: {waiting_str}")

        lines.append('请选择出牌，只回复牌名，如"三条"或"东风"。')

        prompt = "\n".join(lines)
        response = self._call_llm(prompt)

        if response:
            tile = parse_tile_from_str(response, self.hand)
            if tile:
                return tile

        # Fallback to greedy algorithm
        return super().choose_discard()
