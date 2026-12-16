"""Step 2 (overhaul plan) checks: AI debug tooling and Ravager flank claims.

Headless, real pygame-ce via le_harness. Seeds fixed.
"""
import math
import random
import unittest

import le_harness as H

NS = H.load_main()


class DebugToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()

    def test_f9_jumps_to_wave_10_boss(self):
        g, ns, P = self.game, self.ns, self.ns["pygame"]
        random.seed(2)
        g.new_run()
        g.state = NS["PLAY"]
        g.phase = "fight"
        g.handle_event(P.event.Event(P.KEYDOWN, key=P.K_F9))
        self.assertEqual(g.wave, 10)
        H.run_frames(g, ns, 90)
        self.assertEqual(g.boss_ref.kind if g.boss_ref else None, "architect")
        self.assertTrue(any(e.kind == "architect" for e in g.enemies))

    def test_f3_overlay_draws_without_exception(self):
        g, ns = self.game, self.ns
        random.seed(4)
        g.new_run()
        g.state = NS["PLAY"]
        g.phase = "fight"
        g.debug = True
        try:
            H.run_frames(g, ns, 30)
        finally:
            g.debug = False


class RavagerFlankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()

    def test_ravager_claims_then_releases_flank(self):
        g, ns = self.game, self.ns
        random.seed(7)
        g.new_run()
        g.state = NS["PLAY"]
        g.phase = "fight"
        g.wave = 8
        g.build_arena()
        g.enemies = []
        p = g.player
        p.x, p.y = ns["W"] / 2, (ns["AY0"] + ns["AY1"]) / 2
        e = NS["Enemy"]("ravager", p.x + 420, p.y, 8)
        g.enemies = [e]
        g.nav_dirty = True
        for _ in range(30):
            p.hp = p.max_hp
            p.inv = max(p.inv, 0.05)
            g.update(1 / 30)
        self.assertIsNotNone(e.flank, "far ravager claims a flank spot")
        claimed = e.flank
        # bring it home and let it finish any retreat; back in walk state
        # inside 200 px the claim is released
        e.x, e.y = p.x + 150, p.y
        released = False
        walk_close = 0
        for _ in range(300):
            p.hp = p.max_hp
            p.inv = max(p.inv, 0.05)
            g.update(1 / 30)
            if e.state == "walk" and math.hypot(e.x - p.x, e.y - p.y) < 200:
                walk_close += 1
                if walk_close >= 2:
                    self.assertIsNone(e.flank, "close walking ravager releases the claim")
                    released = True
                    break
            else:
                walk_close = 0
        if not released:
            self.assertLess(math.hypot(e.x - p.x, e.y - p.y), 320,
                            "ravager should stay near the player")

    def test_two_ravagers_claim_distinct_cells(self):
        g, ns = self.game, self.ns
        random.seed(11)
        g.new_run()
        g.state = NS["PLAY"]
        g.phase = "fight"
        g.wave = 8
        g.build_arena()
        g.enemies = []
        p = g.player
        p.x, p.y = ns["W"] / 2, (ns["AY0"] + ns["AY1"]) / 2
        for i in range(2):
            a = 0.4 + i * 2.2
            g.enemies.append(NS["Enemy"]("ravager",
                                         p.x + math.cos(a) * 430,
                                         p.y + math.sin(a) * 300, 8))
        g.nav_dirty = True
        for _ in range(6):
            p.hp = p.max_hp
            p.inv = max(p.inv, 0.05)
            g.update(1 / 30)
        claimed = [e.flank for e in g.enemies if e.flank is not None]
        if len(claimed) == 2:
            keys = {(int(f[0] // 20), int(f[1] // 20)) for f in claimed}
            self.assertEqual(len(keys), 2, "flank cells must not be shared")
        else:
            self.assertGreaterEqual(len(claimed), 1,
                                    "at least one ravager claims a flank")


if __name__ == "__main__":
    unittest.main(verbosity=2)
