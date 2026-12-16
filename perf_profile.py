"""Frame-time profiler for LAST ECHO: 40 enemies, heavy effects, headless.

Usage: python perf_profile.py [frames]
Reports mean and p95 frame time (ms) for update+draw with real pygame-ce.
"""
import os
import sys
import time

import le_harness
from le_harness import load_main, make_game

NS = load_main()
pygame = NS["pygame"]


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    game, _ = make_game(NS)
    game.new_run()
    game.wave = 12
    game.build_arena()
    game.phase = "fight"
    game.enemies = []
    for i in range(NS["MAX_ENEMIES"]):
        kind = ("crawler", "brute", "spitter", "splitter", "shielder", "phantom")[i % 6]
        x, y = game.safe_spawn(100 + (i % 8) * 100, 150 + (i // 8) * 100, 12)
        game.enemies.append(NS["Enemy"](kind, x, y, 12))
    for i in range(NS["MAX_PARTICLES"]):
        game.particles.append(NS["Particle"](480 + (i % 30) * 10, 300 + (i // 30) * 12, 20,
                                             (i % 7 - 3) * 40.0, (i % 5 - 2) * 40.0, 30, 0.9,
                                             (255, 120, 60), 3, 300, True))
    for i in range(NS["MAX_BULLETS"] // 2):
        game.bullets.append(NS["Bullet"](100 + i * 9, 300, 300, 0, 1.0, 10, (0, 235, 255), 0))
    times = []
    dt = 1 / 60
    for i in range(frames):
        p = game.player
        p.hp = p.max_hp
        p.inv = 0.1
        while len(game.particles) < NS["MAX_PARTICLES"]:
            j = len(game.particles)
            game.particles.append(NS["Particle"](480 + (j % 30) * 10, 300 + (j // 30) * 12, 20,
                                                 (j % 7 - 3) * 40.0, (j % 5 - 2) * 40.0, 30, 0.9,
                                                 (255, 120, 60), 3, 300, True))
        while len(game.bullets) < NS["MAX_BULLETS"] // 2:
            j = len(game.bullets)
            game.bullets.append(NS["Bullet"](100 + (j * 37) % 800, 150 + (j * 53) % 400, 300, 0, 3.0, 10, (0, 235, 255), 0))
        t0 = time.perf_counter()
        game.update(dt)
        game.draw()
        times.append((time.perf_counter() - t0) * 1000.0)
    times.sort()

    def pct(k):
        return times[min(len(times) - 1, int(k * len(times)))]

    print("frames=%d enemies=%d particles=%d bullets=%d" % (
        frames, len(game.enemies), len(game.particles), len(game.bullets)))
    print("mean %.2f ms  p50 %.2f ms  p95 %.2f ms  max %.2f ms" % (
        sum(times) / len(times), pct(0.5), pct(0.95), times[-1]))


if __name__ == "__main__":
    main()
