"""S8 balance bot for LAST ECHO: plays waves 1-10 through the real polled input
path (patched pygame.key/mouse, no auto-kill, no keep-alive) and reports the
Step-5 tuning table: time per wave, damage taken, death cause, plus a pistol
time-to-kill probe against a single Stalker.

Usage: python bot_s8.py
"""
import math
import os
import random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import le_harness  # noqa: E402

NS = le_harness.load_main()
W, H = NS["W"], NS["H"]
PLAY = "play"

K_W, K_A, K_S, K_D = pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d


class BotInput:
    def __init__(self):
        self.keys = set()
        self.pos = (W // 2, H // 2)
        self.fire = False
        self._orig = (pygame.key.get_pressed, pygame.mouse.get_pressed, pygame.mouse.get_pos)

    def install(self):
        pygame.key.get_pressed = lambda: self
        pygame.mouse.get_pressed = lambda: (1 if self.fire else 0, 0, 0)
        pygame.mouse.get_pos = lambda: tuple(self.pos)

    def restore(self):
        pygame.key.get_pressed, pygame.mouse.get_pressed, pygame.mouse.get_pos = self._orig

    def __getitem__(self, key):
        return 1 if key in self.keys else 0


def nearest_enemy(game):
    p = game.player
    best, bd = None, 1e18
    for e in game.enemies:
        if e.dead:
            continue
        d = (e.x - p.x) ** 2 + (e.y - p.y) ** 2
        if d < bd:
            best, bd = e, d
    return best, math.sqrt(bd) if best else 0.0


def drive(game, inp, dt):
    """One bot frame: aim at nearest, keep ~260 px distance, fire with LOS."""
    p = game.player
    e, dist = nearest_enemy(game)
    inp.fire = False
    if e is not None:
        game.mouse_pos = (e.x, e.y - e.hh)  # world-space aim target ( polled each frame )
        ex, ey = p.x - e.x, p.y - e.y
        den = math.hypot(ex, ey) or 1.0
        ax, ay = ex / den, ey / den  # away from the enemy
        sx_, sy_ = -ay, ax           # strafe axis
        if dist < 320:
            mv = (ax * 0.85 + sx_ * 0.5, ay * 0.85 + sy_ * 0.5)   # kite away
        else:
            mv = (sx_, sy_)                                       # strafe at range
        inp.keys = set()
        if mv[0] > 0.3:
            inp.keys.add(K_D)
        elif mv[0] < -0.3:
            inp.keys.add(K_A)
        if mv[1] > 0.3:
            inp.keys.add(K_S)
        elif mv[1] < -0.3:
            inp.keys.add(K_W)
        inp.fire = dist < 520 and (dist < 180 or game.line_clear(p.x, p.y, e.x, e.y, 2.0))
    else:
        inp.keys = set()
    game.update(dt)
    return e


def ttk_probe(static=True):
    """Pistol vs one Stalker: shots fired, hits landed, time-to-kill.

    static=True freezes the stalker (hit-registration check: every shot that
    reaches it must register); static=False is the realistic moving probe.
    """
    random.seed(42)
    game = NS["Game"](pygame.Surface((W, H)))
    game.new_run()
    game.wave = 1
    game.build_arena()
    game.phase = "fight"
    game.boss_wave = False
    p = game.player
    p.weapon = "pistol"
    p.x, p.y = 500.0, 460.0  # open ground: no wall between probe and target
    stalker = NS["Enemy"]("crawler", p.x + 200, p.y, 1)
    if static:
        stalker.stun_t = 999.0
    game.enemies = [stalker]
    game.spawn_queue = []
    game.markers = []
    inp = BotInput()
    inp.install()
    shots = [0]
    orig_fire = game.fire

    def counting_fire():
        shots[0] += 1
        orig_fire()

    game.fire = counting_fire
    dt = 1 / 60.0
    t = 0.0
    hp0 = stalker.hp
    try:
        while not stalker.dead and t < 30.0:
            drive(game, inp, dt)
            game.player.hp = game.player.max_hp  # probe is about TTK, not survival
            t += dt
    finally:
        inp.restore()
    dmg_per_hit = NS["WEAPONS"]["pistol"]["damage"] * p.dmg_mult
    hits = round((hp0 - (0.0 if stalker.dead else stalker.hp)) / dmg_per_hit)
    tag = "static" if static else "moving"
    print("[TTK %s] pistol vs STALKER (hp %.0f): shots=%d hits=%d ttk=%.2fs alive=%s" % (
        tag, hp0, shots[0], hits, t, p.alive))
    return shots[0], hits, t


def main():
    random.seed(1234)
    game = NS["Game"](pygame.Surface((W, H)))
    game.new_run()
    inp = BotInput()
    inp.install()
    dt = 1 / 60.0
    t = 0.0
    wave_cap = 90.0
    wave_t = 0.0
    death_cause = None
    max_wave_seen = 1
    lives = 3
    try:
        while t < 60.0 * 10 and max_wave_seen <= 10 and lives > 0:
            drive(game, inp, dt)
            t += dt
            wave_t += dt
            max_wave_seen = max(max_wave_seen, game.wave)
            if wave_t > wave_cap:
                print("[BOT] wave %d stalled at %.0f s cap" % (game.wave, wave_cap))
                break
            if not game.player.alive:
                lives -= 1
                near, nd = None, 1e18
                for e in game.enemies:
                    d = (e.x - game.player.x) ** 2 + (e.y - game.player.y) ** 2
                    if d < nd:
                        near, nd = e, d
                death_cause = NS["ENEMY_NAMES"].get(near.kind, near.kind) if near and nd < 260 ** 2 else "hazard/unknown"
                print("[BOT] DIED on wave %d after %.1f s, cause: %s (lives left: %d)" % (
                    game.wave, wave_t, death_cause, lives))
                game.new_run()
                game.mouse_pos = (W // 2, H // 2)
                wave_t = 0.0
    finally:
        inp.restore()
    print("[BOT] finished: waves_reached=%d total_time=%.1fs state=%s" % (
        max_wave_seen, t, "dead" if death_cause else "alive"))
    print("[BOT] per-wave telemetry ([LE-TUNE] rows):")
    for row in game.wave_log:
        print("      wave=%d %s time=%.1fs dmg_taken=%.1f %s" % row)


if __name__ == "__main__":
    ttk_probe(static=True)
    ttk_probe(static=False)
    main()
