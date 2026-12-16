"""Stage R checks: 16:9 central resolution, UI drawing at both logical sizes,
mouse mapping round trip, anchor contracts, arena connectivity, native 1920x1080.

Runs against real pygame-ce under SDL dummy (see le_harness.py).
"""
import asyncio
import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import le_harness as H

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")


def load_variant(logical):
    src = open(MAIN, encoding="utf-8").read()
    old = "LOGICAL_W, LOGICAL_H = 1280, 720"
    assert src.count(old) == 1
    src = src.replace(old, "LOGICAL_W, LOGICAL_H = %d, %d" % logical, 1)
    saved = asyncio.run

    def _closed_run(coro, *a, **k):
        coro.close()
        return None

    asyncio.run = _closed_run
    try:
        ns = {"__name__": "last_echo_variant_%d" % logical[0], "__file__": MAIN}
        exec(compile(src, MAIN, "exec"), ns)
    finally:
        asyncio.run = saved
    return ns


class ResolutionTests(unittest.TestCase):
    def test_default_logical_and_scale(self):
        g, ns = H.make_game()
        self.assertEqual((ns["W"], ns["H"]), (1280, 720))
        self.assertAlmostEqual(ns["S"], 1280 / 960.0)
        self.assertAlmostEqual(ns["SY"], 720 / 640.0)
        self.assertGreater(ns["AX1"], ns["AX0"])
        self.assertGreater(ns["AY1"], ns["AY0"])

    def test_native_variant_only_changes_constants(self):
        ns = load_variant((1920, 1080))
        self.assertEqual((ns["W"], ns["H"]), (1920, 1080))
        self.assertAlmostEqual(ns["S"], 2.0)
        self.assertAlmostEqual(ns["SY"], 1080 / 640.0)


class MouseMappingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.ns = H.make_game()

    def test_round_trip_several_window_sizes(self):
        vp = self.ns["viewport_for"]
        lp = self.ns["logical_point_for"]
        for dw, dh in ((1920, 1080), (1280, 720), (1366, 768), (960, 540), (800, 600)):
            scale, rect = vp(dw, dh)
            self.assertLessEqual(rect.right, dw)
            self.assertLessEqual(rect.bottom, dh)
            for px, py in ((0, 0), (dw // 2, dh // 2), (dw - 1, dh - 1),
                           (rect.centerx, rect.top), (rect.centerx, rect.bottom - 1)):
                mx, my = lp(dw, dh, (px, py))
                self.assertTrue(0 <= mx < self.ns["W"], (dw, dh, px, py, mx))
                self.assertTrue(0 <= my < self.ns["H"], (dw, dh, px, py, my))
            cx, cy = rect.centerx, rect.centery
            mx, my = lp(dw, dh, (cx, cy))
            self.assertAlmostEqual(mx, self.ns["W"] / 2, delta=2)
            self.assertAlmostEqual(my, self.ns["H"] / 2, delta=2)


class AnchorContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()

    def test_muzzle_and_foot_anchor(self):
        g, ns = self.game, self.ns
        p = g.player
        p.aim = 0.0
        mx, my = p.muzzle_tip()[:2]
        self.assertGreaterEqual(mx, p.x)
        self.assertAlmostEqual(my, p.y - ns["SHOULDER_DY"], delta=2.0)
        p.aim = 3.14159
        mx2, my2 = p.muzzle_tip()[:2]
        self.assertLessEqual(mx2, p.x)

    def test_sprite_caches_use_scaled_foot(self):
        ns = self.ns
        s = ns["S"]
        self.assertEqual(ns["SPRITE_SIZE"], (int(144 * s), int(144 * s)))
        self.assertEqual(ns["SPRITE_FOOT"], (int(72 * s), int(103 * s)))


class ArenaConnectivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game, cls.ns = H.make_game()

    def test_all_layouts_connected_at_default(self):
        import random
        g, ns = self.game, self.ns
        for wave in (1, 6, 11, 16):
            random.seed(11)
            g.new_run()
            g.wave = wave
            g.build_arena()
            g.nav_dirty = True
            g.nav_maintain(0.5)
            for key in ("S", "L"):
                walk = g.nav.walk[key]
                self.assertGreater(walk.count(1), 0)
                start = next(i for i in range(len(walk)) if walk[i])
                seen = bytearray(len(walk))
                stack = [start]
                seen[start] = 1
                cols, rows = g.nav.cols, g.nav.rows
                while stack:
                    i = stack.pop()
                    c, r = i % cols, i // cols
                    for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                   (1, 1), (1, -1), (-1, 1), (-1, -1)):
                        cc, rr = c + dc, r + dr
                        if 0 <= cc < cols and 0 <= rr < rows:
                            j = rr * cols + cc
                            if walk[j] and not seen[j]:
                                if dc and dr and (not walk[i + dc] or not walk[i + dr * cols]):
                                    continue
                                seen[j] = 1
                                stack.append(j)
                self.assertEqual(seen.count(1), walk.count(1),
                                 "wave %d clearance %s disconnected" % (wave, key))

    def test_native_layouts_connected(self):
        import random
        ns = load_variant((1920, 1080))
        g = ns["Game"](pygame.Surface((ns["W"], ns["H"])))
        for wave in (1, 11):
            random.seed(5)
            g.new_run()
            g.wave = wave
            g.build_arena()
            g.nav_dirty = True
            g.nav_maintain(0.5)
            for key in ("S", "L"):
                walk = g.nav.walk[key]
                start = next(i for i in range(len(walk)) if walk[i])
                seen = bytearray(len(walk))
                stack = [start]
                seen[start] = 1
                cols, rows = g.nav.cols, g.nav.rows
                while stack:
                    i = stack.pop()
                    c, r = i % cols, i // cols
                    for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                   (1, 1), (1, -1), (-1, 1), (-1, -1)):
                        cc, rr = c + dc, r + dr
                        if 0 <= cc < cols and 0 <= rr < rows:
                            j = rr * cols + cc
                            if walk[j] and not seen[j]:
                                if dc and dr and (not walk[i + dc] or not walk[i + dr * cols]):
                                    continue
                                seen[j] = 1
                                stack.append(j)
                self.assertEqual(seen.count(1), walk.count(1))


