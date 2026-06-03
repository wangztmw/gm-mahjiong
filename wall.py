"""Wall management for Mahjong"""

import random
from typing import List, Dict, Optional
from tiles import Tile, TileType, SUIT_TILES, create_full_wall, FLOWER_NAMES
from hand import Hand, Meld


class Wall:
    def __init__(self):
        self.tiles: List[Tile] = []
        self.dora_index: int = 0
        self.deal_index: int = 0

    def shuffle(self) -> None:
        random.shuffle(self.tiles)
        self.deal_index = 0

    def build(self) -> None:
        self.tiles = create_full_wall()
        self.shuffle()

    def deal(self, count: int = 1) -> List[Tile]:
        dealt = []
        for _ in range(count):
            if self.deal_index < len(self.tiles):
                dealt.append(self.tiles[self.deal_index])
                self.deal_index += 1
        return dealt

    def draw(self) -> Optional[Tile]:
        if self.deal_index < len(self.tiles):
            tile = self.tiles[self.deal_index]
            self.deal_index += 1
            return tile
        return None

    @property
    def remaining(self) -> int:
        return len(self.tiles) - self.deal_index

    @property
    def is_empty(self) -> bool:
        return self.remaining <= 0

    def set_dora_index(self, index: int) -> None:
        self.dora_index = index

    @property
    def dora_tile(self) -> Optional[Tile]:
        if self.dora_index < len(self.tiles):
            return self.tiles[self.dora_index]
        return None


