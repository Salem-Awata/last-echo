"""S6 passives gate for LAST ECHO (autonomous session).

Four stacking passive shop cards (Resonance, Phase Dash, Momentum, Second
Wind) with PASSIVE_MAX caps, pool filtering at cap, real gameplay hooks
(ghost damage, dash-through damage, moving fire rate, fatal-hit survival)
and HUD badges.

Run: python test_auto_s6.py  (headless, real pygame-ce)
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
WEAPONS = NS["WEAPONS"]
CARDS = NS["CARDS"]
PASSIVE_MAX = NS["PASSIVE_MAX"]
PASSIVES_ENABLED = NS["PASSIVES_ENABLED"]
PLAY = "play"


def make_game(seed=11):
    random.seed(seed)
    return NS["Game"](pygame.Surface((W, H)))


class S6Case(unittest.TestCase):
    def test_passive_cards_exist_with_caps(self):
        self.assertTrue(PASSIVES_ENABLED)
        for pid in ("resonance", "phase_dash", "momentum", "second_wind"):
            cards = [c for c in CARDS if c["id"] == pid]
            self.assertEqual(len(cards), 1, pid)
            self.assertTrue(cards[0].get("passive"), pid)
            self.assertIn(pid, NS["CARD_EFFECTS"])
            self.assertEqual(PASSIVE_MAX[pid], 2)

    def test_stacks_cap_and_pool_filter(self):
        game = make_game()
        p = game.player
        fx = NS["CARD_EFFECTS"]
        for _ in range(4):
            fx["momentum"](p)
        self.assertEqual(p.momentum, PASSIVE_MAX["momentum"])
        card = next(c for c in CARDS if c["id"] == "momentum")
        self.assertFalse(game.card_available(card), "capped passive must leave the shop pool")
        p.momentum = 1
        self.assertTrue(game.card_available(card))

    def test_second_wind_survives_fatal_hit_once(self):
        game = make_game()
        p = game.player
        game.state = PLAY
        game.phase = "fight"
        p.second_wind = 1
        p.hp = 10.0
        p.max_hp = 100.0
        game.hit_player(50.0, p.x + 100, p.y)
        self.assertTrue(p.alive, "Second Wind must prevent the first fatal hit")
        self.assertEqual(p.second_wind, 0)
        self.assertAlmostEqual(p.hp, 35.0, places=4)
        p.inv = 0.0  # drop the hit invulnerability granted by the first hit
        game.hit_player(50.0, p.x + 100, p.y)
        self.assertFalse(p.alive, "without stacks the second fatal hit kills")

    def test_momentum_speeds_fire_only_while_moving(self):
        game = make_game()
        p = game.player
        game.state = PLAY
        game.phase = "fight"
        p.weapon = "pistol"
        p.momentum = 2
        p.moving = True
        game.fire()
        moving_cool = p.cool
        p.moving = False
        game.fire()
        still_cool = p.cool
        self.assertLess(moving_cool, still_cool)
        self.assertAlmostEqual(still_cool, WEAPONS["pistol"]["cooldown"], places=6)
        self.assertAlmostEqual(moving_cool, WEAPONS["pistol"]["cooldown"] / 1.12, places=6)

    def test_phase_dash_damages_once_per_enemy_per_dash(self):
        game = make_game()
        p = game.player
        game.state = PLAY
        game.phase = "fight"
        game.boss_wave = False
        p.phase_dash = 1
        p.dash_charges = 1
        p.x, p.y = 400.0, 400.0
        brute = NS["Enemy"]("brute", p.x + 60.0, p.y, 3)
        brute.x, brute.y = p.x + 60.0, p.y
        hp0 = brute.hp
        game.enemies = [brute]
        game.move = (1.0, 0.0)
        game.try_dash()
        self.assertGreater(p.dash_t, 0)
        for _ in range(20):
            game.update(1 / 60.0)
            game.state = PLAY
            game.phase = "fight"
        self.assertLess(brute.hp, hp0, "dash must damage enemies passed through")
        self.assertEqual(hp0 - brute.hp, 14.0 * p.phase_dash, "exactly one hit per dash")
        p.dash_charges = 1
        p.dash_t = 0.0
        game.try_dash()
        for _ in range(20):
            game.update(1 / 60.0)
            game.state = PLAY
            game.phase = "fight"
        self.assertEqual(hp0 - brute.hp, 28.0, "second dash damages again")

    def test_resonance_boosts_ghost_damage(self):
        game = make_game()
        p = game.player
        game.state = PLAY
        game.phase = "fight"
        g = {"pos": (p.x + 10.0, p.y), "aim": 0.0}
        game.echo_resonance = 0 if hasattr(game, "echo_resonance") else None
        p.echo_resonance = 0
        n0 = len(game.bullets)
        game.ghost_fire(g, "pistol")
        self.assertEqual(len(game.bullets), n0 + 1)
        dmg0 = game.bullets[-1].dmg
        self.assertAlmostEqual(dmg0, WEAPONS["pistol"]["damage"] * NS["ECHO_GHOST_DMG"], places=5)
        p.echo_resonance = 2
        game.ghost_fire(g, "pistol")
        dmg2 = game.bullets[-1].dmg
        self.assertAlmostEqual(dmg2, dmg0 * 2.0, places=5)

    def test_hud_badges_draw_with_stacks(self):
        game = make_game()
        p = game.player
        game.state = PLAY
        game.phase = "fight"
        game.enemies = []
        game.markers = []
        game.spawn_queue = []
        p.echo_resonance = 2
        p.second_wind = 1
        surf = pygame.Surface((W, H))
        game.draw_hud(surf)
        labels = [k[0] for k in NS["_text_cache"].keys()]
        self.assertTrue(any(isinstance(s, str) and s.startswith("RS") for s in labels),
                        "RS badge must be drawn")
        self.assertTrue(any(isinstance(s, str) and s.startswith("SW") for s in labels),
                        "SW badge must be drawn")


class MineLayerCase(unittest.TestCase):
    def test_minelayer_registered_everywhere(self):
        self.assertIn("minelayer", NS["ENEMY_DEFS"])
        self.assertIn("minelayer", NS["ENEMY_DRAWERS"])
        self.assertIn("minelayer", NS["ENEMY_NAMES"])
        self.assertIn("minelayer", NS["ENEMY_DETECT"])
        self.assertIn("minelayer", NS["VIEWER_KINDS"])
        self.assertIn("minelayer", NS["BEHAVIOURS"])
        import inspect
        self.assertIn("minelayer", inspect.getsource(NS["Game"].build_wave))

    def test_minelayer_deploys_visible_mines_and_respects_cap(self):
        game = make_game()
        p = game.player
        game.state = PLAY
        game.phase = "fight"
        game.boss_wave = False
        p.inv = 0.0
        p.x, p.y = 400.0, 400.0
        e = NS["Enemy"]("minelayer", p.x + 260.0, p.y, 6)
        game.enemies = [e]
        for _ in range(240):
            game.update(1 / 60.0)
            game.state = PLAY
            game.phase = "fight"
        self.assertGreater(len(game.mines), 0, "minelayer must deploy mines")
        self.assertLessEqual(len(game.mines), NS["MAX_MINES"])
        surf = pygame.Surface((W, H))
        for m in game.mines:
            m.draw(surf, 1.0)

    def test_mine_explodes_on_player_proximity(self):
        game = make_game()
        p = game.player
        game.state = PLAY
        game.phase = "fight"
        game.boss_wave = False
        p.inv = 0.0
        p.x, p.y = 400.0, 400.0
        p.hp = p.max_hp = 100.0
        mine = NS["Mine"](p.x + 20.0, p.y)
        mine.arm_t = 0.0
        game.mines = [mine]
        for _ in range(5):
            game.update(1 / 60.0)
            game.state = PLAY
            game.phase = "fight"
        self.assertTrue(mine.dead, "mine must explode when the player comes close")
        self.assertLess(p.hp, 100.0, "explosion must damage the player")

    def test_mine_fuse_expiry_blasts_nearby_enemy(self):
        game = make_game()
        p = game.player
        game.state = PLAY
        game.phase = "fight"
        game.boss_wave = False
        p.x, p.y = 900.0, 900.0  # far from the blast
        p.inv = 99.0
        brute = NS["Enemy"]("brute", 400.0, 400.0, 6)
        brute.stun_t = 999.0  # hold position so it is still inside the blast at fuse expiry
        game.enemies = [brute]
        mine = NS["Mine"](405.0, 400.0)
        game.mines = [mine]
        for _ in range(6 * 60 + 10):
            game.update(1 / 60.0)
            game.state = PLAY
            game.phase = "fight"
        self.assertTrue(mine.dead, "mine must explode when its fuse expires")
        self.assertLess(brute.hp, brute.maxhp, "blast must damage enemies with LOS")

    def test_mines_cleared_on_wave_clear_and_shop(self):
        game = make_game()
        game.state = PLAY
        game.phase = "fight"
        game.mines = [NS["Mine"](400.0, 400.0)]
        game.on_wave_clear()
        self.assertEqual(len(game.mines), 0)
        game.mines = [NS["Mine"](400.0, 400.0)]
        game.phase = "shop"
        game.cards = []
        game.open_shop()
        self.assertEqual(len(game.mines), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