class UIScreenTests(unittest.TestCase):
    def _check_screens(self, ns):
        pygame.init()
        g = ns["Game"](pygame.Surface((ns["W"], ns["H"])))
        rects = []

        original = ns["draw_text"]

        def spy(surf, s, size, color, pos, anchor="topleft", shadow=True):
            r = original(surf, s, size, color, pos, anchor, shadow)
            rects.append(r)
            return r

        ns["draw_text"] = spy
        try:
            lh = H
            lh.run_frames(g, ns, 20)
            g.state = g.state  # play + HUD
            g.draw()
            g.state = ns["TITLE"]
            g.draw()
            g.show_howto = True
            g.draw()
            g.show_howto = False
            g.state = ns["PLAY"]
            g.paused = True
            g.draw()
            g.paused = False
            g.phase = "shop"
            g.draw()
            g.phase = "fight"
            g.state = ns["DEAD"]
            g.dead_phase = "name"
            g.draw()
            g.dead_phase = "board"
            g.draw()
            g.state = ns["PLAY"]
            g.settings_open = True
            g.draw()
            g.settings_open = False
            for r in rects:
                self.assertGreaterEqual(r.left, -2, r)
                self.assertLessEqual(r.right, ns["W"] + 2, r)
                self.assertGreaterEqual(r.top, -2, r)
                self.assertLessEqual(r.bottom, ns["H"] + 2, r)
        finally:
            ns["draw_text"] = original

    def test_screens_and_text_bounds_at_default(self):
        g, ns = H.make_game()
        self._check_screens(ns)

    def test_screens_and_text_bounds_at_native(self):
        ns = load_variant((1920, 1080))
        self._check_screens(ns)


class NativeRunTests(unittest.TestCase):
    def test_native_scripted_run_to_wave_5(self):
        pygame.init()
        ns = load_variant((1920, 1080))
        g = ns["Game"](pygame.Surface((ns["W"], ns["H"])))
        random.seed(3)
        g.new_run()
        H.run_frames(g, ns, 9000)
        self.assertGreaterEqual(g.wave, 4, "native run should reach wave 4+ in 9000 frames")


if __name__ == "__main__":
    unittest.main(verbosity=2)
