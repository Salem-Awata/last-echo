"""S5 regression: THE ARCHITECT rebuild (state machine, phases, attacks, defeat).

Runs against real pygame-ce under SDL dummy drivers via le_harness.
"""
import math
import os
import sys
import unittest

import le_harness as lh
from le_harness import load_main, make_game

NS = load_main()
Enemy = NS["Enemy"]
PLAY = NS["PLAY"]


def fresh_boss(game, wave=10, x=480.0, y=360.0):
    b = Enemy("architect", x, y, wave)
    game.enemies = [b]
    game.boss_ref = b
    game.boss_intro_t = 0.0
    game.dynamic_hazards = []
    game.boss_banner_t = 0.0
    return b


class BossS5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = make_game(NS)

    def setUp(self):
        g = self.game
        g.state = PLAY
        g.phase = "fight"
        g.paused = False
        g.wave = 10
        g.boss_wave = True
        g.hitstop_frames = 0
        g.slowmo_t = 0.0
        g.white_flash_t = 0.0
        g.enemies = []
        g.bullets = []
        g.eshots = []
        g.dynamic_hazards = []
        g.boss_barriers = []
        g.obstacles = []
        g.destructibles = {}
        g.block_surfaces = {}
        g.nav_dirty = True
        p = g.player
        p.alive = True
        p.hp = p.max_hp
        p.x, p.y = 480.0, 500.0
        p.inv = 0.0
        p.kx = p.ky = 0.0

    def step(self, g, n=1, dt=1 / 30):
        for _ in range(n):
            g.update(dt)

    def test_attack_table_integrity(self):
        for atk in NS["BOSS_ATTACKS"]:
            self.assertGreaterEqual(atk["telegraph"], 0.6, atk["name"])
            self.assertGreater(atk["active"], 0.0, atk["name"])
            self.assertGreaterEqual(atk["recovery"], 0.0, atk["name"])
            if atk["damage"]:
                self.assertTrue(12 <= atk["damage"] <= 28, atk["name"])
        self.assertEqual(NS["BOSS_P3_TELEGRAPH_MIN"], 0.45)
        names = {a["name"] for a in NS["BOSS_ATTACKS"]}
        self.assertEqual(names, {"HEAVY STRIKE", "SHOCKWAVE", "BARRAGE",
                                 "CHARGE", "DENIAL", "SUMMON"})

    def test_intro_freezes_enemies_and_descends(self):
        g = self.game
        b = fresh_boss(g)
        b.bsm, b.st, b.drop_k = "intro", 2.5, 1.0
        g.boss_intro_t = 2.5
        creep = Enemy("crawler", 300.0, 300.0, 10)
        creep.speed = 200.0
        creep.est = NS["EST_PURSUE"]
        g.enemies.append(creep)
        cx0, cy0 = creep.x, creep.y
        self.step(g, 10)
        self.assertEqual((creep.x, creep.y), (cx0, cy0), "enemies frozen during boss intro")
        self.assertLess(b.drop_k, 1.0, "boss descends during intro")
        self.assertGreater(g.player.inv, 0.0, "player protected during intro")
        g.boss_intro_t = 0.0
        self.step(g, 80)
        self.assertEqual(b.bsm, "search", "intro ends into search state")

    def test_phase2_defensive_segment_success(self):
        g = self.game
        b = fresh_boss(g)
        b.bsm, b.boss_phase = "search", 1
        b.hp = b.maxhp * (2.0 / 3.0) - 1.0
        self.step(g, 1)
        self.assertEqual(b.boss_phase, 2)
        self.assertEqual(b.bsm, "defensive")
        self.assertTrue(b.shield_on)
        conduits = [ob for ob in g.obstacles
                    if ob[0] == "destructible" and g.destructibles.get(ob, {}).get("conduit")]
        self.assertEqual(len(conduits), 2, "two power conduits spawn")
        dmg = 25.0
        hp0 = b.hp
        g.hit_enemy(b, dmg, 0.0, 1.0)
        self.assertEqual(b.hp, hp0, "shield blocks all damage")
        for ob in conduits:
            g.damage_obstacle(ob, 999.0, ob[1] + 17, ob[2] + 15)
        self.step(g, 1)
        self.assertFalse(b.shield_on)
        self.assertEqual(b.bsm, "staggered")
        self.assertEqual(b.dmg_taken_mult, 2.0)
        hp0 = b.hp
        g.hit_enemy(b, 10.0, 0.0, 1.0)
        self.assertAlmostEqual(b.hp, hp0 - 20.0, "stagger window doubles damage")

    def test_phase2_defensive_segment_failure_enrages(self):
        g = self.game
        b = fresh_boss(g)
        b.bsm, b.boss_phase, b.st = "search", 1, 0.0
        b.hp = b.maxhp * (2.0 / 3.0) - 1.0
        self.step(g, 1)
        self.assertEqual(b.bsm, "defensive")
        g.player.inv = 999.0
        self.step(g, int(11.0 * 30) + 2)
        self.assertFalse(b.shield_on)
        self.assertEqual(b.bsm, "enraged", "failed conduit defense enrages the boss")

    def test_p3_transition_and_shorter_telegraphs(self):
        g = self.game
        b = fresh_boss(g)
        b.bsm, b.boss_phase, b.st = "search", 2, 0.0
        b.hp = b.maxhp / 3.0 - 1.0
        self.step(g, 1)
        self.assertEqual(b.boss_phase, 3)
        b.shot_cd = 0.0
        p = g.player
        p.x, p.y = b.x + 320.0, b.y
        self.step(g, 3)
        if b.atk is not None:
            self.assertGreaterEqual(b.atk_data["tele_max"], NS["BOSS_P3_TELEGRAPH_MIN"] - 1e-6)
        else:
            self.fail("P3 boss did not begin an attack")

    def test_attack_order_telegraph_before_damage(self):
        g = self.game
        b = fresh_boss(g)
        b.bsm, b.st = "search", 0.0
        b.shot_cd = 0.0
        p = g.player
        p.x, p.y = b.x + 120.0, b.y
        p.inv = 0.0
        seen_steps = []
        for _ in range(240):
            self.step(g, 1)
            if b.atk is not None and b.atk_step not in seen_steps:
                seen_steps.append(b.atk_step)
            if b.atk is None and b.bsm == "search" and seen_steps:
                break
        self.assertEqual(seen_steps[0], "telegraph", "every attack starts with a telegraph")
        self.assertIn("active", seen_steps)
        if "windup" in seen_steps:
            self.assertLess(seen_steps.index("windup"), seen_steps.index("active"))

    def test_charge_into_wall_staggers(self):
        g = self.game
        b = fresh_boss(g, x=140.0, y=360.0)
        for atk in NS["BOSS_ATTACKS"]:
            if atk["name"] == "CHARGE":
                b.atk = atk
        b.atk_step, b.st = "telegraph", 0.01
        b.atk_data = {"tele_max": 0.8}
        b.x, b.y = 140.0, 360.0
        b.cx = math.pi  # aim straight at the left arena border
        b.bsm = "attack"
        self.step(g, 30)
        self.assertEqual(b.bsm, "staggered", "wall charge staggers the boss")
        self.assertEqual(b.dmg_taken_mult, 1.5)

    def test_dynamic_hazard_zones(self):
        g = self.game
        g.dynamic_hazards = []
        g.add_dynamic_hazard(480.0, 400.0, 70.0, 0.8, 4.0, 14.0)
        self.assertEqual(len(g.dynamic_hazards), 1)
        self.assertFalse(g.hazard_at(480.0, 400.0), "telegraphing zone is not yet dangerous")
        p = g.player
        p.x, p.y = 480.0, 400.0
        p.inv = 0.0
        hp0 = p.hp
        g.dyn_hazard_tick = 0.0
        self.step(g, 40)  # 1.33 s: telegraph done, zone active
        self.assertTrue(g.hazard_at(480.0, 400.0))
        self.assertLess(p.hp, hp0, "standing in an active denial zone hurts")
        self.assertLessEqual(len(g.dynamic_hazards), 12, "dynamic hazards stay capped")

    def test_defeat_sequence_rewards_and_cleanup(self):
        g = self.game
        b = fresh_boss(g)
        b.bsm, b.boss_phase, b.st = "search", 1, 0.0
        b.drop_k = 0.0
        g.boss_intro_t = 0.0
        g.hit_enemy(b, b.hp + 10.0, 0.0, 1.0)
        self.assertTrue(b.defeat_started)
        self.assertEqual(b.bsm, "defeated")
        self.assertFalse(b.dead, "boss survives into the defeat sequence")
        self.assertGreater(g.slowmo_t, 0.0, "slow motion on defeat")
        picks0 = len(g.pickups)
        score0 = g.score
        g.player.inv = 999.0
        for _ in range(int(3.6 * 30) + 10):
            self.step(g, 1)
            if b.dead:
                break
        self.assertTrue(b.dead, "defeat sequence ends with the boss removed")
        self.assertGreater(len(g.pickups), picks0, "defeat rewards spawn")
        self.assertGreater(g.score, score0, "defeat bonus score applied")
        self.assertEqual(g.boss_ref, None)

    def test_wave20_boss_runs_clean(self):
        g = self.game
        b = fresh_boss(g, wave=20, x=300.0, y=300.0)
        b.bsm, b.st, b.drop_k = "search", 0.0, 0.0
        g.player.inv = 999.0
        b.shot_cd = 0.3
        try:
            self.step(g, 150)
        except Exception as exc:  # pragma: no cover
            self.fail("wave-20 architect raised %r" % (exc,))
        self.assertFalse(b.dead)

    def test_echo_boss_still_works(self):
        g = self.game
        e = Enemy("echo", 480.0, 300.0, 5)
        g.enemies = [e]
        g.boss_ref = None
        g.player.inv = 999.0
        try:
            self.step(g, 90)
        except Exception as exc:  # pragma: no cover
            self.fail("echo boss raised %r" % (exc,))
        self.assertFalse(e.dead)


if __name__ == "__main__":
    unittest.main(verbosity=2)
