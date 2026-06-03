"""AI player logic for Mahjong"""

from tiles import Tile, TileType, SUIT_TILES
from hand import Hand, Meld
from player import Player
from action import Action
from typing import List, Optional, Dict
from collections import Counter
import random


class AIPlayer(Player):
    def __init__(self, player_id: int, name: str = "", difficulty: str = "medium"):
        ai_names = ["东家", "南家", "西家", "北家"]
        super().__init__(player_id, name or ai_names[player_id % 4], is_human=False)
        self.difficulty = difficulty

    def choose_action(self, actions: List[Action], context: dict = None) -> Action:
        """AI chooses the best action from available actions"""
        if not actions:
            return Action(Action.PASS, player_id=self.player_id)

        # Always win if possible
        win_actions = [a for a in actions if a.action_type == Action.WIN]
        if win_actions:
            return win_actions[0]

        # Always kong if possible
        kong_actions = [a for a in actions if a.action_type == Action.KONG]
        if kong_actions:
            return kong_actions[0]

        # Pong with high value tiles or if close to winning
        pong_actions = [a for a in actions if a.action_type == Action.PONG]
        if pong_actions:
            for action in pong_actions:
                tile = action.tiles[0]
                if self._should_pong(tile):
                    return action

        # Chi if it helps the hand
        chi_actions = [a for a in actions if a.action_type == Action.CHI]
        if chi_actions:
            best_chi = self._best_chi(chi_actions)
            if best_chi:
                return best_chi

        return Action(Action.PASS, player_id=self.player_id)

    def choose_discard(self) -> Optional[Tile]:
        """AI chooses which tile to discard"""
        tiles = self.hand.closed_tiles
        if not tiles:
            return None

        # Score each tile for discard priority (lower = more likely to discard)
        scored = [(tile, self._tile_discard_score(tile)) for tile in tiles]
        scored.sort(key=lambda x: x[1])

        # Add some randomness based on difficulty
        if self.difficulty == "easy":
            return random.choice(tiles)
        elif self.difficulty == "medium":
            # Pick from bottom 3
            candidates = scored[:min(3, len(scored))]
            return random.choice(candidates)[0]
        else:  # hard
            return scored[0][0]

    def _should_pong(self, tile: Tile) -> bool:
        """Decide whether to pong a tile"""
        # Always pong dragons and own wind
        if tile.is_dragon:
            return True
        if tile.is_wind and tile.value == self.player_id:
            return True

        # Pong if hand is close to winning
        if self.hand.is_waiting():
            return True

        # Pong suit tiles in a suit we have many of
        if tile.is_suit:
            suit_count = sum(1 for t in self.hand.tiles if t.tile_type == tile.tile_type)
            if suit_count >= 5:
                return True

        # Random factor
        return random.random() < 0.4

    def _best_chi(self, chi_actions: List[Action]) -> Optional[Action]:
        """Choose the best chi option"""
        if not chi_actions:
            return None

        # Prefer chi that fits our main suit
        best = None
        best_score = -1

        for action in chi_actions:
            score = 0
            for tile in action.tiles:
                # Prefer tiles in our dominant suit
                suit_count = sum(1 for t in self.hand.tiles if t.tile_type == tile.tile_type)
                score += suit_count

            if score > best_score:
                best_score = score
                best = action

        # Don't always chi - only if it helps
        if best and random.random() < 0.6:
            return best
        return None

    def _tile_discard_score(self, tile: Tile) -> float:
        """Score a tile for keeping (higher = keep). Lower = discard candidate."""
        score = 50.0

        # Pair bonus
        count = sum(1 for t in self.hand.tiles if t == tile)
        if count >= 2:
            score += 30
        if count >= 3:
            score += 20

        # Suit continuity bonus
        if tile.is_suit:
            # Adjacent tiles
            if tile.value > 1:
                prev = Tile(tile.tile_type, tile.value - 1)
                if self.hand.has_tile(prev):
                    score += 15
            if tile.value < 9:
                next_t = Tile(tile.tile_type, tile.value + 1)
                if self.hand.has_tile(next_t):
                    score += 15
            # Skip one (嵌张)
            if tile.value > 2:
                prev2 = Tile(tile.tile_type, tile.value - 2)
                if self.hand.has_tile(prev2):
                    score += 8
            if tile.value < 8:
                next2 = Tile(tile.tile_type, tile.value + 2)
                if self.hand.has_tile(next2):
                    score += 8

            # Middle tiles more valuable
            score += (4 - abs(tile.value - 5)) * 2

        # Honor tiles - value depends on context
        if tile.is_dragon:
            score += 20
        if tile.is_wind:
            if tile.value == self.player_id:
                score += 15
            else:
                score -= 5

        # Isolated tile penalty
        if tile.is_suit:
            has_adjacent = False
            if tile.value > 1 and self.hand.has_tile(Tile(tile.tile_type, tile.value - 1)):
                has_adjacent = True
            if tile.value < 9 and self.hand.has_tile(Tile(tile.tile_type, tile.value + 1)):
                has_adjacent = True
            if not has_adjacent:
                score -= 20

        # Dominant suit bonus
        if tile.is_suit:
            suit_counts = Counter(t.tile_type for t in self.hand.tiles if t.is_suit)
            if suit_counts and tile.tile_type == suit_counts.most_common(1)[0][0]:
                score += 10

        return score
