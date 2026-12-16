"""Step 1 (overhaul plan) checks: collision extremes and control behaviours.

Headless, real pygame-ce via le_harness. Seeds fixed.
"""
import math
import random
import unittest

import le_harness as H

NS = H.load_main()


class CollisionExtremeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()

    def reset(self, wave=1):
        g = self.game
        random.seed(9)
        g.new_run()
        g.state = NS["PLAY"]
        g.phase = "fight"
        g.wave = wave
        g.build_arena()
        g.build_wave()
        g.enemies = []
        g.bullets = []
        g.eshots = []
        return g

    def test_dash_barrage_stays_inside_arena_and_solids(self):
        g, ns = self.reset(1), self.ns
        p = g.player
        g.obstacles = [o for o in g.obstacles if o[0] != "hazard"]
        p.x, p.y = ns["AX0"] + 80, ns["AY0"] + 80
        for _ in range(120):
            ang = random.uniform(0, ns["TAU"])
            p.dash_t = ns["DASH_TIME"]
            p.dash_inv = ns["DASH_INV"]
            p.dx = math.cos(ang) * ns["DASH_SPEED"]
            p.dy = math.sin(ang) * ns["DASH_SPEED"]
            for _ in range(12):
                g.update(0.05)
            self.assertTrue(ns["AX0"] - 1 <= p.x <= ns["AX1"] + 1, p.x)
            self.assertTrue(ns["AY0"] - 1 <= p.y <= ns["AY1"] + 1, p.y)
            for ob in g.obstacles:
                if ob[0] == "pillar":
                    self.assertGreaterEqual(math.hypot(p.x - ob[1], p.y - ob[2]),
                                            ob[3] + p.R - 2)
                elif ob[0] != "hazard":
                    inside_x = ob[1] - p.R + 2 < p.x < ob[1] + ob[3] + p.R - 2
                    inside_y = ob[2] - p.R + 2 < p.y < ob[2] + ob[4] + p.R - 2
                    self.assertFalse(inside_x and inside_y, ob)

    def test_crowd_of_40_never_squeezed_out_of_bounds(self):
        g, ns = self.reset(6), self.ns
        g.enemies = []
        for _ in range(40):
            g.enemies.append(NS["Enemy"](
                random.choice(["crawler", "ravager", "splitter"]),
                random.uniform(ns["AX0"] + 60, ns["AX1"] - 60),
                random.uniform(ns["AY0"] + 40, ns["AY1"] - 40), 6))
        for i in range(900):
            g.update(1 / 30)
            if i % 20:
                continue
            for e in g.enemies:
                xl, xr = ns["arena_x"](e.y)
                self.assertGreaterEqual(e.x, xl + e.r - 4, e.kind)
                self.assertLessEqual(e.x, xr - e.r + 4, e.kind)
                self.assertGreaterEqual(e.y, ns["AY0"] + e.r - 4, e.kind)
                self.assertLessEqual(e.y, ns["AY1"] - e.r + 4, e.kind)

    def test_no_tunneling_through_any_wall_type_at_dt_cap(self):
        g, ns = self.reset(1), self.ns
        g.enemies = []
        walls = [o for o in g.obstacles if o[0] in ("wall", "cover", "destructible")]
        self.assertGreaterEqual(len(walls), 4)
        for ob in walls[:6]:
            ox, oy = ob[1] + ob[3] / 2, ob[2] + ob[4] / 2
            for _ in range(20):
                ang = random.uniform(0, ns["TAU"])
                d = 260
                b = NS["Bullet"](ox - math.cos(ang) * d, oy - math.sin(ang) * d,
                                 math.cos(ang) * 820, math.sin(ang) * 820, 1.0, 10,
                                 (0, 235, 255), 0)
                g.bullets = [b]
                fx, fy = ox + math.cos(ang) * 60, oy + math.sin(ang) * 60
                for _ in range(30):
                    g.update(0.05)
                    if b.dead:
                        break
                self.assertGreater((b.x - fx) ** 2 + (b.y - fy) ** 2, 40 ** 2)


class ControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()

    def setUp(self):
        g = self.game
        random.seed(3)
        g.new_run()
        g.state = NS["PLAY"]
        g.phase = "fight"

    def test_weapon_cycle_skips_unowned(self):
        g, ns, p = self.game, self.ns, self.game.player
        P = ns["pygame"]
        self.assertEqual(p.weapon, "pistol")
        g.handle_event(P.event.Event(P.KEYDOWN, key=P.K_q))
        self.assertEqual(p.weapon, "pistol", "cycle with one weapon is a no-op")
        p.weapons["scatter"] = 1
        g.handle_event(P.event.Event(P.KEYDOWN, key=P.K_q))
        self.assertEqual(p.weapon, "scatter")

    def test_remapped_dash_key_fires_dash(self):
        g, ns, p = self.game, self.ns, self.game.player
        P = ns["pygame"]
        g.settings["keybinds"]["dash"] = P.K_LSHIFT
        g.handle_event(P.event.Event(P.KEYDOWN, key=P.K_LSHIFT))
        g.update(1 / 30)
        self.assertGreater(p.dash_t, 0.0, "remapped dash key triggers the dash")


if __name__ == "__main__":
    unittest.main(verbosity=2)
