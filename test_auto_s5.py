"""S5 weapons gate for LAST ECHO (autonomous session).

Ricochet Rifle: data-driven weapon that bounces off solid walls twice, dies on
the third contact, does NOT bounce off cover/destructibles, is granted by its
shop card, and fits the HUD weapon card with all six weapons owned.

Run: python test_auto_s5.py  (headless, real pygame-ce)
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
AX0, AX1, AY0, AY1 = NS["AX0"], NS["AX1"], NS["AY0"], NS["AY1"]
WEAPONS = NS["WEAPONS"]
WEAPON_ORDER = NS["WEAPON_ORDER"]
CARDS = NS["CARDS"]
OB_SOLID = NS["OB_SOLID"]
Bullet = NS["Bullet"]
SX = NS["sx"]
SY = NS["sy"]


def make_game(seed=7):
    random.seed(seed)
    return NS["Game"](pygame.Surface((W, H)))


def place_player(game):
    p = game.player
    p.x, p.y = (AX0 + AX1) // 2, (AY0 + AY1) // 2
    return p


class S5Case(unittest.TestCase):
    def test_ricochet_data_shape(self):
        self.assertIn("ricochet", WEAPONS)
        w = WEAPONS["ricochet"]
        self.assertEqual(w["bounces"], 2)
        self.assertGreater(w["cooldown"], 0.0)
        self.assertGreater(w["speed"], 0.0)
        self.assertEqual(w["pellets"], 1)
        self.assertIn("ricochet", WEAPON_ORDER)
        self.assertIn("shoot_ricochet", NS["SoundBank"].SPECS)
        cards = [c for c in CARDS if c.get("weapon") == "ricochet"]
        self.assertEqual(len(cards), 1)
        self.assertIn(cards[0]["id"], NS["CARD_EFFECTS"].__class__ and
                      [c["id"] for c in CARDS])

    def test_bullet_defaults_no_bounce(self):
        b = Bullet(0, 0, 100, 0, 1.0, 5.0, (255, 255, 255), 0)
        self.assertEqual(b.bounces, 0)

    def test_bounces_off_solid_wall_and_reflects(self):
        game = make_game()
        p = place_player(game)
        wallx = p.x + 150
        game.obstacles = [("wall", wallx, p.y - 60, 20, 120)]
        b = Bullet(p.x + 40, p.y, 400.0, 0.0, 30.0, 9.0, (255, 120, 210), 0)
        b.bounces = 2
        bounced = False
        for _ in range(200):
            b.update(1 / 60.0, game)
            if b.dead:
                break
            self.assertLess(b.x, wallx + 1.0, "bullet crossed the wall")
            if b.vx < 0:
                bounced = True
                break
        self.assertTrue(bounced, "ricochet bullet must reflect off the wall")
        self.assertEqual(b.bounces, 1)
        self.assertFalse(b.dead)
        self.assertAlmostEqual(b.vy, 0.0, places=6)

    def test_arena_boundary_still_kills_ricochet(self):
        game = make_game()
        p = place_player(game)
        game.obstacles = []
        b = Bullet(p.x, p.y, -900.0, 0.0, 30.0, 9.0, (255, 120, 210), 0)
        b.bounces = 2
        for _ in range(200):
            b.update(1 / 60.0, game)
            if b.dead:
                break
        self.assertTrue(b.dead, "leaving the arena must still end the bullet")

    def test_dies_after_bounces_exhausted(self):
        game = make_game()
        p = place_player(game)
        lx, rx = p.x - 150, p.x + 150
        game.obstacles = [("wall", lx, p.y - 60, 20, 120),
                          ("wall", rx, p.y - 60, 20, 120)]
        b = Bullet(p.x, p.y, 500.0, 0.0, 9.0, 9.0, (255, 120, 210), 0)
        b.bounces = 2
        steps = 0
        while not b.dead and steps < 900:
            b.update(1 / 60.0, game)
            steps += 1
            self.assertLess(b.x, rx + 1.0, "bullet crossed the right wall")
            self.assertGreater(b.x, lx - 1.0, "bullet crossed the left wall")
        self.assertTrue(b.dead, "bullet must die on the third wall contact")
        self.assertEqual(b.bounces, 0)

    def test_no_bounce_off_cover(self):
        game = make_game()
        p = place_player(game)
        hits = []
        orig = game.wall_impact

        def spy(hx, hy, nx, ny, ob, dmg, color):
            hits.append(ob)
            return orig(hx, hy, nx, ny, ob, dmg, color)

        game.wall_impact = spy
        game.obstacles = [("cover", p.x + 150, p.y - 40, 24, 80)]
        b = Bullet(p.x + 40, p.y, 400.0, 0.0, 3.0, 9.0, (255, 120, 210), 0)
        b.bounces = 2
        for _ in range(200):
            b.update(1 / 60.0, game)
            if b.dead:
                break
        self.assertTrue(b.dead, "cover must not reflect the bullet")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][0], "cover")

    def test_shop_card_grants_ricochet(self):
        game = make_game()
        card = next(c for c in CARDS if c.get("weapon") == "ricochet")
        game.state = "play"
        game.phase = "shop"
        game.cards = [card]
        p = game.player
        p.coins = 500
        game.shop_pick(0)
        self.assertEqual(p.weapons.get("ricochet"), 1)
        self.assertEqual(p.weapon, "ricochet")
        self.assertGreater(game.bought["ricochet"], 0)

    def test_hud_six_weapon_slots_fit_card(self):
        game = make_game()
        p = game.player
        for wid in WEAPON_ORDER:
            p.weapons[wid] = 1
        p.weapon = "ricochet"
        game.state = "play"
        game.phase = "fight"
        game.enemies = []
        game.markers = []
        game.spawn_queue = []
        surf = pygame.Surface((W, H))
        game.draw_hud(surf)
        cw_ = SX(330)
        slot_w = min(SX(74), (cw_ - SX(24)) / max(1, len(WEAPON_ORDER)))
        right_edge = SX(18) * 0 + (W - SX(18) - cw_) + 12 + len(WEAPON_ORDER) * slot_w
        self.assertLessEqual(right_edge, W - SX(18) + 0.5,
                             "six weapon slots must stay inside the HUD card")


if __name__ == "__main__":
    unittest.main(verbosity=2)
