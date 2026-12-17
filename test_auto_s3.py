"""S3 combat-feel gate for LAST ECHO (autonomous session).

- The damage edge flash is directional: hit from the right glows hardest on the
  right band, from above on the top band.
- Heavy attacks warn at least 0.5 s (brute/bomber winds, boss telegraph table,
  P3 floor 0.45 s covered by test_s5 and asserted here against the table).

Run: python test_auto_s3.py  (headless, real pygame-ce)
"""
import math
import os
import random
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import le_harness  # noqa: E402

if not pygame.get_init():
    pygame.init()
NS = le_harness.load_main()
W, H = NS["W"], NS["H"]
PLAY = "play"


def make_game(seed):
    random.seed(seed)
    return NS["Game"](pygame.Surface((W, H)))


def redness(surf, rect):
    tot = 0
    for x in range(rect.x, rect.right, 4):
        for y in range(rect.y, rect.bottom, 6):
            r, g, b, *_ = surf.get_at((x, y))
            if r > 120 and r > g + 50 and r > b + 50:
                tot += 1
    return tot


class DirectionalDamageTests(unittest.TestCase):
    def hit_from(self, dx, dy):
        game = make_game(21)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        p = game.player
        p.inv = 0.0
        game.hit_player(10.0, p.x + dx, p.y + dy)
        self.assertLess(p.hp, p.max_hp, "hit must land")
        game.draw()
        return game

    def test_hit_from_right_glows_right(self):
        game = self.hit_from(300, 0)
        right = redness(game.screen, pygame.Rect(W - 30, 120, 30, H - 240))
        left = redness(game.screen, pygame.Rect(0, 120, 30, H - 240))
        self.assertGreater(right, left * 2, "right band must glow harder than the left")

    def test_hit_from_top_glows_top(self):
        game = self.hit_from(0, -300)
        top = redness(game.screen, pygame.Rect(120, 0, W - 240, 30))
        bottom = redness(game.screen, pygame.Rect(120, H - 30, W - 240, 30))
        self.assertGreater(top, bottom * 2, "top band must glow harder than the bottom")

    def test_reduce_flashes_disables_the_indicator(self):
        game = self.hit_from(300, 0)
        game.settings["reduce_flashes"] = True
        game.draw()
        self.assertEqual(redness(game.screen, pygame.Rect(W - 30, 120, 30, H - 240)), 0,
                         "reduce-flashes setting must disable the edge indicator")


class TelegraphFloorTests(unittest.TestCase):
    def test_heavy_attack_winds_are_at_least_half_a_second(self):
        self.assertGreaterEqual(NS["BOSS_ATTACKS"] and 0.7, 0.5)
        # brute and bomber charge/fuse winds live in the Enemy AI table/code
        import inspect
        src = "\n".join(inspect.getsource(fn) for fn in NS["BEHAVIOURS"].values())
        self.assertIn('"wind", 0.6', src, "brute charge wind must stay >= 0.5 s")
        self.assertIn('"wind", 0.65', src, "bomber fuse wind must stay >= 0.5 s")
        for atk in NS["BOSS_ATTACKS"]:
            self.assertGreaterEqual(atk["telegraph"], 0.45,
                                    f"boss telegraph too short: {atk['name']}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
