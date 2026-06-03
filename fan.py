"""Fan (番) calculation for Chinese National Standard Mahjong"""

from tiles import Tile, TileType, SUIT_TILES
from hand import Hand, Meld
from typing import List, Dict, Tuple


class FanResult:
    def __init__(self, fans: List[Tuple[str, int]]):
        self.fans = fans
        self.total_fan = min(sum(f for _, f in fans), 88)  # Cap at 88

    @property
    def is_winning(self) -> bool:
        from constants import MIN_FAN
        return self.total_fan >= MIN_FAN

    @property
    def score(self) -> int:
        if self.total_fan >= 88:
            return 8000
        elif self.total_fan >= 64:
            return 4000
        elif self.total_fan >= 48:
            return 3000
        elif self.total_fan >= 32:
            return 2000
        elif self.total_fan >= 24:
            return 1500
        elif self.total_fan >= 16:
            return 1000
        elif self.total_fan >= 12:
            return 600
        elif self.total_fan >= 8:
            return 400
        return 0

    def __repr__(self):
        fan_str = ", ".join(f"{name}({value}番)" for name, value in self.fans)
        return f"{fan_str} = {self.total_fan}番 ({self.score}分)"


def calculate_fan(hand: Hand, win_tile: Tile, is_self_draw: bool,
                  seat_wind: int, round_wind: int,
                  is_kong_win: bool = False, is_last_tile: bool = False,
                  is_robbing_kong: bool = False) -> FanResult:
    """Calculate fan for a winning hand"""
    fans = []

    # ── Special patterns (最高优先级，直接判定) ──────────────────
    if hand.is_thirteen_orphans():
        fans.append(("国士无双", 88))
        return FanResult(fans)

    if hand.is_nine_gates():
        fans.append(("九莲宝灯", 88))
        return FanResult(fans)

    if hand.is_all_honors():
        fans.append(("字一色", 64))
        # Add sub-fans
        fans.extend(_check_honor_subfans(hand, seat_wind, round_wind))
        return FanResult(fans)

    # ── Seven pairs ────────────────────────────────────────────
    if hand.is_seven_pairs():
        fans.append(("七对", 24))
        fans.extend(_check_seven_pair_extras(hand))
        return FanResult(fans)

    # ── Standard decomposition ─────────────────────────────────
    decompositions = hand.get_all_decompositions()
    if not decompositions:
        return FanResult([])

    best_fans = fans
    best_total = 0

    for decomposition in decompositions:
        current_fans = []
        _evaluate_decomposition(hand, decomposition, win_tile, is_self_draw,
                                seat_wind, round_wind, is_kong_win, is_last_tile,
                                is_robbing_kong, current_fans)
        total = sum(f for _, f in current_fans)
        if total > best_total:
            best_total = total
            best_fans = current_fans

    return FanResult(best_fans)


def _evaluate_decomposition(hand: Hand, decomposition: List[Meld],
                             win_tile: Tile, is_self_draw: bool,
                             seat_wind: int, round_wind: int,
                             is_kong_win: bool, is_last_tile: bool,
                             is_robbing_kong: bool, fans: List) -> None:
    """Evaluate fans for a specific decomposition"""
    closed_melds = [m for m in decomposition]
    exposed_melds = hand.melds

    all_melds = closed_melds + exposed_melds
    all_tiles = []
    for m in all_melds:
        all_tiles.extend(m.tiles)
    all_tiles.extend(hand.flowers)

    pair_meld = None
    set_melds = []
    for m in all_melds:
        if m.meld_type == Meld.PAIR:
            pair_meld = m
        else:
            set_melds.append(m)

    # ── 88番 ───────────────────────────────────────────────────
    # (already handled above: 国士无双, 九莲宝灯, 字一色)

    # ── 64番 ───────────────────────────────────────────────────
    if _is_four_kongs(exposed_melds):
        fans.append(("四杠", 64))
    if _is_all_greens(all_tiles):
        fans.append(("绿一色", 64))
    if _is_all_terminals_and_honors(all_tiles):
        fans.append(("清幺九", 64))

    # ── 48番 ───────────────────────────────────────────────────
    if _is_one_suit_with_honors(all_tiles):
        fans.append(("混一色", 6))  # Note: this is 6 fan, not 48

    # ── 32番 ───────────────────────────────────────────────────
    if _is_all_pungs(set_melds) and pair_meld:
        fans.append(("碰碰胡", 6))
    if _is_all_terminals(all_tiles):
        fans.append(("清幺九", 64))

    # ── 24番 ───────────────────────────────────────────────────
    if _is_seven_pairs_alt(all_tiles):
        fans.append(("七对", 24))

    # ── 16番 ───────────────────────────────────────────────────
    if _is_pure_outside(all_tiles):
        fans.append(("全双刻", 16))

    # ── 12番 ───────────────────────────────────────────────────
    if _is_less_one_suit(all_tiles):
        fans.append(("缺一门", 12))

    # ── 8番 ────────────────────────────────────────────────────
    # (minimum for winning in national standard)

    # ── 6番 ────────────────────────────────────────────────────
    if _is_all_pungs(set_melds) and pair_meld and "碰碰胡" not in [f[0] for f in fans]:
        fans.append(("碰碰胡", 6))

    if _is_one_suit(all_tiles):
        fans.append(("清一色", 24))

    if _is_one_suit_with_honors(all_tiles) and "混一色" not in [f[0] for f in fans]:
        fans.append(("混一色", 6))

    # ── 4番 ────────────────────────────────────────────────────
    if _is_outside_hand(all_tiles):
        fans.append(("边张/嵌张/边嵌", 4))

    # ── 2番 ────────────────────────────────────────────────────
    if is_self_draw:
        fans.append(("自摸", 2))  # Simplified: 2 fan for self draw

    if _is_dragon_pung(all_melds):
        fans.append(("箭刻", 2))

    if _is_wind_pung(all_melds, seat_wind, round_wind):
        fans.append(("圈风刻/门风刻", 2))

    if is_kong_win:
        fans.append(("杠上开花", 8))

    if is_last_tile:
        fans.append(("海底捞月/河底捞鱼", 8))

    if is_robbing_kong:
        fans.append(("抢杠胡", 8))

    # ── 1番 ────────────────────────────────────────────────────
    if _is_edge_wait(decomposition, win_tile):
        fans.append(("边张", 1))
    if _is_closed_wait(decomposition, win_tile):
        fans.append(("嵌张", 1))
    if _is_single_wait(decomposition, win_tile):
        fans.append(("单钓", 1))

    # Flower bonus
    if hand.flowers:
        fans.append(("花牌", len(hand.flowers)))

    # If no fans detected, give basic win
    if not fans:
        fans.append(("平和", 1))


