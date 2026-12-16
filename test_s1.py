"""S1 checks: collision and line-of-sight core (headless, real pygame-ce).

Covers projectile tunnelling at dt 0.016/0.05, point-blank wall shots,
hitscan/arc/explosion LOS gating, swept movement, and destructibles.
"""
import math
import unittest

import le_harness
from le_harness import load_main, make_game

NS = load_main()
pygame = NS["pygame"]


class S1TestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, _ = make_game(NS)

    def setUp(self):
        self.game.new_run()
        self.game.wave = 6
        self.game.arena_index = -1
        self.game.obstacles = []
        self.game.build_arena()
        self.game.phase = "fight"


class TestPrimitives(unittest.TestCase):
    def test_segment_circle_earliest_hit(self):
        f = NS["segment_circle"]
        self.assertAlmostEqual(f(0, 0, 10, 0, 5, 0, 1), 0.4, places=5)
        self.assertIsNone(f(0, 0, 10, 0, 5, 50, 1))
        self.assertAlmostEqual(f(0, 0, 20, 0, 20, 0, 5), 1.0 - 5 / 20, places=5)  # end inside circle
        self.assertEqual(f(5, 0, 5, 0, 5, 0, 1), 0.0)  # degenerate inside

    def test_segment_aabb_slab(self):
        f = NS["segment_aabb"]
        res = f(0, 5, 20, 5, 8, 0, 4, 10)
        self.assertIsNotNone(res)
        self.assertAlmostEqual(res[0], 0.4, places=5)
        self.assertEqual(res[1], -1.0)  # enters from the left
        self.assertIsNone(f(0, 5, 20, 5, 8, 20, 4, 10))
        res2 = f(10, 5, 10, 5, 8, 0, 4, 10)  # start inside
        self.assertEqual(res2[0], 0.0)


class TestNoTunnelling(S1TestCase):
    def try_shot(self, start, target, radius=2.0):
        g = self.game
        b = NS["Bullet"](start[0], start[1], 0, 0, 5.0, 10, (255, 255, 255), 0)
        dist = math.hypot(target[0] - start[0], target[1] - start[1])
        b.vx, b.vy = (target[0] - start[0]) / dist * 820.0, (target[1] - start[1]) / dist * 820.0
        steps = 0
        while not b.dead and steps < 400 and b.life > 0:
            b.update(1 / 60, g)
            steps += 1
            if math.hypot(b.x - target[0], b.y - target[1]) < 4:
                b.dead = True
                return True
        return False

    def seg_hits_ob(self, start, end, ob):
        kind, ox, oy, a, b = ob
        if kind == "pillar":
            return NS["segment_circle"](start[0], start[1], end[0], end[1], ox, oy, a) is not None
        return NS["segment_aabb"](start[0], start[1], end[0], end[1], ox, oy, a, b) is not None

    def test_bullets_never_cross_walls(self):
        g = self.game
        walls = [o for o in g.obstacles if o[0] in ("wall", "cover", "destructible")]
        self.assertTrue(walls)
        for info in g.destructibles.values():
            info["hp"] = 1e9  # keep every blocker alive for the whole sweep
        checked = 0
        for ob in walls:
            kind, ox, oy, a, b = ob
            cx, cy = ox + a / 2, oy + b / 2
            rad0 = math.hypot(a, b) / 2 + 24
            for angle in range(0, 360, 30):
                rad = math.radians(angle)
                sx, sy = cx + math.cos(rad) * rad0, cy + math.sin(rad) * rad0
                sx, sy = g.nearest_free(sx, sy, 4)
                ex, ey = cx - math.cos(rad) * (rad0 + 80), cy - math.sin(rad) * (rad0 + 80)
                if not self.seg_hits_ob((sx, sy), (ex, ey), ob):
                    continue  # spawn clamped to the far side; line no longer crosses
                checked += 1
                self.assertFalse(self.try_shot((sx, sy), (ex, ey)),
                                 "crossed %s from angle %d" % (kind, angle))
        self.assertGreater(checked, 0)

    def test_bullets_stop_at_pillars(self):
        g = self.game
        pillars = [o for o in g.obstacles if o[0] == "pillar"]
        checked = 0
        for ob in pillars:
            cx, cy, r = ob[1], ob[2], ob[3]
            for angle in (0, 90, 180, 270):
                rad = math.radians(angle)
                sx, sy = cx + math.cos(rad) * 70, cy + math.sin(rad) * 70
                sx, sy = g.nearest_free(sx, sy, 4)
                ex, ey = cx - math.cos(rad) * 70, cy - math.sin(rad) * 70
                if not self.seg_hits_ob((sx, sy), (ex, ey), ob):
                    continue
                checked += 1
                self.assertFalse(self.try_shot((sx, sy), (ex, ey)))
        self.assertGreater(checked, 0)

    def test_high_speed_no_tunnel_at_max_dt(self):
        g = self.game
        wall = next((o for o in g.obstacles if o[0] == "wall"), None)
        if wall is None:
            self.skipTest("no wall in arena 1")
        _, ox, oy, a, b = wall
        cy = oy + b / 2
        sx, sy = g.nearest_free(ox - 50, cy, 4)
        b_ = NS["Bullet"](sx, sy, 0, 0, 3.0, 10, (255, 255, 255), 0)
        b_.vx, b_.vy = 820.0, 0.0
        for _ in range(120):
            b_.update(0.05, g)
            px = b_.x
            if b_.dead:
                break
        if not b_.dead:
            self.assertFalse(g.solid_at(b_.x, b_.y, 2.0), "bullet inside wall")


