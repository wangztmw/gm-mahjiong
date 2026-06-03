"""Constants for Mahjong game"""

# Window
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 900
FPS = 30

# Colors
BG_COLOR = (30, 100, 50)
TABLE_COLOR = (20, 85, 40)
TABLE_BORDER = (40, 120, 60)
TILE_BG = (255, 255, 245)
TILE_BORDER = (180, 180, 170)
TILE_SHADOW = (100, 100, 90)
TILE_HOVER = (255, 255, 200)
TILE_SELECTED = (255, 240, 150)
TILE_BACK = (40, 80, 160)
TILE_BACK_PATTERN = (50, 100, 180)

COLOR_WAN = (200, 30, 30)       # Red for 万
COLOR_TIAO = (30, 150, 30)     # Green for 条
COLOR_TONG = (30, 60, 200)     # Blue for 筒
COLOR_FENG = (20, 20, 20)      # Black for winds
COLOR_ZHONG = (200, 30, 30)    # Red for 中
COLOR_FA = (30, 150, 30)       # Green for 发
COLOR_BAI = (30, 60, 200)      # Blue border for 白
COLOR_HUA = (180, 80, 180)     # Purple for flowers

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (150, 150, 150)
YELLOW = (255, 255, 0)
GOLD = (255, 215, 0)
DARK_GREEN = (10, 60, 25)
PANEL_BG = (20, 50, 30)
PANEL_BORDER = (60, 140, 80)
HIGHLIGHT = (255, 255, 100, 128)
BUTTON_COLOR = (60, 130, 80)
BUTTON_HOVER = (80, 160, 100)
BUTTON_TEXT = (255, 255, 255)
ACTION_BG = (20, 20, 20, 180)

# Tile sizes
TILE_W = 48
TILE_H = 64
TILE_GAP = 4
TILE_SMALL_W = 32
TILE_SMALL_H = 44
TILE_MINI_W = 24
TILE_MINI_H = 32
MELD_GAP = 6  # gap between meld groups

# Player positions
PLAYER_BOTTOM = 0   # Human
PLAYER_RIGHT = 1
PLAYER_TOP = 2
PLAYER_LEFT = 3

# ── Layout coordinates ──────────────────────────────────────────

# Info bar (top center)
INFO_BAR_Y = 20
INFO_BAR_REMAIN_Y = 42

# Top player (AI, id=2)
TOP_HAND_Y = 55
TOP_MELD_Y = TOP_HAND_Y + TILE_SMALL_H + 4
TOP_INFO_Y = TOP_MELD_Y + TILE_SMALL_H + 6

# Bottom player (Human, id=0)
BOTTOM_INFO_Y = 710
BOTTOM_HAND_Y = 740
BOTTOM_STATUS_Y = 870

# Left player (AI, id=3)
LEFT_HAND_X = 15
LEFT_MELD_X = LEFT_HAND_X + TILE_SMALL_W + 8
LEFT_INFO_Y = 310

# Right player (AI, id=1)
RIGHT_HAND_X = SCREEN_WIDTH - TILE_SMALL_W - 15
RIGHT_MELD_X = RIGHT_HAND_X - (TILE_SMALL_W * 3 + 2) * 1 - MELD_GAP - 10
RIGHT_INFO_Y = 310

# Discard zone centers (4 quadrants in the middle area)
DISCARD_BOTTOM = (640, 530)
DISCARD_TOP = (640, 180)
DISCARD_LEFT = (350, 355)
DISCARD_RIGHT = (930, 355)

# Action buttons
ACTION_BTN_Y = 560

# Wind names
WIND_NAMES = ["东", "南", "西", "北"]
WIND_ORDER = ["东", "南", "西", "北"]

# Number characters
NUM_CHARS = ["一", "二", "三", "四", "五", "六", "七", "八", "九"]

# Game states
STATE_MENU = "menu"
STATE_DEALING = "dealing"
STATE_PLAYER_TURN = "player_turn"
STATE_AI_TURN = "ai_turn"
STATE_ACTION_PROMPT = "action_prompt"
STATE_DRAW = "draw"
STATE_DISCARD = "discard"
STATE_GAME_OVER = "game_over"
STATE_SETTLEMENT = "settlement"

# Fan minimum for winning (国标8番起胡)
MIN_FAN = 8

# Base score
BASE_SCORE = 1
