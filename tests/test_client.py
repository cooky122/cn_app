import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from client.app import WINDOW_SIZE, read_input, run_client
from client.camera import arena_view, arena_viewport
from client.rendering import BACKGROUND, draw_arena, draw_map_selector, draw_overlay
from server.game import Game, Item
from shared.protocol import MAP_SIZES


class ClientMapTests(unittest.TestCase):
    def setUp(self):
        pygame.display.init()
        pygame.font.init()
        self.surface = pygame.display.set_mode(WINDOW_SIZE)
        self.fonts = {key: pygame.font.SysFont("malgungothic,arial", size)
                      for key, size in [("title", 28), ("body", 20), ("small", 15)]}

    def tearDown(self):
        pygame.quit()

    def test_all_item_types_and_combined_effects_render_with_camera(self):
        for size in MAP_SIZES:
            game = Game(map_size=size)
            game.add_player("a", "Player1")
            game.start_match()
            own = game.players["a"]
            own.x, own.y = game.width / 2, game.height / 2
            own.effects = {kind: game.now + 8 for kind in ("damage", "rapid", "spread")}
            game.items = [Item(index, kind, own.x - 240 + index * 180, own.y - 150, game.now + 30)
                          for index, kind in enumerate(("damage", "rapid", "spread"))]
            self.surface.fill(BACKGROUND)
            draw_arena(pygame, self.surface, game.snapshot(), "a", self.fonts)
            self.assertEqual(self.surface.get_at((940, 370))[:3], BACKGROUND)
            self.assertEqual(self.surface.get_clip(), self.surface.get_rect())

    def test_all_map_sizes_render_in_every_phase(self):
        for size in MAP_SIZES:
            game = Game(map_size=size)
            game.add_player("a", "Player1")
            game.add_player("b", "Player2")
            for phase in ("waiting", "playing", "finished"):
                with self.subTest(size=size, phase=phase):
                    if phase == "playing":
                        game.start_match()
                    elif phase == "finished":
                        game.finish_match(None, "timeout")
                    self.surface.fill(BACKGROUND)
                    state = game.snapshot()
                    draw_arena(pygame, self.surface, state, "a", self.fonts)
                    draw_map_selector(pygame, self.surface, state, "a", self.fonts)
                    draw_overlay(pygame, self.surface, state, "a", self.fonts)
                    self.assertEqual(self.surface.get_at((940, 370))[:3], BACKGROUND)
                    self.assertEqual(self.surface.get_at((470, 655))[:3], BACKGROUND)
                    self.assertEqual(self.surface.get_clip(), self.surface.get_rect())

    def test_fixed_zoom_and_small_map_static_camera(self):
        self.assertEqual(arena_viewport(), (50, 90, 840, 560, 0.7))
        for size in MAP_SIZES:
            game = Game(map_size=size)
            game.add_player("a", "Player1")
            self.assertEqual(arena_view(game.snapshot(), "a")[-1], 0.7)
        game = Game(map_size="small")
        game.add_player("a", "Player1")
        view = arena_view(game.snapshot(), "a")
        self.assertEqual(view, (50, 90, 1200, 800, 0.7))
        game.players["a"].x, game.players["a"].y = 1100, 700
        self.assertEqual(arena_view(game.snapshot(), "a"), view)

    def test_large_cameras_follow_each_player_including_map_edges(self):
        for size in ("medium", "large"):
            game = Game(map_size=size)
            game.add_player("a", "Player1")
            game.add_player("b", "Player2")
            for player_id in ("a", "b"):
                player = game.players[player_id]
                for x, y in [(18, 18), (game.width / 2, game.height / 2),
                             (game.width - 18, game.height - 18)]:
                    with self.subTest(size=size, player=player_id, position=(x, y)):
                        player.x, player.y = x, y
                        ox, oy, _, _, scale = arena_view(game.snapshot(), player_id)
                        self.assertAlmostEqual(ox + x * scale, 470)
                        self.assertAlmostEqual(oy + y * scale, 370)
                        self.surface.fill(BACKGROUND)
                        draw_arena(pygame, self.surface, game.snapshot(), player_id, self.fonts)
                        self.assertEqual(self.surface.get_at((940, 370))[:3], BACKGROUND)
            game.players["b"].x = game.width / 2
            self.assertNotEqual(arena_view(game.snapshot(), "a"), arena_view(game.snapshot(), "b"))

    def test_scaled_mouse_aim_and_outside_click(self):
        with patch("pygame.key.get_pressed", return_value={key: False for key in
                   (pygame.K_d, pygame.K_RIGHT, pygame.K_a, pygame.K_LEFT,
                    pygame.K_s, pygame.K_DOWN, pygame.K_w, pygame.K_UP)}), \
                patch("pygame.key.get_focused", return_value=True), \
                patch("pygame.mouse.get_pressed", return_value=(True, False, False)):
            for size in MAP_SIZES:
                game = Game(map_size=size)
                game.add_player("a", "Player1")
                for position in [(game.width / 6, game.height / 2), (900, 600)]:
                    game.players["a"].x, game.players["a"].y = position
                    # Small is static; larger maps keep the player at (470, 370).
                    mouse = ((50 + position[0] * 0.7 + 140, 90 + position[1] * 0.7)
                             if size == "small" else (610, 370))
                    with patch("pygame.mouse.get_pos", return_value=mouse):
                        move, aim, shooting = read_input(pygame, game.snapshot(), "a")
                    self.assertEqual(move, (0, 0))
                    self.assertAlmostEqual(aim[0], 200)
                    self.assertAlmostEqual(aim[1], 0)
                    self.assertTrue(shooting)
                for mouse in [(25, 370), (970, 370), (800, 65)]:
                    with patch("pygame.mouse.get_pos", return_value=mouse):
                        self.assertFalse(read_input(pygame, game.snapshot(), "a")[2])
            game.players["a"].x, game.players["a"].y = 18, 18
            with patch("pygame.mouse.get_pos", return_value=(100, 370)):
                self.assertFalse(read_input(pygame, game.snapshot(), "a")[2])

    def test_map_button_sends_selection_from_game_loop(self):
        game = Game()
        game.add_player("a", "Player1")
        network = SimpleNamespace(
            state=game.snapshot(), player_id="a", records=[], error=None,
            last_state_received=0, tcp_received=0, udp_sent=0, udp_received=0, udp_ignored=0,
        )
        with patch.object(network, "select_map", create=True) as select_map, \
                patch.object(network, "close", create=True), \
                patch.object(network, "poll", create=True), \
                patch.object(network, "send_input", create=True), \
                patch("pygame.event.get", return_value=[
                    pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(800, 65)),
                    pygame.event.Event(pygame.QUIT)]):
            run_client(pygame, network, "Player1", "127.0.0.1")
            select_map.assert_called_once_with("large")


if __name__ == "__main__":
    unittest.main()
