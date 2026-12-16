"""S4 regression checks: redesigned arenas, destructible clusters, hazards, floor decals, steam vents.

Runs against real pygame-ce under SDL dummy (see le_harness.py). Headless, fixed seeds.
"""
import random
import unittest

import le_harness as H


class ArenaLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()
        cls.g = cls.game

    def build(self, wave):
        g = self.g
        random.seed(11)
        g.new_run()
        g.wave = wave
        g.build_arena()
        g.nav_dirty = True
        g.nav_maintain(0.5)
        return g

    def test_composition_rules_per_arena(self):
        for wave in (1, 6, 11, 16):
            g = self.build(wave)
            kinds = [ob[0] for ob in g.obstacles]
            covers = kinds.count("cover")
            hazards = kinds.count("hazard")
            barrels = [ob for ob in g.obstacles if ob[0] == "destructible" and g.destructibles[ob]["explosive"]]
            walls = [ob for ob in g.obstacles if ob[0] == "wall"]
            lane = [ob for ob in walls
                    if self.ns["arena_map_x"](250) <= ob[1] <= self.ns["arena_map_x"](700)
                    and self.ns["arena_map_y"](200) <= ob[2] <= self.ns["arena_map_y"](520)]
            self.assertGreaterEqual(covers, 3, "wave %d needs 3+ cover" % wave)
            self.assertLessEqual(covers, 5)
            self.assertGreaterEqual(hazards, 1)
            self.assertLessEqual(hazards, 2)
            self.assertGreaterEqual(len(barrels), 2, "wave %d needs an explosive barrel cluster" % wave)
            self.assertGreaterEqual(len(lane), 2, "wave %d needs a central lane structure" % wave)
            self.assertLessEqual(len(g.obstacles), self.ns["MAX_OBSTACLES"])

    def test_destructible_clusters_have_hp_and_explosive_flags(self):
        g = self.build(1)
        for ob, info in g.destructibles.items():
            self.assertGreater(info["hp"], 0)
            self.assertEqual(info["explosive"], ob[3] <= self.ns["BARREL_MAX_W"])

    def test_no_obstacle_on_player_spawn_or_arena_center(self):
        g = self.build(6)
        p = g.player
        cx, cy = self.ns["W"] / 2, (self.ns["AY0"] + self.ns["AY1"]) / 2
        for x, y in ((p.x, p.y), (cx, cy)):
            for ob in g.obstacles:
                if ob[0] == "hazard":
                    continue
                bx0, by0, a, b = ob[1], ob[2], ob[3], ob[4]
                nearest_x = max(bx0, min(x, bx0 + a))
                nearest_y = max(by0, min(y, by0 + b))
                self.assertGreater((nearest_x - x) ** 2 + (nearest_y - y) ** 2, 60.0 ** 2,
                                   "obstacle %r overlaps spawn/center clearance" % (ob,))

    def test_floor_themes_cache_all_four_and_are_deterministic(self):
        g = self.g
        floors = getattr(g, "floor_themes", None)
        self.assertIsNotNone(floors)
        self.assertEqual(len(floors), 5)  # 4 sectors + boss foundry
        for f in floors:
            self.assertEqual(f.get_size(), (self.ns["W"], self.ns["H"]))
        rebuilt = self.ns["build_floor"](0)
        same = all(floors[0].get_at((x, 300)) == rebuilt.get_at((x, 300)) for x in range(0, self.ns["W"], 37))
        self.assertTrue(same, "build_floor(0) should be deterministic (seeded decals)")

    def test_steam_vents_emit_capped_particles(self):
        g = self.build(1)
        vents = self.ns["STEAM_VENTS"]
        self.assertEqual(len(vents), 3)
        g.particles = []
        g.fx_quality = 1.0
        MAX_PARTICLES = self.ns["MAX_PARTICLES"]
        g.update_world(1 / 30)
        g.update_world(1 / 30)
        self.assertGreater(len(g.particles), 0, "vents should emit steam particles")
        for _ in range(400):
            g.update_world(1 / 30)
            self.assertLessEqual(len(g.particles), MAX_PARTICLES)
        for pt in list(g.particles)[:20]:
            self.assertEqual(pt.color, (150, 160, 185))

    def test_vents_disabled_when_fx_quality_low(self):
        g = self.build(1)
        g.particles = []
        g.fx_quality = 0.3
        g.vent_t = 0.0
        g.update_world(1 / 30)
        g.update_world(1 / 30)
        self.assertEqual(len([pt for pt in g.particles if pt.color == (150, 160, 185)]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
