"""Shared headless loader for LAST ECHO tests.

Runs main.py with real pygame-ce under SDL dummy drivers. The module's final
`asyncio.run(main())` is neutered (the coroutine is closed, never started) so
tests can build Game directly. This is NOT a fake pygame: all rendering, fonts,
collision and game logic run against the real pygame-ce installed here.
"""
import asyncio
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame


def load_main(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
    src = open(path, encoding="utf-8").read()
    saved = asyncio.run

    def _closed_run(coro, *a, **k):
        coro.close()
        return None

    asyncio.run = _closed_run
    try:
        ns = {"__name__": "last_echo_under_test", "__file__": path}
        exec(compile(src, path, "exec"), ns)
    finally:
        asyncio.run = saved
    return ns


def make_game(ns=None):
    ns = ns or load_main()
    if not pygame.get_init():
        pygame.init()
    game = ns["Game"](pygame.Surface((ns["W"], ns["H"])))
    return game, ns


def run_frames(game, ns, frames, dt=1 / 30, keep_alive=True, draw_every=30, kill_all=True):
    """Scripted update loop: keeps the player alive and clears waves quickly."""
    for i in range(frames):
        if keep_alive:
            p = game.player
            p.hp = p.max_hp
            p.inv = max(p.inv, 0.05)
        if kill_all and game.state == ns["PLAY"] and game.phase == "fight":
            for e in list(game.enemies):
                if not e.dead:
                    game.kill_enemy(e)
            game.enemies = [e for e in game.enemies if not e.dead]
        game.update(dt)
        if draw_every and i % draw_every == 0:
            game.draw()
    return game
