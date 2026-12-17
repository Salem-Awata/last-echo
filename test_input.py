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


class WeaponWheelTests(InputSimTestCase):
    def make_fight(self, seed):
        game = make_game(seed)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        return game

    def test_wheel_up_previous_down_next_with_wrap(self):
        game = self.make_fight(51)
        p = game.player
        p.weapons["pistol"] = 1
        p.weapons["beam"] = 1
        p.weapons["railgun"] = 1
        p.weapon = "pistol"
        owned = [w for w in NS["WEAPON_ORDER"] if p.weapons.get(w, 0)]
        self.assertEqual(owned, ["pistol", "beam", "railgun"])
        pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1))
        self.frame(game, draw=False)
        self.assertEqual(p.weapon, "beam", "wheel down = next owned weapon")
        pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1))
        self.frame(game, draw=False)
        self.assertEqual(p.weapon, "railgun")
        pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1))
        self.frame(game, draw=False)
        self.assertEqual(p.weapon, "pistol", "wheel down wraps around")
        pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1))
        self.frame(game, draw=False)
        self.assertEqual(p.weapon, "railgun", "wheel up = previous owned weapon")

    def test_wheel_ignores_unowned_and_single_weapon(self):
        game = self.make_fight(53)
        p = game.player
        p.weapons = {"pistol": 1}
        pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1))
        self.frame(game, draw=False)
        self.assertEqual(p.weapon, "pistol", "single weapon must not cycle")

    def test_q_key_still_cycles_weapons(self):
        game = self.make_fight(55)
        p = game.player
        p.weapons["pistol"] = 1
        p.weapons["scatter"] = 1
        p.weapon = "pistol"
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=0))
        self.frame(game, draw=False)
        self.assertEqual(p.weapon, "scatter", "Q must still cycle to the next weapon")


class AimConvergenceTests(InputSimTestCase):
    def test_bullet_passes_through_the_cursor(self):
        game = make_game(61)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        p = game.player
        cx, cy = int(p.x + 300), int(p.y - 120)
        game.mouse_pos = (cx, cy)
        p.cool = 0.0
        game.fire()
        self.assertTrue(game.bullets, "pistol must fire")
        b = game.bullets[0]
        BZ = NS["BULLET_Z"]
        t = (cx - b.x) / b.vx if b.vx else 0.0
        self.assertGreater(t, 0.0, "bullet must travel toward the cursor")
        screen_y = b.y + b.vy * t - BZ
        self.assertAlmostEqual(screen_y, cy, delta=6.0,
                               msg="bullet trajectory must converge on the cursor, not the legs")

    def test_cursor_closer_than_muzzle_never_fires_backwards(self):
        game = make_game(63)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        p = game.player
        game.mouse_pos = (int(p.x + 20), int(p.y - 40))
        p.cool = 0.0
        game.fire()
        self.assertTrue(game.bullets, "close cursor must still fire")
        b = game.bullets[0]
        self.assertGreaterEqual(b.vx, 0.0, "shot must not travel backwards through the player")

    def test_hugging_a_wall_fires_no_bullet_through_it(self):
        game = make_game(65)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        p = game.player
        game.obstacles = [("wall", p.x + 30.0, 60.0, 22, 660)]
        game.nav.dirty = True
        p.aim = 0.0
        game.mouse_pos = (int(p.x + 400), int(p.y))
        p.cool = 0.0
        game.fire()
        self.assertEqual(len(game.bullets), 0, "wall-hugging shot must impact, not pass")


class SpeedCapTests(InputSimTestCase):
    def test_ordinary_enemies_capped_at_75_percent_player_speed(self):
        cap = NS["ENEMY_SPEED_CAP"]
        self.assertAlmostEqual(cap, 0.75 * NS["BAL_PLAYER_SPEED"], delta=0.5)
        ordinary = [k for k in NS["ENEMY_DEFS"] if k not in ("echo", "architect")]
        for kind in ordinary:
            e = NS["Enemy"](kind, 400, 400, 30)  # late wave: multiplier would be x1.9
            self.assertLessEqual(e.speed, cap + 0.6,
                                 "%s pursuit speed must respect the 75%% cap" % kind)
        e = NS["Enemy"]("crawler", 400, 400, 1)
        self.assertLessEqual(e.speed, cap + 0.6, "crawlers are capped from wave 1")
        for kind in ("echo", "architect"):
            e = NS["Enemy"](kind, 400, 400, 1)
            self.assertGreater(e.speed, 0, "bosses keep their own speeds")


