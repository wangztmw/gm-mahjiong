"""Entry point for Mahjong game"""

import sys
import os

# Ensure the mahjong package directory is in the path
game_dir = os.path.dirname(os.path.abspath(__file__))
if game_dir not in sys.path:
    sys.path.insert(0, game_dir)

from game import Game


if __name__ == "__main__":
    game = Game()
    game.run()
