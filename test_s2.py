"""S2 regression checks: navigation, attack tokens, stuck rescue, spawn gates.

Runs against real pygame-ce under SDL dummy (see le_harness.py). Headless,
fixed seeds, no visible window.
"""
import math
import random
import unittest

import le_harness as H

AX0, AX1, AY0, AY1 = 50, 910, 112, 604


def flood_reachable(walk, cols, rows, start):
    seen = bytearray(len(walk))
    stack = [start]
    seen[start] = 1
    while stack:
        i = stack.pop()
        c, r = i % cols, i // cols
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1),
                       (1, 1), (1, -1), (-1, 1), (-1, -1)):
            cc, rr = c + dc, r + dr
            if 0 <= cc < cols and 0 <= rr < rows:
                j = rr * cols + cc
                if walk[j] and not seen[j]:
                    if dc and dr:
                        if not walk[i + dc] or not walk[i + dr * cols]:
                            continue
                    seen[j] = 1
                    stack.append(j)
    return seen


class NavTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()
        cls.g = cls.game

    def build(self, wave):
        g = self.g
        random.seed(7)
        g.new_run()
        g.wave = wave
        g.build_arena()
        g.nav_dirty = True
        g.nav_maintain(0.5)
        return g

    def test_grid_built_and_rebuilds_when_dirty(self):
        g = self.build(1)
        self.assertGreater(sum(g.nav.walk["S"]), 100)
        self.assertGreater(len(g.nav.gates), 4)
        before = g.nav_stats["rebuilds"]
        g.nav_dirty = True
        g.nav_maintain(0.5)
        self.assertEqual(g.nav_stats["rebuilds"], before + 1)

    def test_all_arenas_fully_connected_both_classes(self):
        for wave in (1, 6, 11, 16):
            g = self.build(wave)
            for key in ("S", "L"):
                walk = g.nav.walk[key]
                cols, rows = g.nav.cols, g.nav.rows
                start = next(i for i in range(len(walk)) if walk[i])
                seen = flood_reachable(walk, cols, rows, start)
                self.assertEqual(seen.count(1), walk.count(1),
                                 "wave %d clearance %s has unreachable walkable cells" % (wave, key))

    def test_flow_field_reaches_every_walkable_cell(self):
        g = self.build(6)
        px, py = g.player.x, g.player.y
        for key in ("S", "L"):
            g.nav.compute_flow(key, px, py)
            walk = g.nav.walk[key]
            dist = g.nav.dist[key]
            self.assertIsNotNone(dist)
            for i in range(len(walk)):
                if walk[i]:
                    self.assertLess(dist[i], 1 << 30, "cell %d unreachable in flow" % i)

    def test_flow_dir_points_toward_player(self):
        g = self.build(1)
        g.nav.compute_flow("S", g.player.x, g.player.y)
        px, py = g.player.x, g.player.y
        for _ in range(40):
            x = random.uniform(AX0 + 80, AX1 - 80)
            y = random.uniform(AY0 + 40, AY1 - 30)
            d = g.nav.flow_dir("S", x, y)
            if d is None:
                continue
            self.assertAlmostEqual(math.hypot(d[0], d[1]), 1.0, places=5)
            moved = [x + d[0] * 20, y + d[1] * 20]
            self.assertLess(math.hypot(moved[0] - px, moved[1] - py),
                            math.hypot(x - px, y - py) + 30.0)

    def test_spawn_gates_reachable_and_far_from_player(self):
        g = self.build(6)
        g.phase = "fight"
        g.state = self.ns["PLAY"]
        p = g.player
        for _ in range(30):
            pos = g.edge_spawn(far=260)
            self.assertIsNotNone(pos)
            self.assertGreaterEqual(math.hypot(pos[0] - p.x, pos[1] - p.y), 250.0)
            self.assertFalse(g.solid_at(pos[0], pos[1], 14.0))
            self.assertTrue(g.nav.reachable("S", pos[0], pos[1]))

    def test_astar_finds_path_around_wall(self):
        g = self.build(1)
        p = g.player
        y = p.y
        gx = g.player.x + 240
        g.obstacles.append(("wall", p.x + 110, y - 90, 22, 180))
        g.nav_dirty = True
        g.nav_maintain(0.5)
        path = g.nav.astar("S", p.x + 30, p.y, gx, p.y)
        self.assertIsNotNone(path)
        self.assertGreater(len(path), 2)
        for wx, wy in path:
            self.assertFalse(g.solid_at(wx, wy, 8.0))

    def test_path_queue_budget(self):
        g = self.build(1)
        g.path_queue = []
        for i in range(20):
            g.request_path(self.ns["Enemy"]("crawler", 400, 300, 1), 400, 300)
        self.assertLessEqual(len(g.path_queue), 12)
        for _ in range(8):
            g.process_paths()
        self.assertEqual(len(g.path_queue), 0)


class TokenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()
        cls.g = cls.game
        random.seed(11)
        cls.g.new_run()
        cls.g.wave = 12
        cls.g.phase = "fight"

    def mk(self, kind, x, y):
        e = self.ns["Enemy"](kind, x, y, self.g.wave)
        self.g.enemies.append(e)
        return e

    def test_melee_token_cap(self):
        g = self.g
        g.enemies = []
        swarm = [self.mk("crawler", g.player.x + 60 + (i % 5) * 20, g.player.y + 40 + i * 8)
                 for i in range(12)]
        g.update_attack_tokens()
        cap = 3 + min(3, g.wave // 6)
        self.assertEqual(len(g.melee_tokens), cap)
        dists = sorted(math.hypot(e.x - g.player.x, e.y - g.player.y) for e in swarm)
        self.assertLess(dists[cap - 1], 260.0)

    def test_melee_non_tokened_vehicles_orbit(self):
        g = self.g
        g.enemies = []
        near = self.mk("crawler", g.player.x + 60, g.player.y)
        far = self.mk("crawler", g.player.x + 600, g.player.y)
        g.update_attack_tokens()
        self.assertIn(id(near), g.melee_tokens)
        self.assertNotIn(id(far), g.melee_tokens)
        wx, wy, sp = g.nav_steer(far, 1.0, 0.0, 100.0, 1 / 60, 1.0, 0.0, 600.0)
        self.assertGreater(sp, 0)
        self.assertAlmostEqual(math.hypot(wx, wy), 1.0, places=5)

    def test_ranged_token_cap_and_gating(self):
        g = self.g
        g.enemies = []
        spitters = [self.mk("spitter", g.player.x + 260 + i * 30, g.player.y + 60) for i in range(5)]
        g.update_attack_tokens()
        self.assertEqual(len(g.ranged_tokens), 3)
        g.eshots = []
        for e in spitters:
            e.shot_cd = 0.0
            e.update(1 / 60, g)
        self.assertLessEqual(len(g.eshots), 3)

    def test_stuck_rescue_triggers_in_trap(self):
        g = self.g
        g.enemies = []
        p = g.player
        p.x, p.y = 700.0, 350.0
        walls = [("wall", 300, 300, 44, 22), ("wall", 300, 334, 44, 22),
                 ("wall", 300, 322, 16, 12), ("wall", 328, 322, 16, 12)]
        g.obstacles.extend(walls)
        g.nav_dirty = True
        g.nav.rebuild(g.obstacles, g)
        g.nav.compute_flow("S", p.x, p.y)
        g.nav.compute_flow("L", p.x, p.y)
        e = self.mk("crawler", 322.0, 328.0)
        before = g.nav_stats["stuck"]
        for _ in range(90):
            e.hp = e.maxhp
            p.x, p.y = 700.0, 350.0
            e.update(1 / 30, g)
        self.assertGreater(g.nav_stats["stuck"], before, "stuck rescue never fired in the enclosed pocket")
        self.assertFalse(g.solid_at(e.x, e.y, e.r * 0.5))
        for w in walls:
            g.obstacles.remove(w)
        g.nav_dirty = True

    def test_enemies_behind_wall_reach_player(self):
        g = self.g
        g.enemies = []
        p = g.player
        p.x, p.y = 700.0, 350.0
        wall = ("wall", 560, 200, 22, 300)
        saved_obstacles = g.obstacles
        g.obstacles = [wall]
        g.nav_dirty = True
        g.nav_maintain(0.5)
        g.nav.compute_flow("S", p.x, p.y)
        g.nav.compute_flow("L", p.x, p.y)
        e = self.mk("crawler", 300.0, 350.0)
        reached = False
        for _ in range(900):
            e.update(1 / 30, g)
            e.hp = e.maxhp
            p.x, p.y = 700.0, 350.0
            if math.hypot(e.x - p.x, e.y - p.y) < 95:
                reached = True
                break
        self.assertTrue(reached, "enemy behind a wall never reached the player")
        self.assertFalse(g.solid_at(e.x, e.y, e.r * 0.5))
        g.obstacles = saved_obstacles
        g.nav_dirty = True


if __name__ == "__main__":
    unittest.main(verbosity=2)