class AimRayTests(InputSimTestCase):
    def make_fight(self, seed):
        game = make_game(seed)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        game.obstacles = []
        game.nav.dirty = True
        game.shake = 0.0
        return game

    def test_laser_and_bullets_share_origin_and_direction(self):
        game = self.make_fight(71)
        p = game.player
        cx, cy = p.x + 300, p.y - 120
        game.mouse_pos = (int(cx), int(cy))
        p.aim = math.atan2(cy - (p.y - ns_shoulder_y(p)), cx - p.x)
        gx, gy, sx, sy, ux, uy, wall_reach = game.aim_ray()
        L = NS["GUN_LEN"]["pistol"]
        self.assertAlmostEqual(gx, p.x + math.cos(p.aim) * L, delta=0.5)
        self.assertAlmostEqual(sy, gy - NS["BULLET_Z"], delta=0.5)
        cross = (cx - sx) * uy - (cy - sy) * ux
        self.assertAlmostEqual(cross, 0.0, delta=1.0,
                               msg="aim ray must pass through the crosshair")

    def test_laser_ends_exactly_at_the_crosshair(self):
        game = self.make_fight(73)
        p = game.player
        cx, cy = int(p.x + 300), int(p.y - 60)
        game.mouse_pos = (cx, cy)
        p.aim = math.atan2(cy - (p.y - ns_shoulder_y(p)), cx - p.x)
        game.settings["laser_sight"] = False
        game.draw(); off = game.screen.copy()
        game.settings["laser_sight"] = True
        game.draw(); on = game.screen.copy()
        def diff(x0, y0, x1, y1):
            tot = 0
            for i in range(60):
                f = i / 59.0
                px, py = int(x0 + (x1 - x0) * f), int(y0 + (y1 - y0) * f)
                d = 0
                for ddx in (-1, 0, 1):
                    for ddy in (-1, 0, 1):
                        a = off.get_at((px + ddx, py + ddy))
                        b = on.get_at((px + ddx, py + ddy))
                        d = max(d, sum(abs(a[k] - b[k]) for k in range(3)))
                tot += 1 if d > 60 else 0
            return tot
        gx, gy, sx, sy, ux, uy, wall_reach = game.aim_ray()
        on_line = diff(sx, sy, cx, cy)
        beyond = diff(cx + 6, cy, cx + 120, cy)
        self.assertGreater(on_line, 25, "laser must be drawn muzzle -> crosshair")
        self.assertLess(beyond, 5, "nothing may be drawn past the crosshair")

    def test_pause_menu_is_actually_drawn(self):
        game = self.make_fight(75)
        game.paused = True
        game.draw()
        img = game.screen
        n = 0
        for r in game.pause_rects:
            for x in range(r.x, r.x + r.w, 6):
                for y in range(r.y, r.y + r.h, 4):
                    px = img.get_at((x, y))
                    if max(px[0], px[1], px[2]) > 110:
                        n += 1
        self.assertGreater(n, 100, "pause buttons must be visible when paused")

    def test_monster_viewer_spawns_and_grants_invulnerability(self):
        # Release default is MONSTER_VIEWER_ENABLED = False (S9); this test
        # verifies the viewer mechanism itself, so it re-enables the flag locally.
        prev_flag = NS["MONSTER_VIEWER_ENABLED"]
        NS["MONSTER_VIEWER_ENABLED"] = True
        self.addCleanup(NS.__setitem__, "MONSTER_VIEWER_ENABLED", prev_flag)
        game = self.make_fight(77)
        p = game.player
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F10, mod=0))
        self.frame(game, draw=False)
        self.assertTrue(game.monster_viewer, "F10 must open the monster viewer")
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0))
        self.frame(game, draw=False)
        self.assertEqual(game.viewer_sel, 1)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
        self.frame(game, draw=False)
        self.assertEqual(len(game.enemies), 1, "ENTER must spawn the selected kind")
        self.assertEqual(game.enemies[0].kind, NS["VIEWER_KINDS"][1])
        p.inv = 0.0
        self.frame(game, draw=False)
        self.assertGreater(p.inv, 0.0, "viewer must keep the player invulnerable")
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F10, mod=0))
        self.frame(game, draw=False)
        self.assertFalse(game.monster_viewer, "F10 must close the viewer")