class RoundManager:
    """Manages a single round of Mahjong"""

    def __init__(self):
        self.wall = Wall()
        self.num_players: int = 4
        self.hands: List[Hand] = [Hand() for _ in range(4)]
        self.discards: List[List[Tile]] = [[] for _ in range(4)]
        self.current_player: int = 0
        self.dealer: int = 0
        self.turn_count: int = 0
        self.round_wind: int = 0  # 东=0
        self.seat_winds: List[int] = [0, 1, 2, 3]
        self.kong_count: int = 0
        self.last_discard: Optional[Tile] = None
        self.last_discard_player: int = -1
        self.is_draw: bool = False  # 流局

    def start_round(self, dealer: int = 0, round_wind: int = 0, num_players: int = 4) -> None:
        """Start a new round"""
        self.num_players = num_players
        self.wall.build()
        self.dealer = dealer
        self.current_player = dealer
        self.round_wind = round_wind
        self.turn_count = 0
        self.kong_count = 0
        self.last_discard = None
        self.last_discard_player = -1
        self.is_draw = False

        # Reset hands and discards
        self.hands = [Hand() for _ in range(num_players)]
        self.discards = [[] for _ in range(num_players)]
        self.seat_winds = list(range(num_players))

        # Set seat winds based on dealer
        for i in range(num_players):
            self.seat_winds[i] = (i - dealer) % num_players

        # Deal tiles
        for i in range(num_players):
            player = (dealer + i) % num_players
            tiles = self.wall.deal(13)
            for tile in tiles:
                self.hands[player].add_tile(tile)

        # Extract flowers and compensate
        for i in range(num_players):
            self._compensate_flowers(i)

        # Dealer gets one extra tile
        dealer_tile = self.wall.draw()
        if dealer_tile:
            self.hands[dealer].add_tile(dealer_tile)
            if dealer_tile.is_flower:
                self.hands[dealer].flowers.append(dealer_tile)
                self.hands[dealer].remove_tile(dealer_tile)
                self._compensate_flowers(dealer)

    def _compensate_flowers(self, player_id: int) -> None:
        """Extract flower tiles and draw compensation"""
        hand = self.hands[player_id]
        changed = True
        while changed:
            changed = False
            for tile in hand.tiles[:]:
                if tile.is_flower:
                    hand.tiles.remove(tile)
                    hand.flowers.append(tile)
                    # Draw compensation tile
                    new_tile = self.wall.draw()
                    if new_tile:
                        hand.add_tile(new_tile)
                        if new_tile.is_flower:
                            changed = True
                    changed = True
                    break

    def draw_tile(self, player_id: int) -> Optional[Tile]:
        """Player draws a tile from the wall"""
        tile = self.wall.draw()
        if tile:
            self.hands[player_id].add_tile(tile)
            if tile.is_flower:
                self.hands[player_id].flowers.append(tile)
                self.hands[player_id].remove_tile(tile)
                self._compensate_flowers(player_id)
                # Draw the actual (non-flower) tile
                tile = self._draw_non_flower(player_id)
        return tile

    def _draw_non_flower(self, player_id: int) -> Optional[Tile]:
        """Draw a non-flower tile, compensating for any flowers drawn"""
        while True:
            tile = self.wall.draw()
            if tile is None:
                return None
            self.hands[player_id].add_tile(tile)
            if tile.is_flower:
                self.hands[player_id].flowers.append(tile)
                self.hands[player_id].remove_tile(tile)
                self._compensate_flowers(player_id)
                continue
            return tile

    def discard_tile(self, player_id: int, tile: Tile) -> None:
        """Player discards a tile"""
        self.hands[player_id].remove_tile(tile)
        self.discards[player_id].append(tile)
        self.last_discard = tile
        self.last_discard_player = player_id
        self.turn_count += 1

    def do_pong(self, player_id: int, tile: Tile) -> None:
        """Execute pong action"""
        hand = self.hands[player_id]
        # Remove 2 tiles from hand
        removed = 0
        for t in hand.tiles[:]:
            if t == tile and removed < 2:
                hand.tiles.remove(t)
                removed += 1
        # Add meld
        hand.melds.append(Meld(Meld.PUNG, [tile] * 3))
        # Remove from previous player's discards
        if self.discards[self.last_discard_player] and \
           self.discards[self.last_discard_player][-1] == tile:
            self.discards[self.last_discard_player].pop()
        self.current_player = player_id

    def do_chi(self, player_id: int, tiles: List[Tile]) -> None:
        """Execute chi action"""
        hand = self.hands[player_id]
        discarded = self.last_discard
        # Remove matching tiles from hand
        for t in tiles[:]:
            if t != discarded:
                for ht in hand.tiles[:]:
                    if ht == t:
                        hand.tiles.remove(ht)
                        break
        hand.melds.append(Meld(Meld.CHOW, tiles))
        if self.discards[self.last_discard_player] and \
           self.discards[self.last_discard_player][-1] == discarded:
            self.discards[self.last_discard_player].pop()
        self.current_player = player_id

    def do_kong(self, player_id: int, tile: Tile, kong_type: str = "kong") -> None:
        """Execute kong action"""
        hand = self.hands[player_id]
        if kong_type == "kong":  # 明杠
            removed = 0
            for t in hand.tiles[:]:
                if t == tile and removed < 3:
                    hand.tiles.remove(t)
                    removed += 1
            hand.melds.append(Meld(Meld.KONG, [tile] * 4))
            if self.discards[self.last_discard_player] and \
               self.discards[self.last_discard_player][-1] == tile:
                self.discards[self.last_discard_player].pop()
        elif kong_type == "an_kong":  # 暗杠
            for t in hand.tiles[:]:
                if t == tile:
                    hand.tiles.remove(t)
            hand.melds.append(Meld(Meld.KONG, [tile] * 4))
        elif kong_type == "jia_kong":  # 加杠
            hand.remove_tile(tile)
            for meld in hand.melds:
                if meld.meld_type == Meld.PUNG and meld.tiles[0] == tile:
                    meld.meld_type = Meld.KONG
                    meld.tiles.append(tile)
                    break

        self.kong_count += 1
        self.current_player = player_id
        # After kong, draw a compensation tile
        comp = self.wall.draw()
        if comp:
            hand.add_tile(comp)
            if comp.is_flower:
                hand.flowers.append(comp)
                hand.remove_tile(comp)
                self._compensate_flowers(player_id)

    def next_player(self) -> int:
        self.current_player = (self.current_player + 1) % self.num_players
        return self.current_player

    def is_round_over(self) -> bool:
        return self.wall.is_empty or self.wall.remaining <= 0
