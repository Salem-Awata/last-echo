"""S1 stabilize gate for LAST ECHO (autonomous session).

Aim invariant: at 16 angles, near/medium/far range, standing/moving/dashing,
the laser starts within 3 px of the drawn gun tip, ends within 3 px of the
crosshair (or at the first wall), and every spawned bullet stays on that line.
Plus a 10,000-frame random-input soak across waves and arenas: no crash, no
NaN, no wall penetration, no out-of-bounds actor, no stalled wave.

Run: python test_auto_s1.py  (headless, real pygame-ce)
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
PLAY, DEAD, TITLE = NS["PLAY"], NS["DEAD"], NS["TITLE"]
MAX_ENEMIES = NS["MAX_ENEMIES"]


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


class SoakCase(unittest.TestCase):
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


def drawn_tip(p):
    L = NS["GUN_LEN"].get(p.weapon, 24)
    return (p.x + math.cos(p.aim) * L, (p.y - NS["SHOULDER_DY"]) + math.sin(p.aim) * L)


def perp_dist(px, py, ox, oy, ux, uy):
    return abs((px - ox) * uy - (py - oy) * ux)


class AimInvariantTests(SoakCase):
    def prepare(self, seed):
        game = make_game(seed)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        game.markers = []
        game.obstacles = []
        game.nav.dirty = True
        game.shake = 0.0
        game.player.x, game.player.y = (AX0 + AX1) / 2, (AY0 + AY1) / 2
        game.player.cool = 0.0
        game.player.weapon = "pistol"
        return game

    def aim_configs(self):
        for a16 in range(16):
            ang = a16 * math.pi / 8.0
            for dist in (80.0, 300.0, 620.0):
                yield ang, dist

    def set_aim(self, game, ang, dist, state):
        p = game.player
        mx = int(max(0, min(W - 1, p.x + math.cos(ang) * dist)))
        my = int(max(0, min(H - 1, p.y + math.sin(ang) * dist)))
        self.inp.pos = [mx, my]
        game.mouse_pos = (mx, my)
        p.aim = math.atan2(my - (p.y - NS["SHOULDER_DY"]), mx - p.x)
        self.inp.down.clear()
        if state == "moving":
            self.inp.down.add(pygame.K_d)
            self.inp.down.add(pygame.K_w)
        elif state == "dashing":
            p.dash_t = 0.15
        return (mx, my)

    def test_ray_matches_gun_tip_and_crosshair_everywhere(self):
        checked = 0
        for state in ("standing", "moving", "dashing"):
            game = self.prepare(31)
            for ang, dist in self.aim_configs():
                cur = self.set_aim(game, ang, dist, state)
                p = game.player
                gx, gy, sx, sy, ux, uy, reach = game.aim_ray()
                tx, ty = drawn_tip(p)
                self.assertLessEqual(math.hypot(sx - tx, sy - ty), 3.0,
                                     f"tip mismatch at {state} ang={ang:.2f} d={dist}")
                cd = math.hypot(cur[0] - sx, cur[1] - sy)
                self.assertGreater(cd, 1.0)
                self.assertLessEqual(perp_dist(cur[0], cur[1], sx, sy, ux, uy), 3.0,
                                     f"ray misses crosshair at {state} ang={ang:.2f} d={dist}")
                self.assertGreater((cur[0] - sx) * ux + (cur[1] - sy) * uy, 0.0)
                self.assertGreaterEqual(reach, cd - 3.0,
                                        f"laser stops short with no wall at {state} ang={ang:.2f} d={dist}")
                checked += 1
        self.assertEqual(checked, 16 * 3 * 3)

    def test_bullets_leave_on_the_line(self):
        for ang in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2, math.pi / 4):
            for dist in (120.0, 480.0):
                game = self.prepare(41)
                cur = self.set_aim(game, ang, dist, "standing")
                p = game.player
                gx, gy, sx, sy, ux, uy, reach = game.aim_ray()
                game.fire()
                self.assertGreaterEqual(len(game.bullets), 1, f"no bullet at ang={ang}")
                b = game.bullets[-1]
                self.assertLessEqual(perp_dist(b.x, b.y - NS["BULLET_Z"], sx, sy, ux, uy), 3.0,
                                     f"bullet off the line at ang={ang:.2f} d={dist}")
                bv = math.hypot(b.vx, b.vy) or 1.0
                dot = (b.vx / bv) * ux + (b.vy / bv) * uy
                self.assertGreater(dot, 0.999, f"bullet direction off at ang={ang:.2f}")

    def test_laser_pixel_endpoint_moving_and_dashing(self):
        for state in ("moving", "dashing"):
            game = self.prepare(43)
            cur = self.set_aim(game, math.pi * 0.75, 300.0, state)
            p = game.player
            game.settings["laser_sight"] = False
            self.frame(game, draw=False)
            game.draw(); off = game.screen.copy()
            game.settings["laser_sight"] = True
            game.draw(); on = game.screen.copy()
            gx, gy, sx, sy, ux, uy, reach = game.aim_ray()

            def diff(x0, y0, x1, y1, n=50):
                tot = 0
                for i in range(n):
                    f = i / (n - 1.0)
                    px, py = int(x0 + (x1 - x0) * f), int(y0 + (y1 - y0) * f)
                    d = 0
                    for ddx in (-1, 0, 1):
                        for ddy in (-1, 0, 1):
                            a = off.get_at((px + ddx, py + ddy))
                            b = on.get_at((px + ddx, py + ddy))
                            d = max(d, sum(abs(a[k] - b[k]) for k in range(3)))
                    tot += 1 if d > 60 else 0
                return tot
            self.assertGreater(diff(sx, sy, cur[0], cur[1]), 20,
                               f"no laser drawn tip->crosshair while {state}")
            beyond0 = (int(cur[0] + ux * 8), int(cur[1] + uy * 8))
            beyond1 = (int(cur[0] + ux * 120), int(cur[1] + uy * 120))
            self.assertLess(diff(beyond0[0], beyond0[1], beyond1[0], beyond1[1]), 5,
                            f"laser drawn past the crosshair while {state}")

    def test_wall_blocks_laser_and_bullets(self):
        game = self.prepare(45)
        p = game.player
        wall = ("wall", p.x + 220.0, AY0, 22, AY1 - AY0)
        game.obstacles.append(wall)
        game.nav.dirty = True
        cur = self.set_aim(game, 0.0, 600.0, "standing")
        gx, gy, sx, sy, ux, uy, reach = game.aim_ray()
        self.assertLess(reach, 600.0 - 50, "laser must stop at the wall")
        end = reach
        self.assertLess(abs((sx + ux * end) - (wall[1])), 8.0,
                        "laser end must be at the wall surface")
        game.fire()
        p.cool = 0.0
        game.fire()
        for _ in range(40):
            self.frame(game)
            for b in game.bullets:
                self.assertLess(b.x, wall[1] + 2.0,
                                "bullet crossed the wall")
        self.assertTrue(all(b.x < wall[1] + 2.0 for b in game.bullets))


class SoakTests(SoakCase):
    def test_10k_frames_random_input_no_crash_nan_oob_or_stall(self):
        rnd = random.Random(20261217)
        game = make_game(97)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 0.5
        p = game.player
        p.dmg_mult = 25.0
        born = {}
        wave_marks = {game.wave}
        deaths = 0
        last_wave_frame = 0
        waves_seen = 1
        for f in range(10000):
            if f % 37 == 0:
                self.inp.down = set(rnd.sample((pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d),
                                               rnd.randint(0, 3)))
            if f % 41 == 0:
                self.inp.pos = [rnd.randint(AX0, AX1), rnd.randint(AY0, AY1)]
            self.inp.fire = (f % 7 < 5)
            game.mouse_pos = tuple(self.inp.pos)
            if f % 300 == 17:
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0))
            if f % 500 == 23:
                pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=rnd.choice((-1, 1))))
            if f % 1400 == 61 and game.state == PLAY:
                game.wave = rnd.randint(1, 22)
                game.build_wave()
                game.state = PLAY
                game.phase, game.phase_t = "fight", 0.5
                waves_seen += 1
            if game.state == PLAY and p.alive:
                p.inv = max(p.inv, 0.2)
            self.frame(game)
            if game.state == DEAD:
                deaths += 1
                if f % 2 == 0:
                    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r, mod=0))
                continue
            # invariants
            actors = [(p.x, p.y)] + [(e.x, e.y) for e in game.enemies]
            for x, y in actors:
                if not (math.isfinite(x) and math.isfinite(y)):
                    self.fail(f"NaN actor position at frame {f}")
            self.assertTrue(AX0 - 8 <= p.x <= AX1 + 8 and AY0 - 8 <= p.y <= AY1 + 8,
                            f"player out of bounds at frame {f}: ({p.x:.0f},{p.y:.0f})")
            self.assertLessEqual(len(game.enemies), MAX_ENEMIES,
                                 f"enemy cap exceeded at frame {f}")
            for e in game.enemies:
                if e.dead:
                    continue
                key = id(e)
                if key not in born:
                    born[key] = f
                self.assertTrue(AX0 - 8 <= e.x <= AX1 + 8 and AY0 - 8 <= e.y <= AY1 + 8,
                                f"enemy {e.kind} out of bounds at frame {f}")
                if f - born[key] > 45:
                    self.assertFalse(game.solid_at(e.x, e.y, e.r * 0.3),
                                     f"enemy {e.kind} stuck in a wall at frame {f} ({e.x:.0f},{e.y:.0f})")
            if game.wave != last_wave_frame:
                last_wave_frame = game.wave
                wave_marks.add(game.wave)
            # stall: fight phase running over 90 simulated seconds with no wave change and alive player
            if (game.phase == "fight" and game.phase_t > 90.0 and p.alive
                    and f - 1400 * (f // 1400) > 100):
                self.fail(f"wave {game.wave} stalled at frame {f} (fight {game.phase_t:.0f}s)")
        self.assertGreaterEqual(len(wave_marks), 4,
                                "soak must traverse several waves/arenas")


if __name__ == "__main__":
    unittest.main(verbosity=2)
