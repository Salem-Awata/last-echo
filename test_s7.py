"""S7 regression: wave-20 boss paths, defeat-to-shop progression, perf budgets.

Runs against real pygame-ce under SDL dummy drivers via le_harness.
"""
import time
import unittest

import le_harness as lh
from le_harness import load_main, make_game

NS = load_main()
Enemy = NS["Enemy"]
PLAY = NS["PLAY"]


class S7Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = make_game(NS)

    def setUp(self):
        g = self.game
        g.state = PLAY
        g.phase = "fight"
        g.paused = False
        g.hitstop_frames = 0
        g.slowmo_t = 0.0
        g.white_flash_t = 0.0
        g.wave = 20
        g.boss_wave = True
        g.enemies = []
        g.bullets = []
        g.eshots = []
        g.markers = []
        g.spawn_queue = []
        g.dynamic_hazards = []
        g.boss_barriers = []
        g.obstacles = []
        g.destructibles = {}
        g.block_surfaces = {}
        g.nav_dirty = True
        p = g.player
        p.alive = True
        p.hp = p.max_hp
        p.x, p.y = 480.0, 520.0
        p.inv = 0.0

    def step(self, g, n=1, dt=1 / 30):
        for _ in range(n):
            g.update(dt)

    def fresh_boss(self, g, wave=20):
        b = Enemy("architect", 480.0, 300.0, wave)
        g.enemies = [b]
        g.boss_ref = b
        g.boss_intro_t = 0.0
        g.boss_banner_t = 0.0
        b.bsm, b.st, b.drop_k = "search", 0.0, 0.0
        g.wave_total = 1
        g.kills = 0
        return b

    def test_wave20_phase_transitions_and_defensive(self):
        g = self.game
        b = self.fresh_boss(g)
        b.hp = b.maxhp * (2.0 / 3.0) - 1.0
        self.step(g, 2)
        self.assertEqual(b.boss_phase, 2, "wave-20 boss enters P2 at 66%")
        self.assertEqual(b.bsm, "defensive")
        self.assertTrue(b.shield_on)
        conduits = [ob for ob in g.obstacles
                    if ob[0] == "destructible" and g.destructibles.get(ob, {}).get("conduit")]
        self.assertEqual(len(conduits), 2, "two conduits on wave 20")
        for ob in conduits:
            g.damage_obstacle(ob, 999.0, ob[1] + 17, ob[2] + 15)
        self.step(g, 1)
        self.assertEqual(b.bsm, "staggered")
        self.step(g, int(2.2 * 30))
        self.assertEqual(b.bsm, "search", "stagger ends back into search")
        b.hp = b.maxhp / 3.0 - 1.0
        self.step(g, 2)
        self.assertEqual(b.boss_phase, 3, "wave-20 boss enters P3 at 33%")
        self.assertFalse(b.shield_on)

    def test_defeat_progresses_to_shop(self):
        g = self.game
        b = self.fresh_boss(g, wave=10)
        g.wave = 10
        g.hit_enemy(b, b.hp + 10.0, 0.0, 1.0)
        self.assertTrue(b.defeat_started)
        g.player.inv = 999.0
        reached = False
        for _ in range(int(16.0 * 30)):
            self.step(g, 1)
            if g.phase == "shop":
                reached = True
                break
        self.assertTrue(reached, "boss defeat + clear flows into the shop")
        self.assertEqual(g.kills, 1)

    def test_nav_rebuild_under_2ms(self):
        g = self.game
        g.nav_dirty = True
        t0 = time.perf_counter()
        g.nav.rebuild(g.obstacles, g)
        ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(ms, 2.0, "nav rebuild should stay under 2 ms (got %.2f ms)" % ms)

    def test_melee_token_cap(self):
        g = self.game
        p = g.player
        p.x, p.y = 480.0, 400.0
        g.enemies = []
        for i in range(8):
            e = Enemy("crawler", 480.0 + (i - 3.5) * 22.0, 420.0, 12)
            e.est = NS["EST_PURSUE"]
            e.react_t = 0.0
            g.enemies.append(e)
        cap = 3 + min(3, g.wave // 6)
        self.step(g, 120)
        attackers = sum(1 for e in g.enemies
                        if not e.dead and e.est == NS["EST_ATTACK"]
                        and (e.x - p.x) ** 2 + (e.y - p.y) ** 2 < 90.0 ** 2)
        self.assertLessEqual(attackers, cap,
                             "melee attackers within 90 px stay capped (%d > %d)" % (attackers, cap))


if __name__ == "__main__":
    unittest.main(verbosity=2)
