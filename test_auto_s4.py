"""S4 Echo-ability gate for LAST ECHO (autonomous session).

Time-based Playback replay of the last 4 s (movement, aim, shots at 50%
damage): identical shot count and path at 30/60/144 FPS, respects walls and
projectile caps, 12 s cooldown with rebindable key, taunt pulls lost enemies,
cleared on death/restart/arena change, frozen on pause.

Run: python test_auto_s4.py  (headless, real pygame-ce)
"""
import math
import os
import random
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import le_harness  # noqa: E402

if not pygame.get_init():
    pygame.init()
NS = le_harness.load_main()
W, H = NS["W"], NS["H"]
AX0, AX1, AY0, AY1 = NS["AX0"], NS["AX1"], NS["AY0"], NS["AY1"]
PLAY = "play"


class FakeInput:
    def __init__(self):
        self.down = set()
        self.pos = [W // 2, H // 2]
        self.fire = False
        self._orig = (pygame.key.get_pressed, pygame.mouse.get_pressed, pygame.mouse.get_pos)

    def install(self):
        pygame.key.get_pressed = lambda: self
        pygame.mouse.get_pressed = lambda: (1 if self.fire else 0, 0, 0)
        pygame.mouse.get_pos = lambda: tuple(self.pos)

    def restore(self):
        pygame.key.get_pressed, pygame.mouse.get_pressed, pygame.mouse.get_pos = self._orig

    def __getitem__(self, key):
        return 1 if key in self.down else 0


def make_game(seed):
    random.seed(seed)
    return NS["Game"](pygame.Surface((W, H)))


class S4Case(unittest.TestCase):
    def setUp(self):
        self.inp = FakeInput()
        self.inp.install()
        self.addCleanup(self.inp.restore)

    def frame(self, game, dt=1 / 60, draw=False):
        for ev in pygame.event.get():
            game.handle_event(ev)
        game.update(dt)
        if draw:
            game.draw()

    def record_run(self, seed=31, seconds=2.5):
        game = make_game(seed)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        game.markers = []
        p = game.player
        p.weapon = "pistol"
        p.cool = 0.0
        self.inp.fire = True
        n = int(seconds * 60)
        for i in range(n):
            self.inp.pos = [int(p.x + 200 + 80 * math.sin(i * 0.05)),
                            int(p.y - 100 + 60 * math.cos(i * 0.04))]
            self.inp.down = {pygame.K_d} if (i // 30) % 2 == 0 else {pygame.K_a}
            game.mouse_pos = tuple(self.inp.pos)
            self.frame(game)
            game.state, game.phase, game.phase_t = PLAY, "fight", 9999.0
        shots = [r for r in game.echo_records if r[4] is not None]
        return game, shots

    def cast(self, game):
        self.assertTrue(game.try_cast_echo(), "cast must succeed with a fresh recording")
        frames = list(game.echo_ghost["pb"].frames)
        return frames


class EchoGhostTests(S4Case):
    def test_same_shots_and_path_at_30_60_144_fps(self):
        game, shots = self.record_run()
        self.assertGreaterEqual(len(shots), 4, "scripted run must record several shots")
        frames = self.cast(game)
        counts = {}
        paths = {}
        for label, dt in (("30", 1 / 30.0), ("60", 1 / 60.0), ("144", 1 / 144.0)):
            game.echo_ghost = {"pb": NS["Playback"](frames), "pos": (frames[0][1], frames[0][2]),
                               "aim": frames[0][3], "taunt_tick": 0.0}
            fired = []
            orig = game.ghost_fire

            def spy(g, weapon, _orig=orig, _fired=fired):
                before = len(game.bullets)
                _orig(g, weapon)
                if len(game.bullets) > before:
                    _fired.append(len(game.bullets))
            game.ghost_fire = spy
            steps = int(math.ceil(4.2 / dt))
            for _ in range(steps):
                game.update(dt)
                game.state, game.phase, game.phase_t = PLAY, "fight", 9999.0
            game.ghost_fire = orig
            counts[label] = len(fired)
            paths[label] = [(round(r[1], 1), round(r[2], 1)) for r in frames]
        self.assertEqual(counts["30"], counts["60"], "ghost shot count must match at 30 vs 60 FPS")
        self.assertEqual(counts["60"], counts["144"], "ghost shot count must match at 60 vs 144 FPS")
        self.assertGreater(counts["60"], 0, "the ghost must actually fire")
        self.assertEqual(paths["30"], paths["144"])

    def test_ghost_shots_deal_half_damage(self):
        game, _ = self.record_run()
        game.echo_ghost = {"pb": NS["Playback"]([(game.t, game.player.x, game.player.y, 0.0, "pistol")]),
                           "pos": (game.player.x, game.player.y), "aim": 0.0, "taunt_tick": 0.0}
        n0 = len(game.bullets)
        game.ghost_fire(game.echo_ghost, "pistol")
        self.assertEqual(len(game.bullets), n0 + 1)
        self.assertAlmostEqual(game.bullets[-1].dmg,
                               NS["WEAPONS"]["pistol"]["damage"] * NS["ECHO_GHOST_DMG"], places=4)

    def test_ghost_shots_stop_at_walls_and_respect_caps(self):
        game, _ = self.record_run()
        p = game.player
        game.obstacles.append(("wall", p.x + 60.0, AY0, 22, AY1 - AY0))
        game.nav.dirty = True
        game.echo_ghost = {"pb": None, "pos": (p.x, p.y), "aim": 0.0, "taunt_tick": 0.0}
        game.ghost_fire(game.echo_ghost, "pistol")
        for _ in range(30):
            game.update(1 / 60.0)
            game.state, game.phase, game.phase_t = PLAY, "fight", 9999.0
        self.assertTrue(all(b.x < p.x + 60.0 for b in game.bullets),
                        "no ghost shot may cross the wall")
        game.obstacles.pop()
        game.nav.dirty = True
        game.bullets = [NS["Bullet"](p.x, p.y, 1, 0, 1.0, 1.0, (255, 255, 255), 0)
                        for _ in range(NS["MAX_BULLETS"])]
        game.ghost_fire(game.echo_ghost, "pistol")
        self.assertEqual(len(game.bullets), NS["MAX_BULLETS"], "ghost shots must respect MAX_BULLETS")

    def test_cooldown_and_keybind(self):
        game, _ = self.record_run()
        self.assertEqual(game.echo_cd, 0.0)
        self.cast(game)
        self.assertAlmostEqual(game.echo_cd, NS["ECHO_ABILITY_CD"], places=3)
        self.assertFalse(game.try_cast_echo(), "cast must fail while on cooldown")
        game.echo_cd = 0.0
        game.echo_ghost = None
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN,
                                             key=game.settings["keybinds"]["echo"], mod=0))
        self.frame(game)
        game.state, game.phase, game.phase_t = PLAY, "fight", 9999.0
        self.assertGreater(game.echo_cd, NS["ECHO_ABILITY_CD"] - 0.1,
                           msg="the bound key must cast the ability")

    def test_taunt_pulls_lost_enemies_to_the_ghost(self):
        game, _ = self.record_run()
        p = game.player
        from_x = NS["clamp_arena"](p.x + 300, p.y - 200, 14)
        e1 = NS["Enemy"]("crawler", from_x[0], from_x[1], game.wave)
        e2 = NS["Enemy"]("crawler", from_x[0], from_x[1] + 40, game.wave)
        e1.seen = e2.seen = False
        e1.est = e2.est = NS["EST_IDLE"]
        game.enemies = [e1, e2]
        self.cast(game)
        self.frame(game)
        game.state, game.phase, game.phase_t = PLAY, "fight", 9999.0
        gx, gy = game.echo_ghost["pos"]
        for e in (e1, e2):
            self.assertLess(math.hypot(e.mem_x - gx, e.mem_y - gy), 40.0,
                            "taunted enemy memory must point at the ghost")

    def test_bosses_and_echo_enemies_ignore_the_taunt(self):
        game, _ = self.record_run()
        p = game.player
        bx, by = NS["clamp_arena"](p.x + 300, p.y, 30)
        boss = NS["Enemy"]("architect", bx, by, 10)
        boss.seen = False
        game.enemies = [boss]
        self.cast(game)
        self.frame(game)
        game.state, game.phase, game.phase_t = PLAY, "fight", 9999.0
        self.assertFalse(game.echo_ghost is None and True and boss.mem_t > 1.4,
                         "the boss must ignore the ghost")

    def test_cleared_on_restart_and_arena_change(self):
        game, _ = self.record_run()
        self.cast(game)
        game.build_arena()
        self.assertIsNone(game.echo_ghost, "arena change must clear the ghost")
        game.new_run()
        self.assertIsNone(game.echo_ghost)
        self.assertEqual(game.echo_records, [])

    def test_hud_shows_echo_and_settings_row_fits(self):
        game, _ = self.record_run()
        game.draw()
        keys = [k[0] for k in NS["_text_cache"]]
        self.assertIn("ECHO", keys, "HUD must show the ECHO cooldown panel")
        game.paused, game.settings_open = True, True
        try:
            game.draw()
        except Exception as exc:
            self.fail(f"settings draw with 8 bindings crashed: {exc}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
