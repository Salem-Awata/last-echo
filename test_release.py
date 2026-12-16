"""Lightweight regression checks for LAST ECHO's release-hardening additions.

This test intentionally extracts the pure adaptive-quality method from main.py,
so it can run without importing pygame or launching the game loop.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("main.py")


def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def lerp(start: float, end: float, amount: float) -> float:
    return start + (end - start) * amount


def load_adaptive_method():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    game = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Game")
    method = next(
        node for node in game.body
        if isinstance(node, ast.FunctionDef) and node.name == "_update_adaptive_quality"
    )
    namespace = {"clamp": clamp, "lerp": lerp, "FPS": 60}
    module = ast.Module(body=[method], type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["_update_adaptive_quality"]


class AdaptiveQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.update_quality = staticmethod(load_adaptive_method())

    def make_state(self):
        return type("QualityState", (), {"_frame_dt_ema": 1 / 60, "fx_quality": 1.0})()

    def test_sustained_slow_frames_reduce_cosmetic_density(self):
        state = self.make_state()
        for _ in range(600):
            self.update_quality(state, 1 / 30)
        self.assertLessEqual(state.fx_quality, 0.70)
        self.assertGreaterEqual(state.fx_quality, 0.55)

    def test_quality_recovers_after_performance_improves(self):
        state = self.make_state()
        for _ in range(600):
            self.update_quality(state, 0.05)
        self.assertLess(state.fx_quality, 0.60)
        for _ in range(1200):
            self.update_quality(state, 1 / 60)
        self.assertGreaterEqual(state.fx_quality, 0.98)
        self.assertLessEqual(state.fx_quality, 1.0)

    def test_zero_delta_does_not_change_controller(self):
        state = self.make_state()
        before = (state._frame_dt_ema, state.fx_quality)
        self.update_quality(state, 0.0)
        self.assertEqual((state._frame_dt_ema, state.fx_quality), before)

    def test_main_loop_cleans_up_and_reuses_scaled_surface(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
        main = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "main")
        cleanup_found = any(
            isinstance(node, ast.Try)
            and any(
                isinstance(child, ast.Expr)
                and isinstance(child.value, ast.Call)
                and isinstance(child.value.func, ast.Attribute)
                and isinstance(child.value.func.value, ast.Name)
                and child.value.func.value.id == "pygame"
                and child.value.func.attr == "quit"
                for child in node.finalbody
            )
            for node in ast.walk(main)
        )
        self.assertTrue(cleanup_found, "pygame.quit() should run in a finally block")

        scale_calls = [
            node for node in ast.walk(main)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "smoothscale"
        ]
        self.assertTrue(any(len(call.args) >= 3 and isinstance(call.args[2], ast.Name)
                            and call.args[2].id == "scaled_surface" for call in scale_calls))

    def test_failed_leaderboard_cycle_clears_queued_submission(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
        leaderboard = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "NetLeaderboard")
        update = next(node for node in leaderboard.body if isinstance(node, ast.FunctionDef) and node.name == "update")
        source_segment = ast.get_source_segment(SOURCE.read_text(encoding="utf-8"), update) or ""
        self.assertGreaterEqual(source_segment.count("self._queued_submit = None"), 3)

    def test_original_single_file_async_contract_is_preserved(self):
        source = SOURCE.read_text(encoding="utf-8")
        lines = [line.strip() for line in source.splitlines() if line.strip()]
        self.assertEqual(lines[-1], "asyncio.run(main())")
        self.assertIn("await asyncio.sleep(0)", source)
        tree = ast.parse(source, filename=str(SOURCE))
        imports = [node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))]
        imported = {alias.name.split(".")[0] for node in imports for alias in node.names}
        self.assertNotIn("numpy", imported)
        self.assertNotIn("threading", imported)
        self.assertFalse(any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                             and node.func.id == "input" for node in ast.walk(tree)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
