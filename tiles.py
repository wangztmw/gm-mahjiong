"""Tile definitions for Chinese Mahjong"""

from constants import NUM_CHARS, WIND_NAMES


class TileType:
    WAN = "wan"       # 万
    TIAO = "tiao"     # 条
    TONG = "tong"     # 筒
    FENG = "feng"     # 风
    JIAN = "jian"     # 箭 (中发白)
    HUA = "hua"       # 花


# Tile categories
SUIT_TILES = [TileType.WAN, TileType.TIAO, TileType.TONG]
HONOR_TILES = [TileType.FENG, TileType.JIAN]

# Flower names
SPRING, SUMMER, AUTUMN, WINTER = "春", "夏", "秋", "冬"
PLUM, ORCHID, BAMBOO, CHRYSANTHEMUM = "梅", "兰", "竹", "菊"
FLOWER_NAMES = [SPRING, SUMMER, AUTUMN, WINTER, PLUM, ORCHID, BAMBOO, CHRYSANTHEMUM]

# Season/Flower mapping for bonus
SEASON_MAP = {SPRING: 0, SUMMER: 1, AUTUMN: 2, WINTER: 3}
PLANT_MAP = {PLUM: 0, ORCHID: 1, BAMBOO: 2, CHRYSANTHEMUM: 3}


class Tile:
    __slots__ = ('tile_type', 'value', 'code', '_hash')

    def __init__(self, tile_type: str, value: int):
        self.tile_type = tile_type
        self.value = value
        self.code = f"{tile_type}_{value}"
        self._hash = hash(self.code)

    @property
    def is_suit(self) -> bool:
        return self.tile_type in SUIT_TILES

    @property
    def is_honor(self) -> bool:
        return self.tile_type in HONOR_TILES

    @property
    def is_flower(self) -> bool:
        return self.tile_type == TileType.HUA

    @property
    def is_wind(self) -> bool:
        return self.tile_type == TileType.FENG

    @property
    def is_dragon(self) -> bool:
        return self.tile_type == TileType.JIAN

    @property
    def suit_index(self) -> int:
        if self.tile_type == TileType.WAN:
            return 0
        elif self.tile_type == TileType.TIAO:
            return 1
        elif self.tile_type == TileType.TONG:
            return 2
        return -1

    @property
    def display_char(self) -> str:
        if self.tile_type == TileType.WAN:
            return NUM_CHARS[self.value - 1]
        elif self.tile_type == TileType.TIAO:
            return NUM_CHARS[self.value - 1]
        elif self.tile_type == TileType.TONG:
            return NUM_CHARS[self.value - 1]
        elif self.tile_type == TileType.FENG:
            return WIND_NAMES[self.value]
        elif self.tile_type == TileType.JIAN:
            return ["中", "发", "白"][self.value]
        elif self.tile_type == TileType.HUA:
            return FLOWER_NAMES[self.value]
        return "?"

    @property
    def display_suit(self) -> str:
        if self.tile_type == TileType.WAN:
            return "万"
        elif self.tile_type == TileType.TIAO:
            return "条"
        elif self.tile_type == TileType.TONG:
            return "筒"
        elif self.tile_type == TileType.FENG:
            return "风"
        elif self.tile_type == TileType.JIAN:
            return ""
        elif self.tile_type == TileType.HUA:
            return ""
        return ""

    @property
    def sort_key(self) -> tuple:
        type_order = {
            TileType.WAN: 0, TileType.TIAO: 1, TileType.TONG: 2,
            TileType.FENG: 3, TileType.JIAN: 4, TileType.HUA: 5,
        }
        return (type_order.get(self.tile_type, 9), self.value)

    @property
    def next_tile(self):
        if self.is_suit and self.value < 9:
            return Tile(self.tile_type, self.value + 1)
        return None

    @property
    def prev_tile(self):
        if self.is_suit and self.value > 1:
            return Tile(self.tile_type, self.value - 1)
        return None

    def same_suit(self, other) -> bool:
        return self.tile_type == other.tile_type

    def __eq__(self, other):
        if isinstance(other, Tile):
            return self.code == other.code
        return False

    def __hash__(self):
        return self._hash

    def __repr__(self):
        return f"Tile({self.tile_type},{self.value})"

    def __str__(self):
        return f"{self.display_char}{self.display_suit}"


def create_full_wall() -> list:
    """Create a full wall of 144 tiles"""
    wall = []
    # Suit tiles: 4 copies each
    for tile_type in SUIT_TILES:
        for value in range(1, 10):
            for _ in range(4):
                wall.append(Tile(tile_type, value))
    # Wind tiles: 4 copies each
    for value in range(4):
        for _ in range(4):
            wall.append(Tile(TileType.FENG, value))
    # Dragon tiles: 4 copies each
    for value in range(3):
        for _ in range(4):
            wall.append(Tile(TileType.JIAN, value))
    # Flower tiles: 1 copy each
    for value in range(8):
        wall.append(Tile(TileType.HUA, value))
    return wall


# Pre-create tile lookup
TILE_CACHE = {}
def get_tile(tile_type: str, value: int) -> Tile:
    key = (tile_type, value)
    if key not in TILE_CACHE:
        TILE_CACHE[key] = Tile(tile_type, value)
    return TILE_CACHE[key]


# Pre-create all tile instances
ALL_TILES = {}
for _tt in [TileType.WAN, TileType.TIAO, TileType.TONG]:
    for _v in range(1, 10):
        ALL_TILES[f"{_tt}_{_v}"] = get_tile(_tt, _v)
for _v in range(4):
    ALL_TILES[f"feng_{_v}"] = get_tile(TileType.FENG, _v)
for _v in range(3):
    ALL_TILES[f"jian_{_v}"] = get_tile(TileType.JIAN, _v)
for _v in range(8):
    ALL_TILES[f"hua_{_v}"] = get_tile(TileType.HUA, _v)
