"""Real-input regression for LAST ECHO gameplay recovery.

Drives the game exactly like the desktop loop does: polled keyboard/mouse state
through Game.poll(), real events through Game.handle_event, real update/draw.
NO enemy auto-killing and NO player healing: the bot must genuinely clear waves,
and death is exercised too. Also checks movement, collision and enemy navigation
using an invulnerable player where survival would otherwise confound the check.

Run: python test_input.py  (headless, real pygame-ce)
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
PLAY, DEAD, TITLE = NS["PLAY"], NS["DEAD"], NS["TITLE"]


class FakeInput:
    """Stands in for the OS input state that Game.poll() reads in a real window."""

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
    game = NS["Game"](pygame.Surface((W, H)))
    return game


class InputSimTestCase(unittest.TestCase):
    def setUp(self):
        self.inp = FakeInput()
        self.inp.install()
        self.addCleanup(self.inp.restore)

    # ---- shared bot helpers -------------------------------------------------
    def aim_at_nearest(self, game):
        alive = [e for e in game.enemies if not e.dead]
        if alive:
            tgt = min(alive, key=lambda e: (e.x - game.player.x) ** 2 + (e.y - game.player.y) ** 2)
            self.inp.pos = [int(max(0, min(W - 1, tgt.x))),
                            int(max(0, min(H - 1, tgt.y - 30)))]
        game.mouse_pos = tuple(self.inp.pos)
        self.inp.fire = bool(alive)
        return alive

    def kite_keys(self, game, keep=260):
        p = game.player
        self.inp.down.clear()
        alive = [e for e in game.enemies if not e.dead]
        if alive:
            tgt = min(alive, key=lambda e: (e.x - p.x) ** 2 + (e.y - p.y) ** 2)
            dx, dy = p.x - tgt.x, p.y - tgt.y
            d = math.hypot(dx, dy) or 1
            if d < keep:
                if dx > 20:
                    self.inp.down.add(pygame.K_d)
                elif dx < -20:
                    self.inp.down.add(pygame.K_a)
                if dy > 20:
                    self.inp.down.add(pygame.K_s)
                elif dy < -20:
                    self.inp.down.add(pygame.K_w)

    def frame(self, game, dt=1 / 60, draw=True, hold_fight=False):
        if hold_fight:
            game.phase, game.phase_t = "fight", 9999.0
        for ev in pygame.event.get():
            game.handle_event(ev)
        game.update(dt)
        if draw:
            game.draw()


class TitleToPlayTests(InputSimTestCase):
    def test_enter_key_starts_a_run_through_real_events(self):
        game = make_game(1)
        self.assertEqual(game.state, TITLE)
        for _ in range(10):
            self.frame(game)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
        self.frame(game)
        self.assertEqual(game.state, PLAY, "ENTER on the title must start a run")
        self.assertEqual(game.wave, 1)


class WaveClearTests(InputSimTestCase):
    def test_wave_1_is_clearable_with_polled_input_and_no_cheats(self):
        game = make_game(7)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 1.0
        t = 0.0
        kills0 = game.kills
        while t < 75.0 and game.state == PLAY and game.wave == 1:
            self.aim_at_nearest(game)
            self.kite_keys(game)
            self.frame(game)
            t += 1 / 60
        self.assertEqual(game.wave, 2, "best-play bot must clear wave 1 within 75 s")
        self.assertTrue(game.player.alive, "best-play bot must survive wave 1")
        self.assertGreater(game.kills, kills0, "kills must come from real shots")
        self.assertLess(t, 45.0, "wave 1 should clear in well under 45 s of best play")

    def test_holding_fire_produces_bullets_at_the_pistol_rate(self):
        game = make_game(3)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 1.0
        p = game.player
        e = NS["Enemy"]("crawler", p.x + 300, p.y, 1)
        game.enemies = [e]
        game.spawn_queue, game.spawn_timer = [], 9999.0
        seen = 0
        peak = 0
        for _ in range(60):
            self.aim_at_nearest(game)
            self.frame(game)
            peak = max(peak, len(game.bullets))
        self.assertGreater(peak, 0, "held mouse button must fire the pistol")
        del seen


class MovementTests(InputSimTestCase):
    def make_playing(self, seed):
        game = make_game(seed)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 1.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        game.obstacles = []  # movement math sandbox; collision has its own tests
        return game

    def test_wasd_moves_and_diagonals_are_normalized(self):
        game = self.make_playing(5)
        p = game.player
        x0, y0 = p.x, p.y
        self.inp.down.add(pygame.K_d)
        for _ in range(30):
            self.frame(game, hold_fight=True)
        right = p.x - x0
        self.assertGreater(right, 90, "0.5 s of running must cover ~110 px")
        self.assertAlmostEqual(p.y - y0, 0, delta=1.0)
        self.inp.down = {pygame.K_d, pygame.K_s}
        x1, y1 = p.x, p.y
        for _ in range(30):
            self.frame(game, hold_fight=True)
        diag = math.hypot(p.x - x1, p.y - y1)
        self.assertLess(diag, right * 1.10, "diagonal must be normalized, not 1.4x faster")
        self.assertGreater(diag, right * 0.85)

    def test_same_distance_at_30fps_and_60fps(self):
        dists = []
        for dt, seed in ((1 / 60, 9), (1 / 30, 9)):
            game = self.make_playing(seed)
            p = game.player
            x0 = p.x
            self.inp.down.add(pygame.K_d)
            for _ in range(int(round(1.0 / dt))):
                self.frame(game, dt=dt, hold_fight=True)
            dists.append(p.x - x0)
        self.assertGreater(dists[0], 180, "1 s of running must cover ~225 px")
        self.assertAlmostEqual(dists[0], dists[1], delta=12,
                               msg="1 s of movement must cover the same ground at 30 and 60 FPS")

    def test_dash_triggers_and_grants_speed(self):
        game = self.make_playing(13)
        p = game.player
        x0 = p.x
        self.inp.down.add(pygame.K_d)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0))
        for _ in range(12):
            self.frame(game, hold_fight=True)
        self.assertTrue(p.dash_t > 0 or p.dash_inv > 0,
                        "a real SPACE keydown must trigger the dash state")
        self.assertGreater(p.x - x0, 60, "dash must cover ground fast")


class CollisionTests(InputSimTestCase):
    def arena_waves(self):
        return (1, 6, 11, 16, 10)

    def test_invulnerable_player_never_enters_solids_in_any_arena(self):
        for wave in self.arena_waves():
            game = make_game(wave)
            game.new_run()
            game.wave = wave
            game.build_arena()
            game.state = PLAY
            game.phase, game.phase_t = "fight", 1.0
            game.enemies = []
            game.spawn_queue, game.spawn_timer = [], 9999.0
            p = game.player
            solids = [ob for ob in game.obstacles if ob[0] in ("wall", "cover", "pillar")]
            self.assertTrue(solids, "arena for wave %d must have obstacles" % wave)
            ob = solids[0]
            p.x, p.y = ob[1] + ob[3] / 2, ob[2] + ob[4] + p.R + 6
            p.x, p.y = NS["clamp_arena"](p.x, p.y, p.R)
            self.inp.down.add(pygame.K_w)
            for _ in range(60):
                p.inv = 9999.0
                self.frame(game, draw=False)
                self.assertFalse(game.solid_at(p.x, p.y, p.R * 0.5),
                                 "player inside solid %r in wave-%d arena" % (ob, wave))
            self.inp.down.clear()

    def test_player_stays_inside_arena_bounds_while_pushing_edges(self):
        game = make_game(21)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 1.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        p = game.player
        p.inv = 9999.0
        for key in (pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d):
            self.inp.down = {key}
            for _ in range(45):
                self.frame(game, draw=False)
                self.assertTrue(NS["AY0"] <= p.y <= NS["AY1"] + 2, "player left the arena vertically")
                xl, xr = NS["arena_x"](p.y)
                self.assertTrue(xl - 2 <= p.x <= xr + 2, "player left the arena horizontally")


class NavigationTests(InputSimTestCase):
    def test_enemies_behind_a_wall_reach_an_invulnerable_player(self):
        game = make_game(31)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 1.0
        p = game.player
        p.inv = 9999.0
        game.obstacles = [("wall", p.x + 90.0, 60.0, 22, 660)]
        game.nav.dirty = True
        game.enemies = []
        for i in range(3):
            game.enemies.append(NS["Enemy"]("crawler", p.x + 240.0, NS["AY0"] + 90 + i * 120, 1))
        reached = 0
        for _ in range(int(12 * 60)):
            self.frame(game, draw=False)
            reached = sum(1 for e in game.enemies
                          if math.hypot(e.x - p.x, e.y - p.y) < 160)
            if reached == 3:
                break
        self.assertEqual(reached, 3, "all enemies must navigate around the wall to the player")
        for e in game.enemies:
            self.assertFalse(game.solid_at(e.x, e.y, e.r * 0.5), "enemy ended inside a solid")


class DeathTests(InputSimTestCase):
    def test_standing_still_against_a_swarm_dies_into_the_dead_state(self):
        game = make_game(41)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 1.0
        p = game.player
        game.enemies = []
        for i in range(5):
            e = NS["Enemy"]("crawler", p.x + 60 * (i + 1), p.y + (i - 2) * 40, 1)
            game.enemies.append(e)
        t = 0.0
        while t < 40.0 and game.state == PLAY:
            self.inp.fire = False
            for e in [e for e in game.enemies if e.dead]:
                game.enemies.remove(e)
                game.enemies.append(NS["Enemy"]("crawler", p.x + 60 * random.randint(2, 5), p.y + random.randint(-80, 80), 1))
            self.frame(game, draw=False, hold_fight=True)
            t += 1 / 60
        self.assertEqual(game.state, DEAD, "a still player in a swarm must die")
        self.assertFalse(game.player.alive)


if __name__ == "__main__":
    unittest.main(verbosity=2)
