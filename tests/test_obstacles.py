import math
import random
import unittest
from unittest.mock import patch

from server.game import Bullet, Game
from shared.protocol import MAX_UDP_PACKET, PLAYER_RADIUS, encode_message


class ObstacleTests(unittest.TestCase):
    def game(self, size="small"):
        game = Game(map_size=size)
        game.add_player("a", "Player1")
        game.add_player("b", "Player2")
        game.start_match()
        return game

    def test_random_layouts_keep_spawns_items_and_corridors_open(self):
        for size, target in [("small", 8), ("medium", 18), ("large", 32)]:
            for seed in range(30):
                with self.subTest(size=size, seed=seed), patch("server.game.random", random.Random(seed)):
                    game = self.game(size)
                    self.assertGreaterEqual(len(game.obstacles), target - 2)
                    self.assertLessEqual(len(game.obstacles), target)
                    self.assertTrue(all(game.position_clear(item.x, item.y, 31) for item in game.items))
                    for player in game.players.values():
                        self.assertTrue(game.position_clear(player.x, player.y, 110))
                    columns, rows = game.width // 240, game.height // 240
                    cw, ch = game.width / columns, game.height / rows
                    occupied = set()
                    for x, y, width, height in game.obstacles:
                        column, row = int(x / cw), int(y / ch)
                        self.assertNotIn((column, row), occupied)
                        occupied.add((column, row))
                        self.assertGreaterEqual(x - column * cw, 40 - 1e-9)
                        self.assertGreaterEqual(y - row * ch, 40 - 1e-9)
                        self.assertLessEqual(x + width, (column + 1) * cw - 40 + 1e-9)
                        self.assertLessEqual(y + height, (row + 1) * ch - 40 + 1e-9)
                    # Walk every grid corridor from one edge to the other.
                    player = game.players["a"]
                    for column in range(1, columns):
                        player.x, player.y = column * cw, PLAYER_RADIUS
                        game.move_player(player, 0, game.height)
                        self.assertEqual(player.y, game.height - PLAYER_RADIUS)
                    for row in range(1, rows):
                        player.x, player.y = PLAYER_RADIUS, row * ch
                        game.move_player(player, game.width, 0)
                        self.assertEqual(player.x, game.width - PLAYER_RADIUS)
                    self.assertLess(len(encode_message(game.snapshot())), MAX_UDP_PACKET)

    def test_rematch_regenerates_and_lobby_or_map_change_clears_cover(self):
        with patch("server.game.random", random.Random(42)):
            game = self.game()
            initial = game.snapshot()["obstacles"]
            game.finish_match(None, "timeout")
            self.assertEqual(game.snapshot()["obstacles"], initial)
            game.request_rematch("a")
            game.request_rematch("b")
            self.assertTrue(game.obstacles)
            self.assertNotEqual(game.snapshot()["obstacles"], initial)
            self.assertEqual(game.drain_events()[-1]["state"]["obstacles"], game.snapshot()["obstacles"])
            game.finish_match(None, "timeout")
            game.select_map("a", "large")
            self.assertEqual(game.obstacles, [])
            game.start_match()
            game.remove_player("b")
            self.assertEqual(game.obstacles, [])

    def test_players_stop_at_all_faces_and_slide_without_tunneling(self):
        game = self.game()
        game.obstacles = [(400, 300, 120, 160)]
        player = game.players["a"]
        cases = [((300, 380), (1000, 0), (382, 380)),
                 ((600, 380), (-1000, 0), (538, 380)),
                 ((460, 200), (0, 1000), (460, 282)),
                 ((460, 600), (0, -1000), (460, 478)),
                 ((350, 320), (150, 80), (382, 400)),
                 ((350, 290), (150, 0), (400 - math.sqrt(18 ** 2 - 10 ** 2), 290)),
                 ((350, 290), (150, 80), (400 - math.sqrt(18 ** 2 - 10 ** 2), 290))]
        for start, delta, expected in cases:
            with self.subTest(start=start, delta=delta):
                player.x, player.y = start
                game.move_player(player, *delta)
                self.assertAlmostEqual(player.x, expected[0])
                self.assertAlmostEqual(player.y, expected[1])
                self.assertTrue(game.position_clear(player.x, player.y, PLAYER_RADIUS - 1e-6))

    def test_bullets_hit_cover_or_player_in_nearest_order(self):
        for target_x, health in [(600, 100), (350, 90)]:
            with self.subTest(target=target_x):
                game = self.game()
                game.obstacles = [(400, 300, 120, 160)]
                game.players["b"].x, game.players["b"].y = target_x, 380
                game.bullets = [Bullet("a", 300, 380, 1000, 0, 10)]
                game.update_bullets(0.5)
                self.assertEqual(game.players["b"].health, health)
                self.assertEqual(game.bullets, [])

    def test_bullet_radius_corners_and_blocked_muzzle(self):
        rect = (400, 300, 120, 160)
        self.assertIsNone(Game.obstacle_hit(300, 294, 600, 294, rect))
        self.assertIsNotNone(Game.obstacle_hit(300, 296, 600, 296, rect))
        self.assertIsNone(Game.obstacle_hit(396, 296, 396, 296, rect))
        self.assertEqual(Game.obstacle_hit(397, 297, 397, 297, rect), 0)
        game = self.game()
        game.obstacles = [rect]
        player = game.players["a"]
        player.x, player.y, player.aim = 382, 380, (1, 0)
        game.fire(player)
        self.assertEqual(game.bullets, [])
        self.assertEqual(player.last_shot, game.now)
        player.aim = (-1, 0)
        game.fire(player)
        self.assertEqual(len(game.bullets), 1)

    def test_item_respawns_avoid_cover_and_retry_if_sampling_is_blocked(self):
        game = self.game()
        game.obstacles = [(400, 300, 120, 160)]
        game.items.clear()
        game.item_spawn_at = game.now
        # First sample is inside cover; the second is in free space.
        with patch("server.game.random.uniform", side_effect=[450, 350, 700, 500]):
            game.update_items()
        self.assertEqual((game.items[0].x, game.items[0].y), (700, 500))
        for _ in range(100):
            game.items.clear()
            game.item_spawn_at = game.now
            game.update_items()
            self.assertTrue(game.items)
            self.assertTrue(game.position_clear(game.items[0].x, game.items[0].y, PLAYER_RADIUS + 13))
        game.items.clear()
        game.item_spawn_at = game.now
        with patch("server.game.random.uniform", return_value=450):
            game.update_items()
        self.assertEqual(game.items, [])
        with patch("server.game.random.uniform", side_effect=[700, 500]):
            game.update_items()
        self.assertEqual((game.items[0].x, game.items[0].y), (700, 500))


if __name__ == "__main__":
    unittest.main()
