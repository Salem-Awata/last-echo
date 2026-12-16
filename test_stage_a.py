"""Stage A checks: sprite anchors, shoulder-gun and muzzle contracts, aim safety."""
import math
import unittest

import le_harness
from le_harness import load_main, make_game

NS = load_main()
pygame = NS["pygame"]


class StageATestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, _ = make_game(NS)

    def setUp(self):
        self.game.new_run()


class TestAnchors(StageATestCase):
    def test_sprite_contract_constants(self):
        # Stage R: SPRITE_* scale from the authored base by layout factor S.
        s = NS["S"]
        self.assertEqual(NS["BASE_SPRITE_FOOT"], (72, 103))
        self.assertEqual(NS["BASE_SPRITE_SIZE"], (144, 144))
        self.assertEqual(NS["SPRITE_SIZE"], (int(144 * s), int(144 * s)))
        self.assertEqual(NS["SPRITE_FOOT"], (int(72 * s), int(103 * s)))
        self.assertEqual(NS["SHOULDER_DY"], int(32 * s))

    def test_actor_sprite_caches_cover_all_kinds(self):
        caches = getattr(NS["Game"], "_SPRITE_CACHE", None) or getattr(NS, "_ACTOR_SPRITES", None)
        if caches is None:
            self.skipTest("sprite cache registry not exposed")
        for kind in NS["ENEMY_DEFS"]:
            self.assertIn(kind, caches, kind)


class TestMuzzleContract(StageATestCase):
    def test_muzzle_tip_follows_aim_from_shoulder(self):
        p = self.game.player
        for aim in (0.0, math.pi / 2, math.pi, -math.pi / 2, 0.7, -2.1):
            p.aim = aim
            L = NS["GUN_LEN"].get(p.weapon, 24)
            mx, my = p.muzzle_tip()
            self.assertAlmostEqual(mx, p.x + math.cos(aim) * L, places=4)
            self.assertAlmostEqual(my, p.y - NS["SHOULDER_DY"] + math.sin(aim) * L, places=4)

    def test_shot_origin_passes_through_cursor(self):
        """Aim computed at the shoulder must point at the cursor line."""
        g = self.game
        p = g.player
        cursor = (640, 300)
        p.x, p.y = 300.0, 400.0
        g.update_aim(1 / 60, cursor)
        expected = math.atan2(cursor[1] - (p.y - NS["SHOULDER_DY"]), cursor[0] - p.x)
        self.assertAlmostEqual(angle_diff_mod(p.aim - expected), 0.0, places=4)

    def test_aim_smoothing_zero_has_no_lag(self):
        g = self.game
        g.settings["aim_smoothing"] = 0
        p = g.player
        p.x, p.y = 300.0, 400.0
        g.update_aim(1 / 60, (700, 200))
        expected = math.atan2(200 - (p.y - NS["SHOULDER_DY"]), 700 - p.x)
        self.assertAlmostEqual(angle_diff_mod(p.aim - expected), 0.0, places=4)


class TestAimSeams(StageATestCase):
    def test_shortest_angle_turn_never_flips_the_long_way(self):
        smooth = NS["smooth_angle"]
        diff = NS["angle_diff"]
        self.assertAlmostEqual(diff(3.0, -3.0), 2 * math.pi - 6.0, places=5)
        cur = smooth(3.0, -3.0, 1 / 60, 50)
        self.assertLess(abs(diff(cur, -3.0)), abs(diff(3.0, -3.0)))

    def test_smooth_angle_frame_rate_independent(self):
        smooth = NS["smooth_angle"]
        a = 0.0
        for _ in range(60):
            a = smooth(a, 1.0, 1 / 60, 50)
        b = 0.0
        for _ in range(6):
            b = smooth(b, 1.0, 10 / 60, 50)
        self.assertAlmostEqual(a, b, places=2)


def angle_diff_mod(x):
    return (x + math.pi) % (2 * math.pi) - math.pi


if __name__ == "__main__":
    unittest.main(verbosity=2)
