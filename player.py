"""Player base class and human player for Mahjong"""

from tiles import Tile
from hand import Hand
from action import Action
from typing import List, Optional


class Player:
    def __init__(self, player_id: int, name: str = "", is_human: bool = False):
        self.player_id = player_id
        self.name = name or f"Player {player_id}"
        self.is_human = is_human
        self.score: int = 0
        self.is_dealer: bool = False
        self.hand: Hand = Hand()

    def reset_hand(self) -> None:
        self.hand = Hand()

    def draw(self, tile: Tile) -> None:
        self.hand.add_tile(tile)

    def discard(self, tile: Tile) -> bool:
        return self.hand.remove_tile(tile)

    def get_available_actions(self, discarded_tile: Tile, is_self_draw: bool = False) -> List[Action]:
        from action import check_actions, check_self_draw_actions
        if is_self_draw:
            return check_self_draw_actions(self.hand, discarded_tile, self.player_id)
        else:
            return check_actions(self.hand, discarded_tile, self.player_id, is_self_draw)

    def choose_action(self, actions: List[Action], context: dict = None) -> Action:
        """Override in subclasses"""
        if not actions:
            return Action(Action.PASS, player_id=self.player_id)
        return actions[0]

    def choose_discard(self) -> Optional[Tile]:
        """Override in subclasses"""
        tiles = self.hand.closed_tiles
        if tiles:
            return tiles[-1]
        return None

    def __repr__(self):
        return f"{self.name}(ID={self.player_id})"


class HumanPlayer(Player):
    def __init__(self, player_id: int, name: str = "你"):
        super().__init__(player_id, name, is_human=True)
        self.selected_tile: Optional[Tile] = None
        self.chosen_action: Optional[Action] = None

    def choose_action(self, actions: List[Action], context: dict = None) -> Action:
        # Handled by UI - this is called when the UI submits the action
        if self.chosen_action:
            action = self.chosen_action
            self.chosen_action = None
            return action
        return Action(Action.PASS, player_id=self.player_id)

    def choose_discard(self) -> Optional[Tile]:
        if self.selected_tile:
            tile = self.selected_tile
            self.selected_tile = None
            return tile
        return None