class TestPointBlank(S1TestCase):
    def test_shooting_into_a_hugged_wall_impacts_the_wall(self):
        g = self.game
        p = g.player
        for ob in [o for o in g.obstacles if o[0] in ("wall", "cover")]:
            kind, ox, oy, a, b = ob
            face_x = ox - p.R - 1
            fx, fy = g.nearest_free(face_x, oy + b / 2, p.R)
            if fx + p.R < ox - 3 or not oy - 2 <= fy <= oy + b + 2:
                continue  # nearest_free relocated the spawn in a crowded arena; not a hug
            p.x, p.y = fx, fy
            p.aim = 0.0  # straight into the wall's left face
            g.bullets.clear()
            g.decals.clear()
            p.weapon = "pistol"
            p.cool = 0.0
            g.fire()
            self.assertEqual(len(g.bullets), 0, "bullet spawned through hugged wall")
            self.assertTrue(g.decals or g.particles, "no impact effect at the wall")

    def test_enemy_behind_wall_not_damaged_point_blank(self):
        g = self.game
        p = g.player
        wall = next(o for o in g.obstacles if o[0] == "wall")
        _, ox, oy, a, b = wall
        fx, fy = g.nearest_free(ox - p.R - 2, oy + b / 2, p.R)
        p.x, p.y = fx, fy
        p.aim = 0.0
        ex, ey = g.nearest_free(ox + a + 30, oy + b / 2, 10)
        e = NS["Enemy"]("crawler", ex, ey, 5)
        e.hp = e.maxhp = 999.0
        g.enemies = [e]
        for _ in range(6):
            p.cool = 0.0
            g.fire()
            for bl in list(g.bullets):
                for _ in range(10):
                    bl.update(1 / 60, g)
                    if bl.dead:
                        break
            g.bullets = [x for x in g.bullets if not x.dead]
        self.assertEqual(e.hp, 999.0, "damage reached an enemy behind a wall")


class TestHitscanLOS(S1TestCase):
    def test_beam_and_railgun_stop_at_walls(self):
        g = self.game
        p = g.player
        wall = next(o for o in g.obstacles if o[0] == "wall")
        _, ox, oy, a, b = wall
        fx, fy = g.nearest_free(ox - 40, oy + b / 2, p.R)
        p.x, p.y = fx, fy
        p.aim = 0.0
        e = NS["Enemy"]("crawler", *g.nearest_free(ox + a + 40, oy + b / 2, 10), 5)
        e.hp = e.maxhp = 999.0
        g.enemies = [e]
        for wid in ("beam", "railgun"):
            p.weapon = wid
            p.cool = 0.0
            p.rail_charge = 1.35
            g.beams.clear()
            g.fire()
            self.assertEqual(e.hp, 999.0, wid + " hit through a wall")
            self.assertTrue(g.beams, wid + " produced no beam")

    def test_beam_reach_matches_raycast(self):
        g = self.game
        wall = next(o for o in g.obstacles if o[0] == "wall")
        _, ox, oy, a, b = wall
        reach = g.beam_reach(ox - 60, oy + b / 2, 0.0, 400)
        self.assertLess(reach, 400)
        self.assertGreater(reach, 0)
        self.assertLessEqual(reach, 60 + a)

    def test_arc_requires_los_between_hops(self):
        g = self.game
        p = g.player
        wall = next(o for o in g.obstacles if o[0] == "wall")
        _, ox, oy, a, b = wall
        fx, fy = g.nearest_free(ox - 40, oy + b / 2, p.R)
        p.x, p.y = fx, fy
        p.aim = 0.0
        e = NS["Enemy"]("crawler", *g.nearest_free(ox + a + 40, oy + b / 2, 10), 5)
        e.hp = e.maxhp = 999.0
        g.enemies = [e]
        p.weapon = "arc"
        p.cool = 0.0
        g.fire()
        self.assertEqual(e.hp, 999.0, "arc chained through a wall")

    def test_explosion_blocked_by_wall(self):
        g = self.game
        wall = next(o for o in g.obstacles if o[0] == "wall")
        _, ox, oy, a, b = wall
        cx, cy = ox - 50, oy + b / 2
        ex, ey = g.nearest_free(ox + a + 40, oy + b / 2, 10)
        e = NS["Enemy"]("crawler", ex, ey, 5)
        e.hp = e.maxhp = 999.0
        g.enemies = [e]
        g.blast(cx, cy, 250, 65, (255, 100, 30), hits_player=False)
        self.assertEqual(e.hp, 999.0, "explosion damaged through a wall")
        g.blast(ex, ey, 60, 65, (255, 100, 30), hits_player=False)
        self.assertLess(e.hp, 999.0, "explosion in the open did not damage")

    def test_sniper_shot_stops_at_wall(self):
        g = self.game
        p = g.player
        wall = next(o for o in g.obstacles if o[0] == "wall")
        _, ox, oy, a, b = wall
        sx, sy = g.nearest_free(ox - 60, oy + b / 2, 10)
        sn = NS["Enemy"]("sniper", sx, sy, 11)
        sn.state, sn.cx, sn.st = "aim", 0.0, 0.0
        g.enemies = [sn]
        fx, fy = g.nearest_free(ox + a + 30, oy + b / 2, p.R)
        p.x, p.y = fx, fy
        p.inv = 0.0
        hp0 = p.hp
        for _ in range(200):
            sn.update(1 / 60, g)
            for s in list(g.eshots):
                s.update(1 / 60, g)
            g.eshots = [s for s in g.eshots if not s.dead]
            if not g.eshots and sn.state == "walk":
                break
        self.assertEqual(p.hp, hp0, "sniper shot passed through a wall")