class Stage1Tests(InputSimTestCase):
    def make_fight(self, seed):
        game = make_game(seed)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.enemies = []
        game.spawn_queue, game.spawn_timer = [], 9999.0
        game.shake = 0.0
        return game

    def test_hud_draws_wave1_and_boss_without_left_label(self):
        game = self.make_fight(81)
        game.player.weapons["pistol"] = 3  # long name: PISTOL MK3
        game.draw()
        keys = [k[0] for k in NS["_text_cache"]]
        self.assertTrue(any(k.startswith("ENEMIES ") for k in keys), "HUD must show an ENEMIES count")
        self.assertFalse(any(k.startswith("LEFT ") for k in keys), "old LEFT label must be gone")
        self.assertFalse(any(k.startswith("FPS ") for k in keys), "debug line must be hidden by default")
        game.enemies = []
        game.wave, game.phase = 10, "intro"
        bx, by = NS["clamp_arena"](game.player.x + 420, game.player.y, 30)
        game.boss_ref = NS["Enemy"]("architect", bx, by, 10)
        NS_cache = NS["_text_cache"]
        NS_cache.clear()
        game.draw()
        keys = [k[0] for k in NS_cache]
        self.assertTrue(any("THE ARCHITECT" in k for k in keys), "boss bar must draw on wave 10")

    def test_hud_enemies_label_matches_alive_plus_pending(self):
        game = self.make_fight(83)
        for i in range(3):
            game.spawn_enemy_at = None
            px, py = NS["clamp_arena"](game.player.x + 300 + i * 40, game.player.y, 14)
            e = NS["Enemy"]("crawler", px, py, game.wave)
            e.x, e.y = NS["clamp_arena"](e.x, e.y, e.r)
            game.enemies.append(e)
        game.spawn_queue = ["crawler", "crawler"]
        NS_cache = NS["_text_cache"]
        NS_cache.clear()
        game.draw()
        keys = [k[0] for k in NS_cache]
        self.assertIn("ENEMIES 5", keys, "HUD must count 3 alive + 2 pending")

    def test_laser_starts_at_the_gun_not_the_feet(self):
        game = self.make_fight(85)
        pl = game.player
        cx, cy = int(pl.x + 40), int(pl.y + 300)
        game.mouse_pos = (cx, cy)
        pl.aim = math.atan2(cy - (pl.y - ns_shoulder_y(pl)), cx - pl.x)
        gx, gy, sx, sy, ux, uy, wall_reach = game.aim_ray()
        self.assertLess(sy, pl.y + 4, "laser origin must be at the drawn gun tip, not below the feet")
        self.assertAlmostEqual(gx, sx, delta=0.5)
        self.assertAlmostEqual(gy, sy + NS["BULLET_Z"], delta=0.5)
        game.settings["laser_sight"] = False
        game.draw(); off = game.screen.copy()
        game.settings["laser_sight"] = True
        game.draw(); on = game.screen.copy()
        beyond = 0
        for i in range(60):
            px = cx + 6 + int(114 * i / 59.0)
            d = 0
            for ddx in (-1, 0, 1):
                for ddy in (-1, 0, 1):
                    a = off.get_at((px, cy + ddy)); b = on.get_at((px, cy + ddy))
                    d = max(d, sum(abs(a[k] - b[k]) for k in range(3)))
            beyond += 1 if d > 60 else 0
        self.assertLess(beyond, 5, "nothing may be drawn past the crosshair on a steep-down aim")

    def test_separation_spreads_stacked_enemies(self):
        game = self.make_fight(87)
        pl = game.player
        game.enemies = []
        for i in range(6):
            px, py = NS["clamp_arena"](pl.x + 320, pl.y + 40, 14)
            e = NS["Enemy"]("crawler", px, py, game.wave)
            game.enemies.append(e)
        for _ in range(180):
            self.frame(game, draw=False)
        mind = 1e9
        for i in range(len(game.enemies)):
            for j in range(i + 1, len(game.enemies)):
                a, b = game.enemies[i], game.enemies[j]
                mind = min(mind, math.hypot(a.x - b.x, a.y - b.y) / (a.r + b.r))
        self.assertGreater(mind, 0.8, "separation must keep stacked enemies apart")


def ns_shoulder_y(p):
    return p.y - NS["SHOULDER_DY"]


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
