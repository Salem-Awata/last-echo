"""S3 regression checks: enemy state machine, per-kind behaviours, mini-boss.

Runs against real pygame-ce under SDL dummy (see le_harness.py).
"""
import math
import random
import unittest

import le_harness as H


class StateMachineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()
        cls.g = cls.game
        cls.EST = cls.ns
        random.seed(21)
        cls.g.new_run()
        cls.g.wave = 6
        cls.g.phase = "fight"

    def mk(self, kind, x, y):
        e = self.ns["Enemy"](kind, x, y, self.g.wave)
        self.g.enemies.append(e)
        return e

    def test_idle_then_detect_then_pursue(self):
        g, p = self.g, self.g.player
        g.obstacles = []
        p.x, p.y = 180.0, 170.0
        e = self.mk("crawler", 860.0, 580.0)
        e.update(1 / 30, g)
        self.assertEqual(e.est, self.ns["EST_IDLE"])
        e.x, e.y = p.x + 150.0, p.y
        for _ in range(3):
            e.update(1 / 30, g)
        self.assertEqual(e.est, self.ns["EST_DETECT"])
        for _ in range(30):
            e.update(1 / 30, g)
        self.assertEqual(e.est, self.ns["EST_PURSUE"])
        self.g.enemies.remove(e)

    def test_memory_keeps_pursuit_two_seconds(self):
        g, p = self.g, self.g.player
        e = self.mk("crawler", p.x + 150.0, p.y)
        for _ in range(20):
            e.update(1 / 30, g)
        self.assertEqual(e.est, self.ns["EST_PURSUE"])
        wall = ("wall", p.x + 75.0, 60.0, 22, 660)  # spans the arena: faster STALKER can no longer round it
        g.obstacles = [wall]
        for _ in range(40):
            e.update(1 / 30, g)
            self.assertIn(e.est, (self.ns["EST_PURSUE"], self.ns["EST_ATTACK"]))
        for _ in range(90):
            e.update(1 / 30, g)
        self.assertEqual(e.est, self.ns["EST_IDLE"], "memory should expire after ~2 s without LOS")
        self.g.enemies.remove(e)

    def test_stunned_state_halts_movement(self):
        g, p = self.g, self.g.player
        g.obstacles = []
        e = self.mk("crawler", p.x + 120.0, p.y)
        e.stun_t = 0.5
        pos = (e.x, e.y)
        for _ in range(6):
            e.update(1 / 30, g)
        self.assertEqual(e.est, self.ns["EST_STUN"])
        self.assertLess(math.hypot(e.x - pos[0], e.y - pos[1]), 2.0)
        self.g.enemies.remove(e)


class BehaviourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()
        cls.g = cls.game
        random.seed(22)
        cls.g.new_run()
        cls.g.wave = 9
        cls.g.phase = "fight"

    def mk(self, kind, x, y):
        e = self.ns["Enemy"](kind, x, y, self.g.wave)
        self.g.enemies.append(e)
        return e

    def test_brute_never_charges_without_clear_lane(self):
        g, p = self.g, self.g.player
        p.x, p.y = 480.0, 358.0
        e = self.mk("brute", p.x + 260.0, p.y)
        e.st = 0.0
        e.speed = 0.01
        wall = ("wall", p.x + 130.0, 112.0, 22, 500)
        g.obstacles = [wall]
        charged = False
        for _ in range(120):
            e.hp = e.maxhp
            e.update(1 / 30, g)
            if e.state in ("wind", "charge"):
                charged = True
                break
        self.assertFalse(charged, "brute charged through a wall")
        self.g.enemies.remove(e)

    def test_brute_charges_clear_lane_and_stuns_on_wall(self):
        g, p = self.g, self.g.player
        g.obstacles = []
        e = self.mk("brute", p.x - 300.0, p.y)
        e.st = 0.0
        p.x, p.y = 700.0, 358.0
        e.x, e.y = 400.0, 358.0
        entered = False
        for _ in range(120):
            e.hp = e.maxhp
            p.x, p.y = 700.0, 358.0
            e.update(1 / 30, g)
            if e.state == "wind":
                entered = True
                break
        self.assertTrue(entered, "brute never wound up a charge with a clear lane")
        block = ("wall", 480.0, 300.0, 22, 120)
        g.obstacles = [block]
        stunned = False
        for _ in range(120):
            e.hp = e.maxhp
            p.x, p.y = 700.0, 358.0
            e.update(1 / 30, g)
            if e.stun_t > 0:
                stunned = True
                break
        self.assertTrue(stunned, "brute charge into a wall never stunned")
        self.assertGreaterEqual(e.stun_t, 1.1)
        self.g.enemies.remove(e)

    def test_ranger_never_fires_without_los(self):
        g, p = self.g, self.g.player
        p.x, p.y = 480.0, 358.0
        e = self.mk("spitter", p.x + 260.0, p.y)
        e.shot_cd = 0.0
        g.ranged_tokens = {id(e)}
        wall = ("wall", p.x + 120.0, 112.0, 22, 500)
        g.obstacles = [wall]
        g.eshots = []
        for _ in range(90):
            e.hp = e.maxhp
            e.update(1 / 30, g)
        self.assertEqual(len(g.eshots), 0, "ranger fired without line of sight")
        g.obstacles = []
        g.eshots = []
        for _ in range(60):
            e.hp = e.maxhp
            e.update(1 / 30, g)
            if g.eshots:
                break
        self.assertGreater(len(g.eshots), 0, "ranger with LOS and token never fired")
        self.g.enemies.remove(e)

    def test_rangers_reserve_distinct_spots(self):
        g, p = self.g, self.g.player
        g.enemies = []
        spots = []
        for i in range(3):
            e = self.mk("spitter", p.x + 300 + i * 40, p.y + 40)
            e.spot = None
            e.spot_t = 0.0
            spot = e._pick_ranger_spot(g, p)
            self.assertIsNotNone(spot)
            self.assertFalse(g.solid_at(spot[0], spot[1], 10.0))
            spots.append((int(spot[0] // 20), int(spot[1] // 20)))
            g.ranger_spots.add(spots[-1])
        self.assertEqual(len(set(spots)), 3, "ranger spot reservation not respected")

    def test_marksman_tracks_then_locks(self):
        g, p = self.g, self.g.player
        e = self.mk("sniper", p.x + 300.0, p.y)
        e.state, e.st = "aim", 1.0
        e.cx = 0.0
        p.x, p.y = e.x + 300.0, e.y - 200.0
        tracked = None
        for _ in range(20):
            e.update(1 / 30, g)
            if e.st <= 0.35:
                break
            tracked = e.cx
        locked = e.cx
        p.x, p.y = e.x + 300.0, e.y + 200.0
        for _ in range(8):
            e.update(1 / 30, g)
            if e.state != "aim":
                break
        if e.state == "aim" and e.st <= 0.35:
            self.assertEqual(e.cx, locked, "marksman angle moved after the 0.35 s lock")
        self.assertIsNotNone(tracked)
        self.g.enemies.remove(e)

    def test_phantom_never_blinks_inside_a_wall(self):
        g, p = self.g, self.g.player
        e = self.mk("phantom", p.x + 200.0, p.y)
        e.state, e.st = "blink_wind", 0.01
        ring = [("wall", p.x + 60.0, p.y - 160.0, 200, 22),
                ("wall", p.x + 60.0, p.y + 140.0, 200, 22),
                ("wall", p.x + 238.0, p.y - 160.0, 22, 322)]
        g.obstacles = list(ring)
        for _ in range(10):
            e.hp = e.maxhp
            e.update(1 / 30, g)
            if e.state != "blink_wind":
                break
        if e.state in ("slash", "walk"):
            self.assertFalse(g.solid_at(e.x, e.y, e.r * 0.5), "phantom blinked inside a wall")
        self.g.enemies.remove(e)

    def test_ravager_combo_and_retreat(self):
        g, p = self.g, self.g.player
        g.obstacles = []
        p.x, p.y = 480.0, 358.0
        e = self.mk("ravager", p.x + 70.0, p.y)
        e.shot_cd = 0.0
        p.hp = 100
        p.shield = 0
        p.inv = 0.0
        p.dash_inv = 0.0
        p.dash_t = 0.0
        hits = 0
        last_hp = p.hp
        state_seen = set()
        for _ in range(150):
            e.hp = e.maxhp
            e.update(1 / 30, g)
            state_seen.add(e.state)
            if p.hp < last_hp:
                hits += 1
                last_hp = p.hp
                p.hp = 100
            if e.state == "retreat":
                break
        self.assertIn("combo_wind", state_seen)
        self.assertIn("combo", state_seen)
        self.assertGreaterEqual(hits, 1, "ravager combo never connected at point-blank")
        self.g.enemies.remove(e)


class MiniBossTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()
        cls.g = cls.game
        random.seed(23)
        cls.g.new_run()
        cls.g.wave = 7
        cls.g.phase = "fight"

    def test_plate_absorbs_damage_until_broken(self):
        g = self.g
        e = self.ns["Enemy"]("brute", 480.0, 300.0, 7)
        e.plate_hp = 98.0
        e.miniboss = True
        g.hit_enemy(e, 30.0, 1.0, 0.0)
        self.assertEqual(e.plate_hp, 68.0)
        self.assertEqual(e.hp, e.maxhp, "plate should absorb all damage")
        g.hit_enemy(e, 100.0, 1.0, 0.0)
        self.assertEqual(e.plate_hp, 0.0)
        self.assertLess(e.hp, e.maxhp, "overflow damage should carry after the plate breaks")
        self.assertGreaterEqual(e.stun_t, 0.7)
        self.assertEqual(e.est, self.ns["EST_STUN"])

    def test_heavy_hit_stuns_normal_enemy(self):
        g = self.g
        e = self.ns["Enemy"]("crawler", 480.0, 300.0, 7)
        g.hit_enemy(e, 30.0, 1.0, 0.0)
        self.assertGreater(e.stun_t, 0.3)
        e.update(1 / 60, g)
        self.assertEqual(e.est, self.ns["EST_STUN"])

    def test_vulnerable_window_amplifies_damage(self):
        g = self.g
        e = self.ns["Enemy"]("phantom", 480.0, 300.0, 7)
        e.vuln_t = 0.5
        base = e.hp
        g.hit_enemy(e, 10.0, 1.0, 0.0)
        self.assertAlmostEqual(base - e.hp, 15.0, places=5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