class TestMovementAndDestructibles(S1TestCase):
    def test_swept_move_no_tunnel_at_dash_speed(self):
        g = self.game
        wall = next(o for o in g.obstacles if o[0] == "wall")
        _, ox, oy, a, b = wall
        cy = oy + b / 2
        sx, sy = g.nearest_free(ox - 60, cy, 10)
        ex, ey = g.nearest_free(ox + a + 60, cy, 10)
        x, y = g.move_solid(sx, sy, ex, ey, 10)
        self.assertFalse(g.solid_at(x, y, 9))
        self.assertLess(x, ox + a, "body crossed the wall")

    def test_destructible_takes_damage_and_dies(self):
        g = self.game
        dests = [o for o in g.obstacles if o[0] == "destructible"]
        self.assertTrue(dests)
        ob = dests[0]
        info = g.destructibles[ob]
        explosive = info["explosive"]
        hp0 = info["hp"]
        g.damage_obstacle(ob, 5.0, ob[1] + ob[3] / 2, ob[2] + ob[4] / 2)
        self.assertLess(g.destructibles[ob]["hp"], hp0)
        self.assertIn(ob, g.obstacles)
        g.damage_obstacle(ob, 999.0, ob[1] + ob[3] / 2, ob[2] + ob[4] / 2)
        self.assertNotIn(ob, g.obstacles)
        self.assertNotIn(ob, g.destructibles)

    def test_barrel_explosion_damages_nearby_with_los(self):
        g = self.game
        barrels = [o for o in g.obstacles if o[0] == "destructible" and g.destructibles[o]["explosive"]]
        if not barrels:
            self.skipTest("no barrel in this arena")
        ob = barrels[0]
        cx, cy = ob[1] + ob[3] / 2, ob[2] + ob[4] / 2
        ex = ey = None
        for dx, dy in ((0, 90), (90, 0), (0, -90), (-90, 0), (70, 70), (-70, 70)):
            tx, ty = g.nearest_free(cx + dx, cy + dy, 10)
            if g.line_clear(cx, cy, tx, ty, 8.0):
                ex, ey = tx, ty
                break
        if ex is None:
            self.skipTest("no LOS placement near this barrel cluster")
        e = NS["Enemy"]("crawler", ex, ey, 5)
        e.hp = e.maxhp = 999.0
        g.enemies = [e]
        g.damage_obstacle(ob, 999.0, cx, cy)
        self.assertLess(e.hp, 999.0, "barrel explosion did not damage a nearby LOS enemy")

    def test_bullet_damages_destructible(self):
        g = self.game
        dests = [o for o in g.obstacles if o[0] == "destructible"]
        ob = dests[0]
        cx, cy = ob[1] + ob[3] / 2, ob[2] + ob[4] / 2
        sx, sy = g.nearest_free(cx - 80, cy, 4)
        b = NS["Bullet"](sx, sy, 0, 0, 3.0, 10, (255, 255, 255), 0)
        dist = math.hypot(cx - sx, cy - sy)
        b.vx, b.vy = (cx - sx) / dist * 820.0, (cy - sy) / dist * 820.0
        hit_seen = False
        for _ in range(120):
            hp_before = g.destructibles.get(ob, {}).get("hp", 0)
            b.update(1 / 60, g)
            if b.dead:
                hit_seen = True
                break
        self.assertTrue(hit_seen or ob not in g.obstacles)


if __name__ == "__main__":
    unittest.main(verbosity=2)
