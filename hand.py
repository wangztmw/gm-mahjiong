"""Hand management, meld decomposition, and win detection for Mahjong"""

from tiles import Tile, TileType, SUIT_TILES, get_tile
from typing import List, Optional, Tuple, Dict
from collections import Counter


class Meld:
    """A meld (面子) - pung, chow, or pair"""
    PUNG = "pung"
    CHOW = "chow"
    PAIR = "pair"
    KONG = "kong"

    def __init__(self, meld_type: str, tiles: List[Tile]):
        self.meld_type = meld_type
        self.tiles = tiles

    def __repr__(self):
        names = {"pung": "碰", "chow": "吃", "pair": "对", "kong": "杠"}
        return f"{names.get(self.meld_type, '?')}({''.join(str(t) for t in self.tiles)})"


class Hand:
    def __init__(self):
        self.tiles: List[Tile] = []
        self.melds: List[Meld] = []      # exposed melds (碰杠吃)
        self.flowers: List[Tile] = []     # flower tiles

    @property
    def closed_tiles(self) -> List[Tile]:
        return sorted(self.tiles, key=lambda t: t.sort_key)

    @property
    def tile_count(self) -> int:
        return len(self.tiles)

    def add_tile(self, tile: Tile) -> None:
        self.tiles.append(tile)

    def remove_tile(self, tile: Tile) -> bool:
        for i, t in enumerate(self.tiles):
            if t == tile:
                self.tiles.pop(i)
                return True
        return False

    def has_tile(self, tile: Tile) -> bool:
        return any(t == tile for t in self.tiles)

    def tile_counter(self) -> Counter:
        return Counter(t.code for t in self.tiles)

    def is_waiting(self) -> bool:
        """Check if hand is in waiting (听牌) state - 3 tiles + melds = ready to win"""
        return self.can_win(need_pair=True)

    def can_win(self, need_pair: bool = True) -> bool:
        """Check if the hand can form a winning pattern"""
        if self.flowers:
            pass
        tiles = self.tiles[:]
        meld_count = len(self.melds)
        needed_sets = 4 - meld_count
        return self._try_decompose(tiles, needed_sets, need_pair)

    def _try_decompose(self, tiles: List[Tile], sets_needed: int, need_pair: bool) -> bool:
        if not tiles:
            return sets_needed == 0 and not need_pair

        if len(tiles) % 3 != (2 if need_pair else 0):
            return False

        counter = Counter(t.code for t in tiles)
        return self._decompose_counter(counter, sets_needed, need_pair)

    def _decompose_counter(self, counter: Counter, sets_needed: int, need_pair: bool) -> bool:
        if not counter:
            return sets_needed == 0 and not need_pair

        if sets_needed < 0:
            return False

        # Try extracting a pair first if needed
        if need_pair:
            for code in list(counter.keys()):
                if counter[code] >= 2:
                    new_counter = Counter(counter)
                    new_counter[code] -= 2
                    if new_counter[code] == 0:
                        del new_counter[code]
                    if self._decompose_counter(new_counter, sets_needed, False):
                        return True

        # Try extracting a pung
        for code in list(counter.keys()):
            if counter[code] >= 3:
                new_counter = Counter(counter)
                new_counter[code] -= 3
                if new_counter[code] == 0:
                    del new_counter[code]
                if self._decompose_counter(new_counter, sets_needed - 1, need_pair):
                    return True

        # Try extracting a chow (only for suit tiles)
        for code in list(counter.keys()):
            tile = self._code_to_tile(code)
            if tile and tile.is_suit and tile.value <= 7:
                code2 = f"{tile.tile_type}_{tile.value + 1}"
                code3 = f"{tile.tile_type}_{tile.value + 2}"
                if code2 in counter and code3 in counter:
                    new_counter = Counter(counter)
                    new_counter[code] -= 1
                    new_counter[code2] -= 1
                    new_counter[code3] -= 1
                    for c in [code, code2, code3]:
                        if new_counter[c] == 0:
                            del new_counter[c]
                    if self._decompose_counter(new_counter, sets_needed - 1, need_pair):
                        return True

        return False

    def get_waiting_tiles(self) -> List[Tile]:
        """Get list of tiles that would complete the hand"""
        waiting = []
        # Check all possible tiles
        for tile_type in SUIT_TILES:
            for value in range(1, 10):
                tile = get_tile(tile_type, value)
                self.tiles.append(tile)
                if self.can_win():
                    waiting.append(tile)
                self.tiles.pop()
        for value in range(4):
            tile = get_tile(TileType.FENG, value)
            self.tiles.append(tile)
            if self.can_win():
                waiting.append(tile)
            self.tiles.pop()
        for value in range(3):
            tile = get_tile(TileType.JIAN, value)
            self.tiles.append(tile)
            if self.can_win():
                waiting.append(tile)
            self.tiles.pop()
        return waiting

    def get_all_decompositions(self) -> List[List[Meld]]:
        """Get all possible decompositions of the hand for fan calculation"""
        results = []
        counter = Counter(t.code for t in self.tiles)
        meld_count = len(self.melds)
        needed_sets = 4 - meld_count
        self._find_decompositions(counter, needed_sets, [], results)
        return results

    def _find_decompositions(self, counter: Counter, sets_needed: int,
                              current: List[Meld], results: List) -> None:
        if not counter:
            if sets_needed == 0:
                results.append(current[:])
            return

        if sets_needed < 0:
            return

        # Try pair
        for code in list(counter.keys()):
            if counter[code] >= 2:
                tile = self._code_to_tile(code)
                if tile:
                    new_counter = Counter(counter)
                    new_counter[code] -= 2
                    if new_counter[code] == 0:
                        del new_counter[code]
                    meld = Meld(Meld.PAIR, [tile, tile])
                    current.append(meld)
                    self._find_decompositions_no_pair(new_counter, sets_needed, current, results)
                    current.pop()
            break  # Only try pair with first available

    def _find_decompositions_no_pair(self, counter: Counter, sets_needed: int,
                                      current: List[Meld], results: List) -> None:
        if not counter:
            if sets_needed == 0:
                results.append(current[:])
            return

        if sets_needed < 0:
            return

        # Get first tile
        first_code = min(counter.keys())
        tile = self._code_to_tile(first_code)

        # Try pung
        if counter[first_code] >= 3:
            new_counter = Counter(counter)
            new_counter[first_code] -= 3
            if new_counter[first_code] == 0:
                del new_counter[first_code]
            meld = Meld(Meld.PUNG, [tile, tile, tile])
            current.append(meld)
            self._find_decompositions_no_pair(new_counter, sets_needed - 1, current, results)
            current.pop()

        # Try chow
        if tile and tile.is_suit and tile.value <= 7:
            code2 = f"{tile.tile_type}_{tile.value + 1}"
            code3 = f"{tile.tile_type}_{tile.value + 2}"
            if code2 in counter and code3 in counter:
                new_counter = Counter(counter)
                new_counter[first_code] -= 1
                new_counter[code2] -= 1
                new_counter[code3] -= 1
                for c in [first_code, code2, code3]:
                    if new_counter[c] == 0:
                        del new_counter[c]
                t2 = self._code_to_tile(code2)
                t3 = self._code_to_tile(code3)
                if tile and t2 and t3:
                    meld = Meld(Meld.CHOW, [tile, t2, t3])
                    current.append(meld)
                    self._find_decompositions_no_pair(new_counter, sets_needed - 1, current, results)
                    current.pop()

    @staticmethod
    def _code_to_tile(code: str) -> Optional[Tile]:
        parts = code.split("_")
        if len(parts) == 2:
            return Tile(parts[0], int(parts[1]))
        return None

    def is_seven_pairs(self) -> bool:
        """Check for seven pairs (七对) - special winning pattern"""
        if len(self.melds) > 0:
            return False
        if len(self.tiles) != 14:
            return False
        counter = self.tile_counter()
        pairs = sum(1 for v in counter.values() if v >= 2)
        return pairs == 7

    def is_thirteen_orphans(self) -> bool:
        """Check for thirteen orphans (国士无双)"""
        if len(self.melds) > 0:
            return False
        if len(self.tiles) != 14:
            return False
        required = set()
        for tile_type in SUIT_TILES:
            required.add(f"{tile_type}_1")
            required.add(f"{tile_type}_9")
        for v in range(4):
            required.add(f"feng_{v}")
        for v in range(3):
            required.add(f"jian_{v}")

        codes = set(t.code for t in self.tiles)
        if not required.issubset(codes):
            return False
        # Must have exactly one pair from required tiles
        counter = self.tile_counter()
        pair_count = sum(1 for code in required if counter.get(code, 0) >= 2)
        return pair_count == 1

    def is_all_honors(self) -> bool:
        """Check if all tiles are honor tiles (字一色)"""
        return all(t.is_honor for t in self.tiles)

    def is_all_one_suit(self) -> bool:
        """Check if all tiles are one suit (清一色)"""
        suits = set(t.tile_type for t in self.tiles if t.is_suit)
        honor_count = sum(1 for t in self.tiles if t.is_honor)
        return len(suits) == 1 and honor_count == 0

    def is_nine_gates(self) -> bool:
        """Check for nine gates (九莲宝灯)"""
        if not self.is_all_one_suit():
            return False
        if len(self.melds) > 0:
            return False
        counter = self.tile_counter()
        suit = None
        for t in self.tiles:
            if t.is_suit:
                suit = t.tile_type
                break
        if not suit:
            return False
        # Must have 1,1,1,2,3,4,5,6,7,8,9,9,9 + one more
        pattern = {1: 3, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1, 8: 1, 9: 3}
        actual = Counter()
        for t in self.tiles:
            if t.tile_type == suit:
                actual[t.value] += 1
        # Check if actual >= pattern for all keys, and total is 14
        for val, count in pattern.items():
            if actual.get(val, 0) < count:
                return False
        return len(self.tiles) == 14
