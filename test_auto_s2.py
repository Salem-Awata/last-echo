"""S2 UI design-system gate for LAST ECHO (autonomous session).

Every button works (mouse + keyboard), shop cards buy via click and number
keys, hover/selected states move with the mouse, and the known UI rectangle
families do not overlap and stay on screen at the logical resolution.

Run: python test_auto_s2.py  (headless, real pygame-ce)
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


class UI2Case(unittest.TestCase):
    def setUp(self):
        self.inp = FakeInput()
        self.inp.install()
        self.addCleanup(self.inp.restore)

    def frame(self, game, dt=1 / 60, draw=True):
        for ev in pygame.event.get():
            game.handle_event(ev)
        game.update(dt)
        if draw:
            game.draw()

    def click(self, game, pos):
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.frame(game, draw=False)

    def into_shop(self, seed=11):
        game = make_game(seed)
        game.new_run()
        game.state = PLAY
        game.phase = "shop"
        game.open_shop()
        game.player.coins = 5000
        return game

    def assert_no_overlap(self, rects, label):
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                self.assertFalse(rects[i].colliderect(rects[j]),
                                 f"{label}: rect {i} overlaps rect {j}: {rects[i]} vs {rects[j]}")
                self.assertTrue(0 <= rects[i].x and rects[i].right <= W
                                and 0 <= rects[i].y and rects[i].bottom <= H,
                                f"{label}: rect {i} off screen: {rects[i]}")


class ShopTests(UI2Case):
    def test_cards_do_not_overlap_and_stay_on_screen(self):
        game = self.into_shop()
        rects = [game.shop_card_rect(i) for i in range(len(game.cards))]
        self.assertEqual(len(rects), 3)
        self.assert_no_overlap(rects, "shop cards")

    def test_mouse_click_buys_affordable_card(self):
        game = self.into_shop()
        coins0 = game.player.coins
        wave0 = game.wave
        r = game.shop_card_rect(0)
        self.click(game, r.center)
        self.assertEqual(game.phase, "intro", "buying a card must advance to the next wave")
        self.assertLess(game.player.coins, coins0, "purchase must cost coins")
        self.assertGreater(game.wave, wave0)

    def test_mouse_click_on_unaffordable_card_does_not_buy(self):
        game = self.into_shop()
        game.player.coins = 0
        r = game.shop_card_rect(0)
        self.click(game, r.center)
        self.assertEqual(game.phase, "shop", "unaffordable card must not buy")
        self.assertEqual(game.player.coins, 0)
        self.assertTrue(game.shop_msg, "a message must explain the refusal")

    def test_hover_moves_selection(self):
        game = self.into_shop()
        r2 = game.shop_card_rect(1)
        pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=r2.center, rel=(1, 0)))
        self.frame(game, draw=False)
        self.assertEqual(game.shop_selected, 1, "hover must move the shop selection")

    def test_number_keys_buy_and_hover_lift_keeps_rect_invariant(self):
        game = self.into_shop()
        base = game.shop_card_rect(1)
        lifted = base.move(0, -10)
        self.assertGreaterEqual(lifted.top, 0, "hover lift must not leave the screen")
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2, mod=0))
        self.frame(game, draw=False)
        self.assertEqual(game.phase, "intro", "[2] must buy the second card")

    def test_shop_draws_with_hover_and_selection(self):
        game = self.into_shop()
        r = game.shop_card_rect(1)
        game.mouse_pos = tuple(r.center)
        game.shop_selected = 2
        try:
            game.draw()
        except Exception as exc:
            self.fail(f"shop draw with hover+selection crashed: {exc}")


class PauseTests(UI2Case):
    def pause_game(self, seed=13):
        game = make_game(seed)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.paused = True
        return game

    def test_pause_buttons_do_not_overlap(self):
        game = self.pause_game()
        self.assert_no_overlap(list(game.pause_rects), "pause buttons")

    def test_resume_button_unpauses(self):
        game = self.pause_game()
        self.click(game, game.pause_rects[0].center)
        self.assertFalse(game.paused, "RESUME must unpause")

    def test_settings_button_opens_settings_and_escape_returns(self):
        game = self.pause_game()
        self.click(game, game.pause_rects[3].center)
        self.assertTrue(game.settings_open, "SETTINGS must open its screen")
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
        self.frame(game, draw=False)
        self.assertFalse(game.settings_open, "ESCAPE must close settings back to pause")

    def test_quit_to_title_returns(self):
        game = self.pause_game()
        self.click(game, game.pause_rects[4].center)
        self.assertEqual(game.state, TITLE, "QUIT TO TITLE must return to the title")

    def test_pause_draws_all_five_buttons(self):
        game = self.pause_game()
        game.draw()
        keys = [k[0] for k in NS["_text_cache"]]
        for label in ("RESUME", "RESTART", "SOUND", "SETTINGS", "QUIT TO TITLE"):
            self.assertIn(label, keys, f"pause label {label} must be drawn")


class ScreenRectTests(UI2Case):
    def test_title_buttons_do_not_overlap_and_draw(self):
        game = make_game(17)
        game.state = TITLE
        game.draw()
        self.assert_no_overlap(list(game.title_rects), "title buttons")
        keys = [k[0] for k in NS["_text_cache"]]
        self.assertTrue(any("LAST ECHO" in k for k in keys), "title must draw its branding")

    def test_all_screens_draw_without_exception(self):
        game = make_game(19)
        game.new_run()
        game.state = PLAY
        game.phase, game.phase_t = "fight", 9999.0
        game.paused = True
        game.draw()
        game.paused, game.settings_open = False, True
        game.draw()
        game.settings_open = False
        game.phase = "shop"
        game.open_shop()
        game.draw()
        game.phase, game.state = "fight", DEAD
        game.draw()
        game.state, game.paused = TITLE, False
        game.draw()


if __name__ == "__main__":
    unittest.main(verbosity=2)
