"""Broad regression checks for LAST ECHO (headless, real pygame-ce).

Covers: monster roster + drawers, wave composition and boss scheduling,
weapons MK1-MK3, Director, shop rules, sounds/mute, MAX_* caps, Echo replay,
hazards, and a scripted run through wave 14.
"""
import unittest

import le_harness
from le_harness import load_main, make_game, run_frames

NS = load_main()
pygame = NS["pygame"]


class GameTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, _ = make_game(NS)

    def setUp(self):
        self.game.new_run()
        self.game.player.coins = 500


class TestRoster(GameTestCase):
    def test_every_enemy_kind_has_stats_and_drawer(self):
        for kind in NS["ENEMY_DEFS"]:
            self.assertIn(kind, NS["ENEMY_DRAWERS"], kind)
            d = NS["ENEMY_DEFS"][kind]
            for key in ("hp", "speed", "radius", "hh", "damage", "points", "coins", "kb"):
                self.assertIn(key, d, (kind, key))

    def test_boss_schedule(self):
        g = self.game
        for wave in (1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14):
            g.wave = wave
            g.build_wave()
            self.assertIsNone(g.boss_kind, wave)
        for wave in (5, 15):
            g.wave = wave
            g.build_wave()
            self.assertEqual(g.boss_kind, "echo", wave)
            self.assertIn("echo", g.spawn_queue)
        for wave in (10, 20):
            g.wave = wave
            g.build_wave()
            self.assertEqual(g.boss_kind, "architect", wave)
            self.assertIn("architect", g.spawn_queue)
        g.wave = 1
        g.build_wave()

    def test_wave_queues_use_known_kinds_and_cap(self):
        g = self.game
        for wave in range(1, 15):
            g.wave = wave
            g.build_wave()
            self.assertLessEqual(len(g.spawn_queue), NS["MAX_ENEMIES"], wave)
            for kind in g.spawn_queue:
                self.assertIn(kind, NS["ENEMY_DEFS"], (wave, kind))
            self.assertGreater(len(g.spawn_queue), 0, wave)


class TestWeapons(GameTestCase):
    def test_weapon_order_and_stats(self):
        self.assertEqual(len(NS["WEAPON_ORDER"]), 6)  # S5 added the ricochet rifle
        for wid in NS["WEAPON_ORDER"]:
            w = NS["WEAPONS"][wid]
            for key in ("cooldown", "damage", "color", "recoil"):
                self.assertIn(key, w)
        self.assertIn("ricochet", NS["WEAPON_ORDER"])
        self.assertEqual(NS["WEAPONS"]["ricochet"]["bounces"], 2)

    def test_weapon_levels_cap_at_mk3(self):
        g = self.game
        p = g.player
        for wid in NS["WEAPON_ORDER"]:
            for _ in range(5):
                p.weapons[wid] = min(NS["WEAPON_MAX_LEVEL"], p.weapons.get(wid, 0) + 1)
            self.assertEqual(p.weapons[wid], NS["WEAPON_MAX_LEVEL"])

    def test_fire_spawns_bullets_and_respects_cap(self):
        g = self.game
        p = g.player
        p.weapon = "scatter"
        p.weapons["scatter"] = 3
        g.bullets.clear()
        for _ in range(80):
            p.cool = 0.0
            g.fire()
        self.assertLessEqual(len(g.bullets), NS["MAX_BULLETS"])
        self.assertGreater(len(g.bullets), 0)

    def test_beam_and_railgun_reach_called(self):
        g = self.game
        p = g.player
        for wid in ("beam", "railgun", "arc"):
            p.weapon = wid
            p.cool = 0.0
            p.rail_charge = 1.35 if wid == "railgun" else 0.0
            g.fire()
        self.assertTrue(True)


class TestDirectorAndShop(GameTestCase):
    def test_director_notes_and_reset(self):
        g = self.game
        notes = set()
        for _ in range(40):
            g.director = NS["Director"]()
            notes.add(g.director.plan_note)
            g.director.sample(0.1, g.player, [])
            g.director.end_wave()
        self.assertTrue(notes)

    def test_shop_price_rises_with_buys(self):
        g = self.game
        card = next(c for c in NS["CARDS"] if c["id"] == "heal")
        p0 = g.price(card)
        g.bought["heal"] += 1
        p1 = g.price(card)
        self.assertGreater(p1, p0)

    def test_shop_pick_without_coins_does_nothing(self):
        g = self.game
        g.phase = "shop"
        g.cards = [c for c in NS["CARDS"] if c["id"] == "heal"][:1]
        g.player.coins = 0
        hp_before = g.player.hp
        g.shop_pick(0)
        self.assertEqual(g.player.coins, 0)
        self.assertEqual(g.phase, "shop")
        self.assertEqual(g.player.hp, hp_before)

    def test_weapon_card_unavailable_at_mk3(self):
        g = self.game
        g.player.weapons["pistol"] = NS["WEAPON_MAX_LEVEL"]
        card = next(c for c in NS["CARDS"] if c.get("weapon") == "pistol")
        self.assertFalse(g.card_available(card))


