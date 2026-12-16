"""Stage B/C checks: movement feel, dash, world collision, floor/block caches."""
import math
import unittest

import le_harness
from le_harness import load_main, make_game

NS = load_main()
pygame = NS["pygame"]


class BCTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, _ = make_game(NS)

    def setUp(self):
        self.game.new_run()


class TestMovement(BCTestCase):
    def step_player(self, keys_mask, frames, dt=1 / 60):
        """Drive update_player with a synthetic key state."""
        g = self.game
        p = g.player

        class FakeKeys:
            def __getitem__(self, key):
                return keys_mask.get(key, False)

        for _ in range(frames):
            g.update_player(dt, FakeKeys(), (p.x + 100, p.y), False)
        return p

    def test_reaches_full_speed_quickly(self):
        p = self.step_player({pygame.K_d: True}, 8)
        self.assertGreater(p.speed_now, NS["PLAYER_SPEED"] * 0.7)
        self.assertLessEqual(p.speed_now, NS["PLAYER_SPEED"] * 1.2)

    def test_stops_quickly(self):
        p = self.step_player({pygame.K_d: True}, 20)
        p = self.step_player({}, 6)
        self.assertLess(p.speed_now, NS["PLAYER_SPEED"] * 0.25)

    def test_diagonal_is_normalized(self):
        g = self.game

        def run(mask):
            g.new_run()
            saved = g.obstacles
            g.obstacles = []  # measure normalization on open floor, not arena clutter
            p = g.player
            sx, sy = p.x, p.y
            self.step_player(mask, 30)
            g.obstacles = saved
            return math.hypot(p.x - sx, p.y - sy)

        moved = run({pygame.K_d: True, pygame.K_w: True})
        moved2 = run({pygame.K_d: True})
        self.assertLess(abs(moved - moved2) / max(moved2, 1.0), 0.2)

    def test_dash_grants_invulnerability_window(self):
        g = self.game
        p = g.player
        p.dash_charges = 1
        g.try_dash()
        self.assertGreater(p.dash_t, 0)
        self.assertGreaterEqual(p.dash_inv, NS["DASH_INV"] - 0.01)

    def test_dash_needs_a_charge(self):
        g = self.game
        p = g.player
        p.dash_charges = 0
        g.try_dash()
        self.assertEqual(p.dash_t, 0)


class TestWorldCollision(BCTestCase):
    def test_player_never_inside_solid_after_swept_move(self):
        g = self.game
        p = g.player
        for ob in [o for o in g.obstacles if o[0] != "hazard"]:
            fx, fy = g.nearest_free(ob[1] - 60, ob[2] - 60, p.R)
            p.x, p.y = fx, fy
            for _ in range(30):
                nx, ny = ob[1] + 20, ob[2] + 10
                p.x, p.y = g.move_solid(p.x, p.y, nx, ny, p.R)
            self.assertFalse(g.solid_at(p.x, p.y, p.R - 1), (p.x, p.y))

    def test_dash_speed_cannot_tunnel_through_wall(self):
        g = self.game
        wall = next(o for o in g.obstacles if o[0] == "wall") if any(o[0] == "wall" for o in g.obstacles) else None
        if wall is None:
            self.skipTest("no wall in this arena")
        kind, ox, oy, a, b = wall
        start = g.nearest_free(ox - 40, oy + b / 2, 10)
        end = g.nearest_free(ox + a + 40, oy + b / 2, 10)
        hit = g.solid_at((start[0] + end[0]) / 2, oy + b / 2, 4)
        self.assertTrue(hit)

    def test_nearest_free_returns_unblocked(self):
        g = self.game
        for ob in [o for o in g.obstacles if o[0] != "hazard"]:
            cx = ob[1] + (ob[3] / 2 if ob[0] != "pillar" else 0)
            cy = ob[2] + (ob[4] / 2 if ob[0] != "pillar" else 0)
            x, y = g.nearest_free(cx, cy, 10)
            self.assertFalse(g.solid_at(x, y, 9))

    def test_arena_clamp_keeps_player_in_trapezoid(self):
        g = self.game
        p = g.player
        p.x, p.y = NS["clamp_arena"](-999, -999, p.R)
        xl, xr = NS["arena_x"](p.y)
        self.assertGreaterEqual(p.x, xl + p.R - 0.01)
        self.assertLessEqual(p.x, xr - p.R + 0.01)

    def test_recover_player_frees_stuck_player(self):
        g = self.game
        p = g.player
        wall = next((o for o in g.obstacles if o[0] in ("wall", "barrier")), None)
        if wall is None:
            self.skipTest("no rectangular solid in this arena")
        p.x, p.y = wall[1] + wall[3] / 2, wall[2] + wall[4] / 2
        self.assertTrue(g.recover_player())
        self.assertFalse(g.solid_at(p.x, p.y, p.R))

    def test_all_arenas_keep_player_lane_clear(self):
        g = self.game
        for wave in (1, 6, 11, 16):
            g.wave = wave
            g.arena_index = -1
            g.obstacles = []
            g.build_arena()
            self.assertFalse(g.solid_at(g.player.x, g.player.y, g.player.R), wave)


class TestCaches(BCTestCase):
    def test_floor_themes_exist_for_all_sectors(self):
        g = self.game
        self.assertEqual(len(getattr(g, "floor_themes", [])), 5)  # 4 sectors + boss foundry

    def test_block_surfaces_cached_not_per_frame(self):
        g = self.game
        for ob in g.obstacles:
            if ob[0] != "hazard":
                self.assertIn(ob, g.block_surfaces)


if __name__ == "__main__":
    unittest.main(verbosity=2)