# ── Pattern detection helpers ──────────────────────────────────

def _is_four_kongs(melds: List[Meld]) -> bool:
    return sum(1 for m in melds if m.meld_type == Meld.KONG) >= 4


def _is_all_greens(tiles: List[Tile]) -> bool:
    green_codes = {"tiao_2", "tiao_3", "tiao_4", "tiao_6", "tiao_8", "jian_1"}
    return all(t.code in green_codes for t in tiles if not t.is_flower)


def _is_all_terminals_and_honors(tiles: List[Tile]) -> bool:
    for t in tiles:
        if t.is_flower:
            continue
        if t.is_suit and t.value not in (1, 9):
            return False
        if not t.is_suit and not t.is_honor:
            return False
    return True


def _is_all_terminals(tiles: List[Tile]) -> bool:
    for t in tiles:
        if t.is_flower:
            continue
        if not t.is_suit or t.value not in (1, 9):
            return False
    return True


def _is_one_suit(tiles: List[Tile]) -> bool:
    suits = set()
    for t in tiles:
        if t.is_flower:
            continue
        if t.is_suit:
            suits.add(t.tile_type)
        elif t.is_honor:
            return False
    return len(suits) == 1


def _is_one_suit_with_honors(tiles: List[Tile]) -> bool:
    suits = set()
    has_honor = False
    for t in tiles:
        if t.is_flower:
            continue
        if t.is_suit:
            suits.add(t.tile_type)
        elif t.is_honor:
            has_honor = True
    return len(suits) == 1 and has_honor


def _is_all_pungs(melds: List[Meld]) -> bool:
    if not melds:
        return False
    return all(m.meld_type in (Meld.PUNG, Meld.KONG) for m in melds)


def _is_pure_outside(tiles: List[Tile]) -> bool:
    for t in tiles:
        if t.is_flower:
            continue
        if t.is_suit and t.value not in (1, 9):
            return False
        if t.is_honor:
            return False
    return True


def _is_less_one_suit(tiles: List[Tile]) -> bool:
    suits = set()
    for t in tiles:
        if t.is_flower:
            continue
        if t.is_suit:
            suits.add(t.tile_type)
    return len(suits) <= 2


def _is_seven_pairs_alt(tiles: List[Tile]) -> bool:
    from collections import Counter
    counter = Counter(t.code for t in tiles)
    return all(v % 2 == 0 for v in counter.values()) and len(counter) == 7


def _is_outside_hand(tiles: List[Tile]) -> bool:
    for t in tiles:
        if t.is_flower:
            continue
        if t.is_suit and t.value not in (1, 9):
            return False
    return True


def _is_dragon_pung(melds: List[Meld]) -> bool:
    for m in melds:
        if m.meld_type in (Meld.PUNG, Meld.KONG):
            if m.tiles and m.tiles[0].is_dragon:
                return True
    return False


def _is_wind_pung(melds: List[Meld], seat_wind: int, round_wind: int) -> bool:
    for m in melds:
        if m.meld_type in (Meld.PUNG, Meld.KONG):
            if m.tiles and m.tiles[0].is_wind:
                if m.tiles[0].value in (seat_wind, round_wind):
                    return True
    return False


def _is_edge_wait(decomposition: List[Meld], win_tile: Tile) -> bool:
    for m in decomposition:
        if m.meld_type == Meld.CHOW and len(m.tiles) == 3:
            values = [t.value for t in m.tiles]
            if win_tile in m.tiles:
                if (values[0] == 1 and win_tile.value == 1) or \
                   (values[-1] == 9 and win_tile.value == 9):
                    return True
    return False


def _is_closed_wait(decomposition: List[Meld], win_tile: Tile) -> bool:
    for m in decomposition:
        if m.meld_type == Meld.CHOW and len(m.tiles) == 3:
            if win_tile in m.tiles:
                idx = [t.value for t in m.tiles].index(win_tile.value)
                if idx == 1:  # Middle tile
                    return True
    return False


def _is_single_wait(decomposition: List[Meld], win_tile: Tile) -> bool:
    for m in decomposition:
        if m.meld_type == Meld.PAIR:
            if win_tile in m.tiles:
                return True
    return False


def _check_honor_subfans(hand: Hand, seat_wind: int, round_wind: int) -> List:
    fans = []
    for m in hand.melds:
        if m.meld_type in (Meld.PUNG, Meld.KONG) and m.tiles:
            t = m.tiles[0]
            if t.is_dragon:
                fans.append(("箭刻", 2))
            elif t.is_wind and t.value in (seat_wind, round_wind):
                fans.append(("圈风刻/门风刻", 2))
    return fans


def _check_seven_pair_extras(hand: Hand) -> List:
    fans = []
    if hand.is_all_one_suit():
        fans.append(("清一色", 24))
    return fans