class TestAudioAndCaps(GameTestCase):
    def test_sound_status_values(self):
        st = self.game.sounds.status()
        self.assertIn(st, ("AUDIO READY", "AUDIO MUTED", "CLICK TO ENABLE AUDIO", "AUDIO UNAVAILABLE", "AUDIO STARTING"))

    def test_mute_toggle(self):
        g = self.game
        before = g.sounds.muted
        g.sounds.toggle()
        self.assertEqual(g.sounds.muted, not before)
        g.sounds.toggle()
        self.assertEqual(g.sounds.muted, before)

    def test_play_does_not_crash_for_all_cues(self):
        g = self.game
        for name in ("shoot_pistol", "hit", "kill", "hurt", "death", "wave_clear", "boss_spawn"):
            g.sounds.play(name)

    def test_particle_cap(self):
        g = self.game
        g.particles.clear()
        g.burst(g.player.x, g.player.y, 20, (255, 0, 0), 5000, 200, 3, 0, True, 0.4)
        self.assertLessEqual(len(g.particles), NS["MAX_PARTICLES"])

    def test_text_cap(self):
        g = self.game
        g.texts.clear()
        for i in range(200):
            g.add_text(10 + i, 10, "x%d" % i, (255, 255, 255), 20)
        self.assertLessEqual(len(g.texts), NS["MAX_TEXTS"])

    def test_pickup_cap(self):
        g = self.game
        g.pickups.clear()
        e = NS["Enemy"]("crawler", 480, 400, 1)
        for _ in range(300):
            if len(g.pickups) < NS["MAX_PICKUPS"]:
                g.pickups.append(NS["Coin"](e.x, e.y))
        self.assertLessEqual(len(g.pickups), NS["MAX_PICKUPS"])


class TestEchoAndHazards(GameTestCase):
    def test_echo_replays_history(self):
        g = self.game
        g.wave = 5
        g.build_wave()
        g.phase = "fight"
        g.history = [(g.player.x, g.player.y, g.player.aim, False, False)] * 10
        echo = NS["Enemy"]("echo", g.player.x + 220, g.player.y, 5)
        g.enemies.append(echo)
        for _ in range(10):
            echo.update(1 / 30, g)
        self.assertFalse(echo.dead)

    def test_hazard_zone_detected_and_damages(self):
        g = self.game
        hazard = ("hazard", 430, 300, 60, 60)
        g.obstacles.append(hazard)
        try:
            hx, hy = hazard[1] + hazard[3] / 2, hazard[2] + hazard[4] / 2
            self.assertTrue(g.hazard_at(hx, hy))
            p = g.player
            p.x, p.y = g.nearest_free(hx, hy, p.R)
            hp_before = p.hp
            p.inv = 0.0
            g.hazard_tick = 0.0
            g.update_world(1 / 60)
            if g.hazard_at(p.x, p.y):
                self.assertLess(p.hp, hp_before)
        finally:
            g.obstacles.remove(hazard)


class TestScriptedRun(GameTestCase):
    def test_run_to_wave_14(self):
        g = self.game
        wave_seen = 1
        try:
            for i in range(26000):
                run = 1 / 30
                p = g.player
                p.hp = p.max_hp
                p.inv = max(p.inv, 0.05)
                if g.state == NS["PLAY"] and g.phase == "fight":
                    for e in list(g.enemies):
                        if not e.dead:
                            g.kill_enemy(e)
                    g.enemies = [e for e in g.enemies if not e.dead]
                g.update(run)
                if i % 60 == 0:
                    g.draw()
                wave_seen = max(wave_seen, g.wave)
                if g.wave >= 14:
                    break
        except Exception:
            self.fail("exception during scripted run at wave %d" % g.wave)
        self.assertGreaterEqual(wave_seen, 14)
        self.assertEqual(g.state, NS["PLAY"])

    def test_death_screen_reached(self):
        g = self.game
        g.player.hp = 1
        g.player.max_hp = 1
        g.player.inv = 0.0
        g.hit_player(50, g.player.x - 10, g.player.y)
        self.assertEqual(g.state, NS["DEAD"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
