"""S8 profiler for LAST ECHO: frame time at 10/30/60 enemies, boss and Echo.

Usage: python perf_s8.py [frames]
Reports mean/p95 (ms) per scenario with real pygame-ce, headless.
"""
import os
import sys
import time

import le_harness
from le_harness import load_main, make_game

NS = load_main()
pygame = NS["pygame"]


def profile(label, setup, frames=240):
    game, _ = make_game(NS)
    game.new_run()
    game.wave = 12
    game.build_arena()
    game.phase = "fight"
    game.boss_wave = False
    game.enemies = []
    game.bullets = []
    game.particles = []
    setup(game)
    times = []
    dt = 1 / 60
    for i in range(frames):
        p = game.player
        p.hp = p.max_hp
        p.inv = 0.1
        t0 = time.perf_counter()
        game.update(dt)
        game.draw()
        times.append((time.perf_counter() - t0) * 1000.0)
    times.sort()

    def pct(k):
        return times[min(len(times) - 1, int(k * len(times)))]

    print("%-12s n=%-3d mean %6.2f ms  p95 %6.2f ms  max %6.2f ms" % (
        label, len(game.enemies), sum(times) / len(times), pct(0.95), times[-1]))


def crowd(n):
    kinds = ("crawler", "brute", "spitter", "splitter", "shielder", "phantom", "ravager", "minelayer")

    def setup(game):
        for i in range(n):
            kind = kinds[i % len(kinds)]
            x, y = game.safe_spawn(120 + (i % 10) * 100, 160 + (i // 10) * 90, 12)
            game.enemies.append(NS["Enemy"](kind, x, y, 12))
        for i in range(160):
            game.particles.append(NS["Particle"](480 + (i % 30) * 10, 300 + (i // 30) * 12, 20,
                                                 (i % 7 - 3) * 40.0, (i % 5 - 2) * 40.0, 30, 0.9,
                                                 (255, 120, 60), 3, 300, True))
        for i in range(NS["MAX_BULLETS"] // 2):
            game.bullets.append(NS["Bullet"](100 + i * 9, 300, 300, 0, 3.0, 10, (0, 235, 255), 0))
    return setup


def boss(setup_game):
    def setup(game):
        game.wave = 10
        game.build_wave()
        game.phase = "fight"
        game.enemies = [e for e in game.enemies if e.kind == "architect"][:1]
        if not game.enemies:
            game.enemies = [NS["Enemy"]("architect", 640, 300, 10)]
    return setup


def echo(setup_game):
    def setup(game):
        game.wave = 5
        game.build_wave()
        game.phase = "fight"
        game.enemies = [e for e in game.enemies if e.kind == "echo"][:1]
        if not game.enemies:
            game.enemies = [NS["Enemy"]("echo", 640, 300, 5)]
    return setup


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else 240
    profile("enemies-10", crowd(10), frames)
    profile("enemies-30", crowd(30), frames)
    profile("enemies-60", crowd(60), frames)
    profile("boss", boss(None), frames)
    profile("echo", echo(None), frames)


if __name__ == "__main__":
    main()
